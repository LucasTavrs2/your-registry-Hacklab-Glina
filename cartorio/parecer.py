"""Integração do núcleo com o motor de regras (ver motor/ e docs/regras.md).

Quando um pedido entra em parecer, o núcleo monta o caso no formato do
contrato, chama o motor e grava o que foi enviado e o que voltou. A decisão
do motor é que move o pedido: aprovado, negado ou de volta à verificação.
Nenhuma pessoa escolhe esse resultado.

Integration between the core and the rules engine (see motor/ and docs/regras.md).

When a request reaches the opinion stage, the core builds the case in the
contract format, calls the engine and stores what was sent and what came
back. The engine's decision is what moves the request: approved, denied or
back to verification. No person picks that result.
"""
from django.core.exceptions import PermissionDenied
from django.db import transaction

from cartorio import estados, papeis, relogio, trilha
from cartorio.auditoria import registrar
from cartorio.documentos import DOCUMENTOS, nome_do_documento
from cartorio.models import Caso, Confirmacao, Parecer, Pedido, RevisaoAnalista
from cartorio.pedidos import CondicaoNaoAtendida, executar
from motor import avaliar, carregar_regras

TITULOS = {
    "aprova": "Aprovado",
    "nega": "Negado",
    "pede_documentos": "Com pendências",
}

RECEBIMENTOS = {
    "direto": "direto ao beneficiário",
    "indireto": "indireto, por um representante local",
    "representante_legal": "pelo representante legal",
}

PENDENCIAS = {
    "revisao_analista": "Falta a revisão de um analista da estrutura.",
    "representante": "Falta um representante cadastrado para receber em nome do beneficiário.",
    "confirmacoes": "Faltam confirmações das pessoas de confiança.",
}


def situacao_da_revisao(pedido):
    """Situação da revisão do analista, no formato do contrato: vale a mais recente.

    Status of the analyst's review, in the contract format: the latest one counts.
    """
    revisao = RevisaoAnalista.objects.filter(pedido_id=pedido.pk).order_by("-id").first()
    if revisao is None:
        return "pendente"
    return "aprovada" if revisao.aprovada else "reprovada"


def montar_caso(pedido, data_referencia):
    """Monta o caso de um pedido no formato do contrato com o motor, ou None sem posição.

    O relógio fica no núcleo: a idade e a data de referência são calculadas
    aqui e entram prontas, porque o motor não lê a data do sistema.

    Builds a request's case in the engine contract format, or None when there
    is no position.

    The clock stays in the core: the age and the reference date are computed
    here and go in ready-made, because the engine never reads the system date.
    """
    posicao = getattr(pedido.caso.titular, "posicao", None)
    if posicao is None:
        return None
    beneficiario = pedido.beneficiario
    confirmaram = Confirmacao.objects.filter(caso_id=pedido.caso_id, confirma=True)
    return {
        "caso_id": pedido.caso.codigo,
        "pais_estrutura": posicao.pais_estrutura,
        "data_referencia": data_referencia.isoformat(),
        "posicao": {
            "cotas": posicao.cotas,
            "valor_cota": float(posicao.valor_cota),
            "data_aporte": posicao.data_aporte.isoformat(),
        },
        "beneficiario": {
            "id": f"BEN-{beneficiario.pk}",
            "pais": beneficiario.pais,
            "percentual": float(beneficiario.percentual),
            "idade": beneficiario.idade_em(data_referencia),
            "representante_id": (
                f"USU-{beneficiario.representante_id}" if beneficiario.representante_id else None),
        },
        "documentos": list(pedido.documentos.values_list("tipo", flat=True)),
        "confirmacoes": [f"USU-{pessoa}" for pessoa in confirmaram.values_list("pessoa_id", flat=True)],
        "revisao_analista": situacao_da_revisao(pedido),
    }


def ultimo_parecer(pedido):
    return Parecer.objects.filter(pedido_id=pedido.pk).order_by("-numero").first()


def _pendencias_de(parecer, tipo):
    if parecer is None:
        return []
    return [pendencia for pendencia in parecer.resultado.get("pendencias", []) if pendencia["tipo"] == tipo]


def aguarda_revisao(pedido):
    """Diz se o pedido está em parecer esperando a revisão de um analista.

    Tells whether the request is at the opinion stage waiting for an analyst's review.
    """
    if pedido.estado != estados.EM_PARECER:
        return False
    return bool(_pendencias_de(ultimo_parecer(pedido), "revisao_analista"))


def pedidos_aguardando_revisao():
    """Pedidos que esperam a revisão de um analista, para o painel da analista.

    Requests waiting for an analyst's review, for the analyst's dashboard.
    """
    em_parecer = Pedido.objects.filter(estado=estados.EM_PARECER).select_related("caso", "beneficiario")
    return [pedido for pedido in em_parecer if aguarda_revisao(pedido)]


def _aplicar_decisao(pedido, parecer):
    """Move o pedido conforme a decisão do motor (transições 5, 7 e 8).

    Com pendência que não é de documento (analista ou representante), o
    pedido fica em parecer até a pendência ser resolvida.

    Moves the request according to the engine's decision (transitions 5, 7 and 8).

    With a pending item that is not a document (analyst or representative),
    the request stays at the opinion stage until that item is resolved.
    """
    rotulo = f"Parecer {parecer.numero}"
    if parecer.decisao == "aprova":
        return executar(pedido, estados.PARECER_APROVA, detalhe=f"{rotulo}: aprovado")
    if parecer.decisao == "nega":
        return executar(pedido, estados.PARECER_NEGA, detalhe=f"{rotulo}: negado")

    faltam = _pendencias_de(parecer, "documento")
    if faltam:
        nomes = ", ".join(nome_do_documento(pendencia["item"]) for pendencia in faltam)
        return executar(pedido, estados.PARECER_PEDE_DOCUMENTOS, detalhe=f"{rotulo}: falta {nomes}")
    return pedido


@transaction.atomic
def emitir_parecer(pedido, data_referencia=None):
    """Chama o motor para um pedido em parecer, grava o parecer e move o pedido.

    Não faz nada se o pedido não está em parecer. Se nada mudou desde o
    último parecer, reaproveita esse parecer em vez de gravar outro igual.
    Devolve o pedido atualizado.

    Calls the engine for a request at the opinion stage, stores the opinion
    and moves the request.

    It does nothing when the request is not at the opinion stage. If nothing
    changed since the last opinion, it reuses that opinion instead of storing
    an identical one. Returns the updated request.
    """
    # Trava o caso e depois o pedido, na mesma ordem das outras operações.
    # Locks the case and then the request, in the same order as the other operations.
    caso = Caso.objects.select_for_update().get(pk=pedido.caso_id)
    travado = Pedido.objects.select_for_update().get(pk=pedido.pk)
    if travado.estado != estados.EM_PARECER:
        return travado

    regras = carregar_regras()
    # A data de referência é a do relógio do caso, a mesma que conta o prazo de contestação.
    # The reference date is the one on the case's clock, the same that counts the contestation deadline.
    entrada = montar_caso(travado, data_referencia or relogio.hoje(caso))
    # Sem posição ou sem regra do país da estrutura não há o que avaliar: é erro de cadastro.
    # With no position or no rule for the structure's country there is nothing to evaluate: it is a setup error.
    if entrada is None or entrada["pais_estrutura"] not in regras:
        return travado

    parecer = ultimo_parecer(travado)
    if parecer is None or parecer.entrada != entrada:
        resultado = avaliar(entrada, regras)
        parecer = Parecer.objects.create(
            pedido=travado,
            numero=(parecer.numero if parecer else 0) + 1,
            decisao=resultado["decisao"],
            entrada=entrada,
            resultado=resultado,
        )
        # Todo parecer novo vai para a trilha, mesmo quando o pedido continua em parecer.
        # Every new opinion goes into the trail, even when the request stays at the opinion stage.
        registrar(trilha.EMITIR_PARECER, pedido=travado,
                  estado_anterior=travado.estado, estado_novo=travado.estado,
                  dados={"parecer": parecer.numero, "decisao": parecer.decisao})
    return _aplicar_decisao(travado, parecer)


@transaction.atomic
def registrar_revisao(pedido, analista, aprovada, justificativa):
    """Transição 6: o analista registra a revisão e o motor avalia o pedido de novo.

    Só o analista revisa, só quando o parecer pede a revisão, e sempre com
    justificativa. Quem aprova ou nega o pedido continua sendo o motor.

    Transition 6: the analyst records the review and the engine evaluates the
    request again.

    Only the analyst reviews, only when the opinion asks for it, and always
    with a justification. The engine is still the one that approves or denies.
    """
    if analista is None or not papeis.pode(analista.papel, estados.REGISTRAR_REVISAO):
        raise PermissionDenied("Só o analista registra a revisão.")
    justificativa = justificativa.strip()
    if not justificativa:
        raise CondicaoNaoAtendida("Escreva a justificativa da revisão.")

    Caso.objects.select_for_update().get(pk=pedido.caso_id)
    travado = Pedido.objects.select_for_update().get(pk=pedido.pk)
    if not aguarda_revisao(travado):
        raise CondicaoNaoAtendida("Este pedido não tem revisão de analista pendente.")

    RevisaoAnalista.objects.create(
        pedido=travado, analista=analista, aprovada=bool(aprovada), justificativa=justificativa)
    revisado = executar(
        travado, estados.REGISTRAR_REVISAO, analista,
        detalhe="Revisão aprovada" if aprovada else "Revisão reprovada")
    return emitir_parecer(revisado)


def _com_nomes(texto):
    """Troca os códigos dos documentos pelos nomes, para o texto ficar legível na tela.

    Replaces document codes with their names, so the text reads well on screen.
    """
    for codigo, dados in DOCUMENTOS.items():
        texto = texto.replace(codigo, dados["nome"].lower())
    return texto


def apresentar(parecer):
    """Prepara um parecer para a tela, em linguagem simples e com a regra citada.

    Prepares an opinion for the screen, in plain language and with the rule cited.
    """
    if parecer is None:
        return None
    resultado = parecer.resultado

    pendencias = []
    for pendencia in resultado.get("pendencias", []):
        if pendencia["tipo"] == "documento":
            texto = f"Falta apresentar: {nome_do_documento(pendencia['item']).lower()}."
        else:
            texto = PENDENCIAS.get(pendencia["tipo"], pendencia["tipo"])
        pendencias.append({"texto": texto, "regra": pendencia["regra"]})

    exigencias = resultado.get("exigencias")
    if exigencias:
        exigencias = {
            "prazo_contestacao_dias": exigencias["prazo_contestacao_dias"],
            "recebimento": RECEBIMENTOS.get(exigencias["recebimento"], exigencias["recebimento"]),
            "saidas": ", ".join(exigencias["saidas_permitidas"]) or "nenhuma",
        }

    return {
        "numero": parecer.numero,
        "emitido_em": parecer.emitido_em,
        "decisao": parecer.decisao,
        "titulo": TITULOS.get(parecer.decisao, parecer.decisao),
        "regras": ", ".join(f"{regra['pais']} v{regra['versao']}" for regra in resultado["regras_aplicadas"]),
        "pendencias": pendencias,
        "justificativa": [
            {"regra": item["regra"] or "Sem regra cadastrada", "texto": _com_nomes(item["texto"])}
            for item in resultado.get("justificativa", [])
        ],
        "exigencias": exigencias,
    }

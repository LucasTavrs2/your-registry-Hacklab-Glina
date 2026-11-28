"""Verificação do beneficiário: documentos e prova facial simulados (RF3).

A lista de documentos de cada pedido vem dos arquivos de regra, pela mesma
função de conflito que o motor usa. Assim a tela pede exatamente o que o
parecer vai conferir, e um país novo muda a lista sem mudar código.

Beneficiary verification: simulated documents and face check (RF3).

Each request's document list comes from the rule files, through the same
conflict function the engine uses. So the screen asks for exactly what the
opinion will check, and a new country changes the list with no code change.
"""
from django.core.exceptions import PermissionDenied
from django.db import transaction

from cartorio import estados
from cartorio.documentos import PROVA_DE_IDENTIDADE, dados_do_documento
from cartorio.models import DocumentoEnviado, Pedido
from cartorio.pedidos import CondicaoNaoAtendida, executar, vinculos
from motor import carregar_regras
from motor.conflito import combinar_regras
from motor.regras import citar


def documentos_exigidos(pedido):
    """Documentos que o pedido precisa, com a regra que exige cada um e o envio já feito.

    Entre o país da estrutura e o do beneficiário vale a união das exigências.
    Se o país do beneficiário ainda não tem regra, a lista é a do país da
    estrutura; quem decide o que fazer com esse pedido é o motor, no parecer.

    Documents the request needs, with the rule that requires each one and the
    submission already made.

    Between the structure's country and the beneficiary's, the union of the
    requirements applies. If the beneficiary's country has no rule yet, the
    list is the structure country's; the engine decides what to do with that
    request, in the opinion.
    """
    regras = carregar_regras()
    posicao = getattr(pedido.caso.titular, "posicao", None)
    regra_estrutura = regras.get(posicao.pais_estrutura) if posicao else None
    regra_beneficiario = regras.get(pedido.beneficiario.pais)

    if regra_estrutura and regra_beneficiario:
        pares = combinar_regras(regra_estrutura, regra_beneficiario)["documentos"]
    else:
        unica = regra_estrutura or regra_beneficiario
        pares = [(tipo, unica) for tipo in unica["documentos_exigidos"]] if unica else []

    enviados = {documento.tipo: documento for documento in pedido.documentos.all()}
    lista = []
    for tipo, regra in pares:
        dados = dados_do_documento(tipo)
        lista.append({
            "tipo": tipo,
            "nome": dados["nome"],
            "descricao": dados["descricao"],
            "acao": dados["acao"],
            "regra": citar(regra, "documentos_exigidos"),
            "enviado": enviados.get(tipo),
        })
    return lista


def identidade_provada(pedido):
    """Diz se o documento de identidade e a prova facial já foram apresentados.

    Tells whether the identity document and the face check were already presented.
    """
    tipos = set(pedido.documentos.values_list("tipo", flat=True))
    return all(tipo in tipos for tipo in PROVA_DE_IDENTIDADE)


def _conferir_responsavel(pedido, autor):
    if estados.RESPONSAVEL not in vinculos(pedido, autor):
        raise PermissionDenied("Este perfil não responde por este pedido.")


@transaction.atomic
def enviar_documento(pedido, tipo, autor):
    """Registra que um documento exigido foi apresentado e devolve o registro.

    Só o responsável pelo pedido envia, só durante a verificação e só o que a
    regra pede. Enviar o mesmo documento de novo não cria outro registro.

    Records that a required document was presented and returns the record.

    Only the person answering for the request submits, only during
    verification and only what the rule asks for. Submitting the same document
    again does not create another record.
    """
    travado = Pedido.objects.select_for_update().get(pk=pedido.pk)
    _conferir_responsavel(travado, autor)

    if travado.estado != estados.EM_VERIFICACAO:
        raise CondicaoNaoAtendida("Os documentos só podem ser enviados durante a verificação.")
    if tipo not in {item["tipo"] for item in documentos_exigidos(travado)}:
        raise CondicaoNaoAtendida("Este documento não é exigido neste pedido.")

    documento, _ = DocumentoEnviado.objects.get_or_create(
        pedido=travado, tipo=tipo, defaults={"enviado_por": autor})
    return documento


@transaction.atomic
def concluir_envio(pedido, autor):
    """Transição 3: o responsável conclui o envio e o pedido aguarda as confirmações.

    Exige pelo menos um documento. Pode concluir faltando algum: nesse caso o
    parecer devolve o pedido para a verificação, citando a regra que exige o
    que faltou.

    Transition 3: the person answering for the request finishes the submission
    and the request waits for the confirmations.

    It requires at least one document. It may finish with something missing:
    the opinion then sends the request back to verification, citing the rule
    that requires what is missing.
    """
    _conferir_responsavel(pedido, autor)
    if not DocumentoEnviado.objects.filter(pedido=pedido).exists():
        raise CondicaoNaoAtendida("Envie pelo menos um documento antes de concluir.")
    return executar(pedido, estados.CONCLUIR_DOCUMENTOS, autor)

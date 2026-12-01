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

from cartorio import estados, papeis, trilha
from cartorio.auditoria import registrar
from cartorio.confirmacoes import avancar_se_confirmado
from cartorio.documentos import PROVA_DE_IDENTIDADE, dados_do_documento
from cartorio.exigencias import documentos_e_regras
from cartorio.models import Caso, DocumentoEnviado, Pedido
from cartorio.pedidos import CondicaoNaoAtendida, executar, vinculos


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
    enviados = {documento.tipo: documento for documento in pedido.documentos.all()}
    lista = []
    for tipo, regra in documentos_e_regras(pedido):
        dados = dados_do_documento(tipo)
        lista.append({
            "tipo": tipo,
            "nome": dados["nome"],
            "descricao": dados["descricao"],
            "acao": dados["acao"],
            "regra": regra,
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
    # Primeiro o papel, pela matriz; depois o vínculo com este pedido.
    # First the role, through the matrix; then the link to this request.
    if autor is None or not papeis.pode(autor.papel, trilha.ENVIAR_DOCUMENTO):
        raise PermissionDenied("Este papel não envia documentos.")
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
    travado = Pedido.objects.select_for_update(no_key=True).get(pk=pedido.pk)
    _conferir_responsavel(travado, autor)

    if travado.estado != estados.EM_VERIFICACAO:
        raise CondicaoNaoAtendida("Os documentos só podem ser enviados durante a verificação.")
    if tipo not in {item["tipo"] for item in documentos_exigidos(travado)}:
        raise CondicaoNaoAtendida("Este documento não é exigido neste pedido.")

    documento, criado = DocumentoEnviado.objects.get_or_create(
        pedido=travado, tipo=tipo, defaults={"enviado_por": autor})
    if criado:
        # O envio não muda o estado do pedido, mas fica na trilha de auditoria.
        # The submission does not change the request state, but it goes into the audit trail.
        registrar(trilha.ENVIAR_DOCUMENTO, ator=autor, pedido=travado,
                  estado_anterior=travado.estado, estado_novo=travado.estado,
                  dados={"documento": tipo})
    return documento


@transaction.atomic
def concluir_envio(pedido, autor):
    """Transição 3: o responsável conclui o envio e o pedido aguarda as confirmações.

    Exige pelo menos um documento. Pode concluir faltando algum: nesse caso o
    parecer devolve o pedido para a verificação, citando a regra que exige o
    que faltou.

    Se as pessoas de confiança já confirmaram o evento, o pedido segue direto
    para o parecer (transição 4).

    Transition 3: the person answering for the request finishes the submission
    and the request waits for the confirmations.

    It requires at least one document. It may finish with something missing:
    the opinion then sends the request back to verification, citing the rule
    that requires what is missing.

    If the trusted people have already confirmed the event, the request goes
    straight on to the opinion (transition 4).
    """
    _conferir_responsavel(pedido, autor)
    if not DocumentoEnviado.objects.filter(pedido=pedido).exists():
        raise CondicaoNaoAtendida("Envie pelo menos um documento antes de concluir.")

    # Trava o caso antes do pedido, na mesma ordem usada ao registrar uma
    # confirmação. Assim, conclusão e confirmação simultâneas entram em fila.
    # Locks the case before the request, in the same order used when a
    # confirmation is recorded. So a simultaneous finish and confirmation queue up.
    Caso.objects.select_for_update(no_key=True).get(pk=pedido.caso_id)
    concluido = executar(pedido, estados.CONCLUIR_DOCUMENTOS, autor)
    return avancar_se_confirmado(concluido)

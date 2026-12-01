"""Prova de vida do titular e cancelamento do caso (RF12).

Um caso aberto em nome de quem está vivo precisa parar. Quem pode cancelar:

- o titular, depois da prova de vida;
- a analista, com motivo.

A prova de vida é SIMULADA: o protótipo não confere rosto nem documento. O
que fica gravado é quem fez a prova, em qual caso e quando, e a trilha de
auditoria recebe o evento com a palavra "simulada".

A mudança de estado continua em cartorio/pedidos.py, que recusa o
cancelamento pelo titular enquanto a prova não estiver gravada. Este arquivo
grava a prova e chama o cancelamento na mesma operação de banco: ou ficam os
dois, ou nenhum.

The holder's proof of life and the cancellation of the case (RF12).

A case opened in the name of someone who is alive has to stop. Who may cancel:

- the holder, after the proof of life;
- the analyst, with a reason.

The proof of life is SIMULATED: the prototype checks no face and no document.
What gets stored is who gave the proof, in which case and when, and the audit
trail receives the event with the word "simulada".

The state change stays in cartorio/pedidos.py, which refuses the holder's
cancellation while the proof is not stored. This file stores the proof and
calls the cancellation in the same database operation: either both stay, or
neither.
"""
from django.core.exceptions import PermissionDenied
from django.db import transaction

from cartorio import estados, papeis, trilha
from cartorio.auditoria import registrar
from cartorio.models import Caso, ProvaDeVida, Usuario
from cartorio.pedidos import cancelar_caso


def caso_aberto_do_titular(titular):
    """Caso em aberto em nome do titular, ou None. Cada titular tem no máximo um.

    Open case in the holder's name, or None. Each holder has at most one.
    """
    return (
        Caso.objects.filter(titular=titular, cancelado_em__isnull=True)
        .select_related("titular", "comunicado_por")
        .first()
    )


def situacao_dos_pedidos(caso):
    """Separa os pedidos do caso pelo que o cancelamento faz com cada um.

    Pedido em andamento é encerrado. Pedido já executado, ou encerrado antes,
    não muda.

    Splits the case's requests by what the cancellation does to each one.

    An ongoing request is closed. A request already executed, or closed
    before, does not change.
    """
    pedidos = list(caso.pedidos.select_related("beneficiario").order_by("id"))
    return {
        "em_andamento": [pedido for pedido in pedidos if not pedido.finalizado],
        "executados": [pedido for pedido in pedidos if pedido.estado == estados.EXECUTADO],
        "encerrados": [pedido for pedido in pedidos if pedido.estado == estados.ENCERRADO],
    }


def pode_cancelar(caso, usuario):
    """Diz se a tela mostra o cancelamento para esta pessoa. A conferência que vale é a de cancelar_caso().

    Só o titular do próprio caso ou a analista, em caso que não foi cancelado
    e que ainda tem pedido em andamento.

    Tells whether the screen shows the cancellation to this person. The check
    that counts is the one in cancelar_caso().

    Only the holder of the case itself or the analyst, in a case that was not
    cancelled and still has an ongoing request.
    """
    if caso.cancelado_em is not None or not papeis.pode(usuario.papel, estados.CANCELAR_CASO):
        return False
    if usuario.papel == Usuario.Papel.TITULAR and usuario.pk != caso.titular_id:
        return False
    return any(not pedido.finalizado for pedido in caso.pedidos.all())


@transaction.atomic
def cancelar_com_prova_de_vida(caso, titular, motivo):
    """O titular prova que está vivo (simulado) e cancela o caso aberto em nome dele.

    Só o titular do próprio caso. Se o cancelamento for recusado, por falta de
    motivo ou porque o caso já foi cancelado, a prova de vida também não fica
    gravada.

    The holder proves they are alive (simulated) and cancels the case opened in their name.

    Only the holder of the case itself. If the cancellation is refused, for
    lack of a reason or because the case was already cancelled, the proof of
    life is not stored either.
    """
    travado = Caso.objects.select_for_update(no_key=True).get(pk=caso.pk)
    if titular.pk != travado.titular_id or not papeis.pode(titular.papel, trilha.PROVA_DE_VIDA):
        raise PermissionDenied("Só o titular do caso faz a prova de vida.")

    # Trava os pedidos antes do primeiro registro na trilha, na mesma ordem das outras operações.
    # Locks the requests before the first trail record, in the same order as the other operations.
    list(travado.pedidos.select_for_update(no_key=True).order_by("id"))

    _, criada = ProvaDeVida.objects.get_or_create(caso=travado, defaults={"titular": titular})
    if criada:
        registrar(trilha.PROVA_DE_VIDA, ator=titular, caso=travado)
    return cancelar_caso(travado, titular, motivo)

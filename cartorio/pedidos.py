"""Andamento dos casos e dos pedidos (RF7).

É o único lugar que muda o estado de um pedido. Cada mudança confere três
coisas, nesta ordem: a tabela de cartorio/estados.py aceita a ação no estado
atual, quem disparou tem o vínculo exigido pela tabela, e a transição fica
gravada no histórico.

As condições que dependem de dados de outras tarefas (as duas confirmações, o
prazo de contestação, as saídas permitidas pelo parecer) entram junto com
essas tarefas, chamando as funções daqui.

Progress of cases and requests (RF7).

This is the only place that changes a request's state. Each change checks
three things, in this order: the table in cartorio/estados.py accepts the
action in the current state, whoever triggered it has the link the table
requires, and the transition is written to the history.

Conditions that depend on data from other tasks (the two confirmations, the
contestation deadline, the exits allowed by the opinion) arrive with those
tasks, calling the functions in this file.
"""
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils import timezone

from cartorio import estados
from cartorio.cadastro import versao_vigente
from cartorio.models import Caso, Pedido, RegistroTransicao, Usuario


class CondicaoNaoAtendida(Exception):
    """A ação existe na tabela, mas uma condição dela não foi cumprida.

    The action is in the table, but one of its conditions was not met.
    """


def _vinculos(titular, versao, autor, beneficiario_id=None):
    """Vínculos de uma pessoa com um caso, nos termos da tabela de transições.

    Sem autor, quem age é o sistema. Com beneficiario_id, diz também se a
    pessoa responde por aquele pedido ou pelo pedido de outro beneficiário.

    Links between a person and a case, in the terms of the transition table.

    With no author, the system is acting. With beneficiario_id, it also tells
    whether the person answers for that request or for another beneficiary's.
    """
    if autor is None:
        return {estados.SISTEMA}

    achados = set()
    if autor.papel == Usuario.Papel.ASSESSOR:
        achados.add(estados.ASSESSOR)
    if autor.papel == Usuario.Papel.ANALISTA:
        achados.add(estados.ANALISTA)
    if autor.pk == titular.pk:
        achados.add(estados.TITULAR)

    # O representante legal age no lugar do beneficiário que representa.
    # The legal representative acts in place of the beneficiary they represent.
    for beneficiario in versao.beneficiarios.all():
        if autor.pk not in (beneficiario.usuario_id, beneficiario.representante_id):
            continue
        achados.add(estados.BENEFICIARIO)
        if beneficiario_id is not None:
            if beneficiario.pk == beneficiario_id:
                achados.add(estados.RESPONSAVEL)
            else:
                achados.add(estados.OUTRO_BENEFICIARIO)

    if versao.pessoas_confianca.filter(usuario=autor).exists():
        achados.add(estados.PESSOA_CONFIANCA)
    return achados


def vinculos(pedido, autor):
    """Vínculos de uma pessoa com um pedido (ver _vinculos).

    Links between a person and a request (see _vinculos).
    """
    caso = pedido.caso
    return _vinculos(caso.titular, caso.versao, autor, pedido.beneficiario_id)


def _conferir_autor(linha, vinculos_do_autor):
    """Levanta PermissionDenied se nenhum vínculo do autor está na linha da tabela.

    Raises PermissionDenied when none of the author's links is in the table row.
    """
    if not vinculos_do_autor & set(linha.quem):
        raise PermissionDenied("Este perfil não pode fazer esta ação neste pedido.")


def _registrar(pedido, linha, autor, detalhe=""):
    return RegistroTransicao.objects.create(
        pedido=pedido,
        numero=linha.numero,
        de=linha.de,
        para=linha.para,
        acao=linha.acao,
        autor=autor,
        detalhe=detalhe,
    )


@transaction.atomic
def abrir_caso(titular, comunicado_por):
    """Transição 1: comunica o evento e cria um pedido para cada beneficiário.

    Exige titular com cadastro ativo e sem outro caso em aberto. Quem comunica
    é o assessor ou um beneficiário do cadastro (ou o representante dele).

    Transition 1: reports the event and creates one request per beneficiary.

    It requires a holder with an active registration and no other open case.
    The event is reported by the advisor or by a beneficiary of the
    registration (or their representative).
    """
    # Trava a linha do titular: o cadastro não muda e ninguém abre outro caso no meio.
    # Locks the holder's row: the registration does not change and nobody opens another case meanwhile.
    Usuario.objects.select_for_update().get(pk=titular.pk)

    versao = versao_vigente(titular)
    if titular.papel != Usuario.Papel.TITULAR or versao is None:
        raise CondicaoNaoAtendida("Esta pessoa não tem cadastro de beneficiários ativo.")

    linha = estados.transicao(estados.NADA, estados.COMUNICAR_EVENTO)
    _conferir_autor(linha, _vinculos(titular, versao, comunicado_por))

    if Caso.objects.filter(titular=titular, cancelado_em__isnull=True).exists():
        raise CondicaoNaoAtendida("Já existe um caso aberto para este titular.")

    caso = Caso.objects.create(titular=titular, versao=versao, comunicado_por=comunicado_por)
    for beneficiario in versao.beneficiarios.all():
        pedido = Pedido.objects.create(caso=caso, beneficiario=beneficiario, estado=linha.para)
        _registrar(pedido, linha, comunicado_por)
    return caso


def _aplicar(pedido, acao, autor, detalhe):
    """Aplica uma linha da tabela a um pedido e grava o histórico.

    Applies one table row to a request and writes the history.
    """
    # Lê o pedido de novo, travado: duas ações ao mesmo tempo entram em fila,
    # e a segunda já enxerga o estado deixado pela primeira.
    # Reads the request again, locked: two simultaneous actions queue up, and
    # the second one already sees the state left by the first.
    travado = Pedido.objects.select_for_update().get(pk=pedido.pk)

    linha = estados.transicao(travado.estado, acao)
    _conferir_autor(linha, vinculos(travado, autor))

    _registrar(travado, linha, autor, detalhe)
    travado.estado = linha.para
    travado.save(update_fields=["estado", "atualizado_em"])
    return travado


@transaction.atomic
def executar(pedido, acao, autor=None, detalhe=""):
    """Executa uma ação em um pedido e devolve o pedido atualizado.

    autor=None significa que quem age é o sistema. Levanta TransicaoInvalida
    se a tabela não aceita a ação no estado atual, e PermissionDenied se o
    autor não tem o vínculo exigido.

    Runs an action on a request and returns the updated request.

    autor=None means the system is acting. Raises TransicaoInvalida when the
    table does not accept the action in the current state, and
    PermissionDenied when the author lacks the required link.
    """
    # Estas duas ações valem para o caso inteiro e têm função própria.
    # These two actions apply to the whole case and have their own functions.
    if acao == estados.COMUNICAR_EVENTO:
        raise ValueError("Use abrir_caso() para comunicar o evento.")
    if acao == estados.CANCELAR_CASO:
        raise ValueError("Use cancelar_caso() para cancelar o caso.")
    return _aplicar(pedido, acao, autor, detalhe)


@transaction.atomic
def cancelar_caso(caso, autor, motivo):
    """Transição 14: cancela o caso e encerra todos os pedidos em andamento.

    Quem cancela é o titular do caso ou o analista. Pedido já executado ou
    encerrado não é alterado.

    Transition 14: cancels the case and closes every ongoing request.

    The case is cancelled by its holder or by the analyst. A request that was
    already executed or closed is left untouched.
    """
    travado = Caso.objects.select_for_update().get(pk=caso.pk)

    linha = estados.transicao(estados.EVENTO_COMUNICADO, estados.CANCELAR_CASO)
    _conferir_autor(linha, _vinculos(travado.titular, travado.versao, autor))

    motivo = motivo.strip()
    if not motivo:
        raise CondicaoNaoAtendida("Informe o motivo do cancelamento.")
    if travado.cancelado_em is not None:
        raise CondicaoNaoAtendida("Este caso já foi cancelado.")

    em_andamento = [pedido for pedido in travado.pedidos.all() if not pedido.finalizado]
    if not em_andamento:
        raise CondicaoNaoAtendida("Não há pedido em andamento neste caso.")
    for pedido in em_andamento:
        _aplicar(pedido, estados.CANCELAR_CASO, autor, motivo)

    travado.cancelado_em = timezone.now()
    travado.cancelado_por = autor
    travado.motivo_cancelamento = motivo
    travado.save(update_fields=["cancelado_em", "cancelado_por", "motivo_cancelamento"])
    return travado

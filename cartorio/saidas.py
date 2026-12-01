"""Escolha e execução da saída: portabilidade ou resgate (RF11).

Com o pedido liberado, o beneficiário (ou o representante) vê a conta das
saídas que o parecer permite e escolhe uma. A conta é do motor de regras
(ver motor/saida.py). A escolha é gravada junto com a conta, a transição 13 é
executada uma única vez e a liquidação é simulada: nenhuma cota e nenhum
valor mudam de mãos de verdade.

O sistema mostra as contas e não recomenda nenhuma saída.

Choice and execution of the exit: portability or redemption (RF11).

Once the request is released, the beneficiary (or the representative) sees
the calculation of the exits the opinion allows and picks one. The
calculation comes from the rules engine (see motor/saida.py). The choice is
stored together with the calculation, transition 13 is executed only once
and the settlement is simulated: no share and no amount really change hands.

The system shows the calculations and recommends no exit.
"""
from django.db import transaction

from cartorio import estados, relogio, trilha
from cartorio.auditoria import registrar
from cartorio.models import Caso, Pedido, Saida
from cartorio.parecer import montar_caso
from cartorio.pedidos import CondicaoNaoAtendida, conferir, executar, saidas_do_parecer
from cartorio.valores import NOMES_DAS_SAIDAS, apresentar_saidas
from motor import calcular_saidas, carregar_regras


def saidas_permitidas(pedido):
    """Saídas que o parecer do pedido permite (ver pedidos.saidas_do_parecer).

    Exits the request's opinion allows (see pedidos.saidas_do_parecer).
    """
    return saidas_do_parecer(pedido)


def simular(pedido, hoje=None):
    """Chama o motor para fazer a conta das saídas do pedido na data de hoje do caso.

    Devolve o par (o que foi enviado ao motor, a conta devolvida), ou None se
    o titular não tem posição ou o país da estrutura não tem regra.

    Calls the engine to compute the request's exits on the case's date today.

    Returns the pair (what was sent to the engine, the calculation returned),
    or None when the holder has no position or the structure's country has no rule.
    """
    entrada = montar_caso(pedido, hoje or relogio.hoje(pedido.caso))
    regras = carregar_regras()
    if entrada is None or entrada["pais_estrutura"] not in regras:
        return None
    return entrada, calcular_saidas(entrada, regras)


@transaction.atomic
def escolher_saida(pedido, autor, tipo):
    """Transição 13: grava a saída escolhida, com a conta, e executa o pedido uma única vez.

    Só o responsável pelo pedido escolhe, só entre as saídas que o parecer
    permite, e só com o pedido aguardando a escolha. Se alguma conferência
    falhar, nada é gravado.

    Transition 13: stores the chosen exit, with its calculation, and executes the request only once.

    Only the person answering for the request chooses, only among the exits
    the opinion allows, and only while the request is waiting for the choice.
    If any check fails, nothing is stored.
    """
    # Trava o caso e depois o pedido, na mesma ordem das outras operações.
    # Locks the case and then the request, in the same order as the other operations.
    caso = Caso.objects.select_for_update(no_key=True).get(pk=pedido.caso_id)
    travado = Pedido.objects.select_for_update(no_key=True).get(pk=pedido.pk)

    conferir(travado, estados.ESCOLHER_SAIDA, autor)
    if tipo not in NOMES_DAS_SAIDAS:
        raise CondicaoNaoAtendida("Escolha entre portabilidade e resgate.")
    if tipo not in saidas_do_parecer(travado):
        raise CondicaoNaoAtendida("O parecer deste pedido não permite esta saída.")
    simulacao = simular(travado, relogio.hoje(caso))
    if simulacao is None:
        raise CondicaoNaoAtendida("Não há posição ou regra cadastrada para fazer a conta desta saída.")
    entrada, calculo = simulacao

    Saida.objects.create(pedido=travado, tipo=tipo, escolhida_por=autor, entrada=entrada, calculo=calculo)
    executado = executar(travado, estados.ESCOLHER_SAIDA, autor, detalhe=NOMES_DAS_SAIDAS[tipo])
    # A trilha diz o que foi executado. Os valores ficam na saída, fora da trilha.
    # The trail says what was executed. The amounts stay in the exit record, outside the trail.
    registrar(trilha.LIQUIDAR_SAIDA, pedido=executado,
              estado_anterior=executado.estado, estado_novo=executado.estado, dados={"saida": tipo})
    return executado


def apresentar(pedido, hoje=None):
    """Conta das saídas de um pedido que aguarda a escolha, pronta para a tela. None se não há o que mostrar.

    Devolve também a data de referência usada, para a tela conferir que a
    conta não mudou entre abrir a página e confirmar.

    Exit calculation of a request waiting for the choice, ready for the screen. None when there is nothing to show.

    It also returns the reference date used, so the screen can check that the
    calculation did not change between opening the page and confirming.
    """
    permitidas = saidas_do_parecer(pedido)
    simulacao = simular(pedido, hoje)
    if not permitidas or simulacao is None:
        return None
    entrada, calculo = simulacao
    contas = apresentar_saidas(calculo, permitidas)
    contas["referencia"] = entrada["data_referencia"]
    contas["permitidas"] = permitidas
    return contas


def apresentar_executada(saida):
    """Saída já executada, com a conta gravada na hora da execução, pronta para a tela.

    Exit already executed, with the calculation stored at execution time, ready for the screen.
    """
    contas = apresentar_saidas(saida.calculo, [saida.tipo])
    return {
        "tipo": saida.tipo,
        "nome": saida.get_tipo_display(),
        "protocolo": saida.protocolo,
        "registrada_em": saida.registrada_em,
        "contas": contas,
    }

"""Contas do prazo de contestação (RF10).

Este arquivo é só a conta com datas: não usa banco, tela nem relógio. Quem
chama informa que dia é hoje. O prazo é contado em dias corridos e inclui o
último dia: um pedido aprovado no dia 1, com prazo de 30 dias, pode ser
contestado até o dia 31, e o prazo vence no dia 32.

Quem grava a data-limite e move o pedido é cartorio/pedidos.py e
cartorio/contestacao.py.

Calculations for the contestation deadline (RF10).

This file is only date arithmetic: it uses no database, screen or clock. The
caller says what day today is. The deadline is counted in calendar days and
includes the last day: a request approved on day 1, with a 30-day deadline,
can be contested until day 31, and the deadline expires on day 32.

cartorio/pedidos.py and cartorio/contestacao.py store the deadline and move
the request.
"""
from datetime import timedelta


def data_limite(inicio, dias):
    """Último dia em que o pedido pode ser contestado.

    Last day on which the request can be contested.
    """
    if dias < 0:
        raise ValueError("O prazo em dias não pode ser negativo.")
    return inicio + timedelta(days=dias)


def dias_restantes(hoje, limite):
    """Dias que faltam até a data-limite. Zero no último dia, negativo depois dele.

    Days left until the deadline. Zero on the last day, negative after it.
    """
    return (limite - hoje).days


def vencido(hoje, limite):
    """Diz se o prazo já passou. No último dia ele ainda está aberto.

    Tells whether the deadline has passed. On the last day it is still open.
    """
    return hoje > limite


def dias_para_vencer(hoje, limite):
    """Quantos dias faltam para o prazo vencer, contando a partir de hoje. No mínimo 1.

    É o que o relógio de teste precisa adiantar para o prazo vencer.

    How many days until the deadline expires, counting from today. At least 1.

    This is how far the test clock must be moved for the deadline to expire.
    """
    return max(dias_restantes(hoje, limite) + 1, 1)


def texto_do_prazo(hoje, limite):
    """Frase curta sobre o prazo, para a tela.

    Short sentence about the deadline, for the screen.
    """
    restantes = dias_restantes(hoje, limite)
    if restantes < 0:
        return "O prazo terminou"
    if restantes == 0:
        return "Hoje é o último dia"
    if restantes == 1:
        return "Falta 1 dia"
    return f"Faltam {restantes} dias"

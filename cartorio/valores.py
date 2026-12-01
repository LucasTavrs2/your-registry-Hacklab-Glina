"""Apresentação da conta das saídas, em linguagem simples (RF11).

Este arquivo só transforma o resultado do motor (ver motor/saida.py) no que a
tela mostra: números no formato brasileiro e a conta do resgate linha a linha.
É Python puro: não usa banco, tela nem relógio, e não refaz conta nenhuma.

Os valores são de uma moeda fictícia, sem símbolo.

Presentation of the exit calculation, in plain language (RF11).

This file only turns the engine's result (see motor/saida.py) into what the
screen shows: numbers in Brazilian format and the redemption calculation line
by line. It is plain Python: it uses no database, screen or clock, and it
redoes no calculation.

Amounts are in a fictional currency, with no symbol.
"""
from datetime import date
from decimal import Decimal

PORTABILIDADE = "portabilidade"
RESGATE = "resgate"

NOMES_DAS_SAIDAS = {
    PORTABILIDADE: "Portabilidade",
    RESGATE: "Resgate",
}


def formatar_numero(valor, casas=None):
    """Número no formato brasileiro: ponto nos milhares e vírgula nos decimais.

    Com casas, fixa o número de casas decimais (2 para dinheiro). Sem casas,
    mostra as que o número tiver, sem zeros à direita.

    Number in Brazilian format: dot for thousands and comma for decimals.

    With casas, it fixes the number of decimal places (2 for money). Without
    it, it shows the places the number has, with no trailing zeros.
    """
    numero = Decimal(str(valor))
    if casas is None:
        texto = f"{numero.normalize():f}"
    else:
        texto = f"{numero:.{casas}f}"
    inteiro, _, decimais = texto.partition(".")
    sinal = "-" if inteiro.startswith("-") else ""
    inteiro = inteiro.lstrip("-")
    grupos = []
    while len(inteiro) > 3:
        grupos.insert(0, inteiro[-3:])
        inteiro = inteiro[:-3]
    grupos.insert(0, inteiro)
    return sinal + ".".join(grupos) + (f",{decimais}" if decimais else "")


def formatar_valor(valor):
    """Valor em dinheiro, como 5.700,00.

    Money amount, such as 5.700,00.
    """
    return formatar_numero(valor, casas=2)


def _meses(meses):
    return "1 mês completo" if meses == 1 else f"{meses} meses completos"


def apresentar_saidas(calculo, permitidas):
    """Prepara a conta das duas saídas para a tela, marcando as que o parecer permite.

    calculo: o que motor.calcular_saidas() devolveu.
    permitidas: lista de saídas do parecer, como ["portabilidade", "resgate"].

    Prepares the calculation of both exits for the screen, flagging the ones the opinion allows.

    calculo: what motor.calcular_saidas() returned.
    permitidas: list of exits from the opinion, such as ["portabilidade", "resgate"].
    """
    cotas = formatar_numero(calculo["cotas"])
    valor_bruto = formatar_valor(calculo["valor_bruto"])
    resgate = calculo[RESGATE]
    data_aporte = date.fromisoformat(resgate["data_aporte"])
    taxa = formatar_numero(resgate["taxa_percentual"])

    linhas = [
        {
            "texto": "Parte do beneficiário",
            "conta": f"{formatar_numero(calculo['percentual'])}% de "
                     f"{formatar_numero(calculo['cotas_do_titular'])} cotas",
            "valor": f"{cotas} cotas",
        },
        {
            "texto": "Valor bruto",
            "conta": f"{cotas} cotas a {formatar_valor(calculo['valor_cota'])} cada",
            "valor": valor_bruto,
        },
        {
            "texto": "Penalidade de saída antecipada",
            "conta": f"{taxa}% do valor bruto. O aporte foi em {data_aporte:%d/%m/%Y}, há "
                     f"{_meses(resgate['meses'])}: faixa de {resgate['faixa']}",
            "valor": f"- {formatar_valor(resgate['penalidade'])}",
            "regra": resgate["regra"],
        },
        {
            "texto": "Valor líquido do resgate",
            "conta": "Valor bruto menos a penalidade",
            "valor": formatar_valor(resgate["valor_liquido"]),
            "total": True,
        },
    ]

    return {
        "data_referencia": date.fromisoformat(calculo["data_referencia"]),
        "cotas": cotas,
        "valor_bruto": valor_bruto,
        PORTABILIDADE: {
            "permitida": PORTABILIDADE in permitidas,
            "cotas": cotas,
        },
        RESGATE: {
            "permitida": RESGATE in permitidas,
            "taxa": taxa,
            "penalidade": formatar_valor(resgate["penalidade"]),
            "valor_liquido": formatar_valor(resgate["valor_liquido"]),
            "regra": resgate["regra"],
            "linhas": linhas,
        },
    }

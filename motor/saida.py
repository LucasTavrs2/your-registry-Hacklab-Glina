"""Conta das duas saídas do beneficiário: portabilidade e resgate (RF11).

Função pura, como o resto do motor: não acessa banco, não lê o relógio e não
altera o caso recebido. A data de referência vem pronta no caso.

Na portabilidade, as cotas passam para o beneficiário e não há penalidade. No
resgate, as cotas viram valor, com a penalidade de saída antecipada do país
da estrutura (item 9 da regra), pela faixa de meses completos desde o aporte.

Os valores usam Decimal, para a conta com dinheiro não ter erro de
arredondamento, e saem como texto, para caber em JSON sem perder casas.

Calculation of the beneficiary's two exits: portability and redemption (RF11).

Pure function, like the rest of the engine: no database access, no clock
reads, and the case is never changed. The reference date arrives in the case.

With portability, the shares pass to the beneficiary and there is no penalty.
With redemption, the shares become an amount, with the early-exit penalty of
the structure's country (item 9 of the rule), by the bracket of full months
since the deposit.

Amounts use Decimal, so the money arithmetic has no rounding error, and are
returned as text, so they fit in JSON without losing decimal places.
"""
from datetime import date
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal

from motor.regras import citar

PORTABILIDADE = "portabilidade"
RESGATE = "resgate"

CENTAVO = Decimal("0.01")
# Uma cota pode ser dividida em até quatro casas, quando o percentual não fecha em cotas inteiras.
# A share can be split into up to four decimal places, when the percentage does not yield whole shares.
FRACAO_DE_COTA = Decimal("0.0001")


def meses_desde(data_aporte, data_referencia):
    """Meses completos entre o aporte e a data de referência. Nunca é negativo.

    Um mês só conta quando o dia do aporte já chegou: de 28/03 a 27/11 são 7
    meses, e de 28/03 a 28/11 são 8.

    Full months between the deposit and the reference date. Never negative.

    A month only counts once the deposit's day has come: from 03-28 to 11-27
    there are 7 months, and from 03-28 to 11-28 there are 8.
    """
    meses = (data_referencia.year - data_aporte.year) * 12 + data_referencia.month - data_aporte.month
    if data_referencia.day < data_aporte.day:
        meses -= 1
    return max(meses, 0)


def faixa_de_penalidade(regra, meses):
    """Faixa da penalidade de resgate para os meses desde o aporte.

    Devolve a taxa (Decimal) e o texto da faixa, como "menos de 12 meses". O
    limite de cada faixa não entra nela: com 12 meses exatos já vale a segunda.

    Redemption penalty bracket for the months since the deposit.

    Returns the rate (Decimal) and the bracket text, such as "menos de 12
    meses". Each bracket's limit is not part of it: at exactly 12 months the
    second bracket already applies.
    """
    anterior = None
    for faixa in regra["penalidade_resgate"]:
        limite = faixa["ate_meses"]
        if limite is None or meses < limite:
            taxa = Decimal(str(faixa["taxa"]))
            if limite is None:
                texto = f"{anterior} meses ou mais" if anterior is not None else "qualquer prazo"
            elif anterior is None:
                texto = f"menos de {limite} meses"
            else:
                texto = f"de {anterior} a menos de {limite} meses"
            return taxa, texto
        anterior = limite
    raise ValueError(f"A regra {regra['pais']} não tem faixa de penalidade para {meses} meses.")


def calcular_saidas(caso, regras):
    """Faz a conta da portabilidade e do resgate para o beneficiário do caso.

    caso: dicionário no formato do contrato (ver casos/README.md).
    regras: dicionário devolvido por motor.carregar_regras().

    A conta não diz qual saída o pedido pode usar: isso está no parecer, em
    exigencias.saidas_permitidas.

    Computes portability and redemption for the case's beneficiary.

    caso: dict in the contract format (see casos/README.md).
    regras: dict returned by motor.carregar_regras().

    The calculation does not say which exit the request may use: that is in
    the opinion, under exigencias.saidas_permitidas.
    """
    pais_estrutura = caso["pais_estrutura"]
    if pais_estrutura not in regras:
        raise ValueError(f"País da estrutura sem regra cadastrada: {pais_estrutura}")
    regra = regras[pais_estrutura]

    posicao = caso["posicao"]
    percentual = Decimal(str(caso["beneficiario"]["percentual"]))
    cotas_do_titular = Decimal(str(posicao["cotas"]))
    valor_cota = Decimal(str(posicao["valor_cota"])).quantize(CENTAVO)

    # A parte do beneficiário é arredondada para baixo: a soma das partes nunca passa do total.
    # The beneficiary's part is rounded down: the parts never add up to more than the total.
    cotas = (cotas_do_titular * percentual / 100).quantize(FRACAO_DE_COTA, rounding=ROUND_DOWN)
    valor_bruto = (cotas * valor_cota).quantize(CENTAVO, rounding=ROUND_HALF_UP)

    data_aporte = date.fromisoformat(posicao["data_aporte"])
    data_referencia = date.fromisoformat(caso["data_referencia"])
    meses = meses_desde(data_aporte, data_referencia)
    taxa, faixa = faixa_de_penalidade(regra, meses)
    penalidade = (valor_bruto * taxa).quantize(CENTAVO, rounding=ROUND_HALF_UP)

    return {
        "caso_id": caso["caso_id"],
        "beneficiario_id": caso["beneficiario"]["id"],
        "data_referencia": caso["data_referencia"],
        "percentual": _texto(percentual),
        "cotas_do_titular": _texto(cotas_do_titular),
        "cotas": _texto(cotas),
        "valor_cota": str(valor_cota),
        "valor_bruto": str(valor_bruto),
        PORTABILIDADE: {
            "cotas": _texto(cotas),
            "penalidade": "0.00",
        },
        RESGATE: {
            "data_aporte": posicao["data_aporte"],
            "meses": meses,
            "faixa": faixa,
            "taxa_percentual": _texto(taxa * 100),
            "penalidade": str(penalidade),
            "valor_liquido": str(valor_bruto - penalidade),
            "regra": citar(regra, "penalidade_resgate"),
        },
    }


def _texto(numero):
    """Número em texto, sem zeros à direita: 600.0000 vira "600" e 0.05 * 100 vira "5".

    Number as text, with no trailing zeros: 600.0000 becomes "600" and 0.05 * 100 becomes "5".
    """
    return f"{numero.normalize():f}"

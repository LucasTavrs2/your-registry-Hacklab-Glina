"""Testes da conta das saídas (RF11), sem banco: portabilidade, resgate e penalidade.

Os resgates esperados são os de docs/familias.md. A faixa de 2% não aparece
nas famílias e é coberta aqui, só com datas.

Tests of the exit calculation (RF11), with no database: portability,
redemption and penalty.

The expected redemptions are those in docs/familias.md. The 2% bracket does
not show up in the families and is covered here, with dates only.
"""
import copy
import json
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from cartorio.valores import apresentar_saidas, formatar_numero, formatar_valor
from motor import calcular_saidas, carregar_regras
from motor.saida import faixa_de_penalidade, meses_desde

RAIZ = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def regras():
    return carregar_regras()


def _caso(arquivo):
    return json.loads((RAIZ / "casos" / arquivo).read_text(encoding="utf-8"))["caso"]


def _caso_com(aporte, referencia, cotas=1000, percentual=60, valor_cota=10.0, pais="ALV"):
    caso = _caso("01-marina-completo.json")
    caso["pais_estrutura"] = pais
    caso["data_referencia"] = referencia
    caso["posicao"] = {"cotas": cotas, "valor_cota": valor_cota, "data_aporte": aporte}
    caso["beneficiario"]["percentual"] = percentual
    return caso


# --- Meses desde o aporte / Months since the deposit --------------------------

@pytest.mark.parametrize("aporte, referencia, esperado", [
    (date(2026, 3, 28), date(2026, 11, 28), 8),    # família Duarte
    (date(2024, 5, 28), date(2026, 11, 28), 30),   # família Mendes
    (date(2026, 3, 28), date(2026, 11, 27), 7),    # um dia antes de completar o mês
    (date(2026, 3, 28), date(2027, 3, 27), 11),
    (date(2026, 3, 28), date(2027, 3, 28), 12),
    (date(2026, 1, 31), date(2026, 2, 28), 0),     # mês curto: ainda não completou
    (date(2026, 1, 31), date(2026, 3, 31), 2),
    (date(2026, 11, 28), date(2026, 11, 28), 0),
    (date(2026, 12, 1), date(2026, 11, 28), 0),    # aporte depois da referência não fica negativo
])
def test_meses_completos_desde_o_aporte(aporte, referencia, esperado):
    assert meses_desde(aporte, referencia) == esperado


# --- Faixas da penalidade / Penalty brackets ----------------------------------

@pytest.mark.parametrize("meses, taxa, faixa", [
    (0, "0.05", "menos de 12 meses"),
    (11, "0.05", "menos de 12 meses"),
    (12, "0.02", "de 12 a menos de 24 meses"),
    (23, "0.02", "de 12 a menos de 24 meses"),
    (24, "0.0", "24 meses ou mais"),
    (240, "0.0", "24 meses ou mais"),
])
def test_faixas_de_alvor(regras, meses, taxa, faixa):
    assert faixa_de_penalidade(regras["ALV"], meses) == (Decimal(taxa), faixa)


@pytest.mark.parametrize("meses, taxa", [(11, "0.08"), (12, "0.03"), (24, "0.0")])
def test_faixas_de_brisa(regras, meses, taxa):
    assert faixa_de_penalidade(regras["BRI"], meses)[0] == Decimal(taxa)


# --- Resgates esperados das famílias / Expected redemptions of the families ---

@pytest.mark.parametrize("arquivo, cotas, bruto, meses, taxa, penalidade, liquido", [
    ("01-marina-completo.json", "600", "6000.00", 8, "5", "300.00", "5700.00"),
    ("08-tiago-completo.json", "600", "6000.00", 30, "0", "0.00", "6000.00"),
])
def test_resgates_esperados_de_docs_familias(regras, arquivo, cotas, bruto, meses, taxa, penalidade, liquido):
    saidas = calcular_saidas(_caso(arquivo), regras)
    assert (saidas["cotas"], saidas["valor_bruto"]) == (cotas, bruto)
    resgate = saidas["resgate"]
    assert (resgate["meses"], resgate["taxa_percentual"]) == (meses, taxa)
    assert (resgate["penalidade"], resgate["valor_liquido"]) == (penalidade, liquido)
    assert resgate["regra"] == "ALV v1.0 item 9"


def test_faixa_de_dois_por_cento_so_com_datas(regras):
    # Aporte há 18 meses: 2% de 6.000,00.
    # Deposit 18 months ago: 2% of 6,000.00.
    resgate = calcular_saidas(_caso_com("2025-05-28", "2026-11-28"), regras)["resgate"]
    assert (resgate["meses"], resgate["taxa_percentual"]) == (18, "2")
    assert (resgate["penalidade"], resgate["valor_liquido"]) == ("120.00", "5880.00")
    assert resgate["faixa"] == "de 12 a menos de 24 meses"


def test_a_faixa_muda_no_dia_em_que_o_aporte_completa_12_meses(regras):
    vespera = calcular_saidas(_caso_com("2026-03-28", "2027-03-27"), regras)["resgate"]
    no_dia = calcular_saidas(_caso_com("2026-03-28", "2027-03-28"), regras)["resgate"]
    assert (vespera["taxa_percentual"], vespera["penalidade"]) == ("5", "300.00")
    assert (no_dia["taxa_percentual"], no_dia["penalidade"]) == ("2", "120.00")


def test_penalidade_e_a_do_pais_da_estrutura(regras):
    # Clara mora em Brisa, mas a estrutura é de Alvor: vale a faixa de Alvor.
    # Clara lives in Brisa, but the structure is in Alvor: Alvor's bracket applies.
    clara = calcular_saidas(_caso("06-clara-completo.json"), regras)
    assert clara["resgate"]["regra"] == "ALV v1.0 item 9"
    # Com a estrutura em Brisa, o mesmo aporte de 8 meses paga 8%.
    # With the structure in Brisa, the same 8-month deposit pays 8%.
    em_brisa = calcular_saidas(_caso_com("2026-03-28", "2026-11-28", pais="BRI"), regras)["resgate"]
    assert (em_brisa["taxa_percentual"], em_brisa["penalidade"], em_brisa["regra"]) == (
        "8", "480.00", "BRI v1.0 item 9")


# --- Portabilidade / Portability ----------------------------------------------

def test_portabilidade_passa_as_cotas_sem_penalidade(regras):
    saidas = calcular_saidas(_caso("04-caio-com-representante.json"), regras)
    assert saidas["portabilidade"] == {"cotas": "400", "penalidade": "0.00"}
    assert saidas["valor_bruto"] == "4000.00"


# --- Arredondamento e garantias / Rounding and guarantees ---------------------

def test_parte_que_nao_fecha_em_cotas_inteiras_e_arredondada_para_baixo(regras):
    saidas = calcular_saidas(_caso_com("2026-03-28", "2026-11-28", cotas=1000, percentual=33.3333), regras)
    assert saidas["cotas"] == "333.333"
    assert saidas["valor_bruto"] == "3333.33"
    # 5% de 3.333,33 são 166,6665: a penalidade arredonda para o centavo mais próximo.
    # 5% of 3,333.33 is 166.6665: the penalty rounds to the nearest cent.
    assert saidas["resgate"]["penalidade"] == "166.67"
    assert saidas["resgate"]["valor_liquido"] == "3166.66"


def test_as_partes_somadas_nunca_passam_do_total_de_cotas(regras):
    partes = [
        Decimal(calcular_saidas(_caso_com("2026-03-28", "2026-11-28", cotas=1000, percentual=p), regras)["cotas"])
        for p in (33.3333, 33.3333, 33.3334)
    ]
    assert sum(partes) <= Decimal("1000")


def test_liquido_mais_penalidade_e_sempre_o_valor_bruto(regras):
    for percentual in (60, 40, 33.3333, 12.5, 0.01):
        saidas = calcular_saidas(_caso_com("2026-03-28", "2026-11-28", cotas=1237, percentual=percentual,
                                           valor_cota=10.37), regras)
        resgate = saidas["resgate"]
        assert Decimal(resgate["valor_liquido"]) + Decimal(resgate["penalidade"]) == Decimal(saidas["valor_bruto"])
        assert Decimal(resgate["penalidade"]) >= 0


def test_a_conta_nao_altera_o_caso_e_repete_o_mesmo_resultado(regras):
    caso = _caso("01-marina-completo.json")
    original = copy.deepcopy(caso)
    primeira = calcular_saidas(caso, regras)
    assert caso == original
    assert calcular_saidas(caso, regras) == primeira
    # O resultado cabe em JSON sem perder nada.
    # The result fits in JSON without losing anything.
    assert json.loads(json.dumps(primeira)) == primeira


def test_estrutura_sem_regra_e_erro_de_configuracao(regras):
    with pytest.raises(ValueError):
        calcular_saidas(_caso_com("2026-03-28", "2026-11-28", pais="ZZZ"), regras)


# --- Apresentação / Presentation ----------------------------------------------

@pytest.mark.parametrize("valor, esperado", [
    ("5700.00", "5.700,00"),
    ("300", "300,00"),
    ("0", "0,00"),
    ("1234567.5", "1.234.567,50"),
    ("-300.00", "-300,00"),
])
def test_valor_no_formato_brasileiro(valor, esperado):
    assert formatar_valor(valor) == esperado


@pytest.mark.parametrize("valor, esperado", [
    ("600", "600"), ("1000", "1.000"), ("333.3330", "333,333"), ("60.0", "60"), ("0.5", "0,5"),
])
def test_numero_sem_zeros_sobrando(valor, esperado):
    assert formatar_numero(valor) == esperado


def test_conta_do_resgate_linha_a_linha_como_em_docs_familias(regras):
    contas = apresentar_saidas(calcular_saidas(_caso("01-marina-completo.json"), regras), ["portabilidade", "resgate"])
    linhas = contas["resgate"]["linhas"]
    assert [linha["valor"] for linha in linhas] == ["600 cotas", "6.000,00", "- 300,00", "5.700,00"]
    assert linhas[0]["conta"] == "60% de 1.000 cotas"
    assert linhas[1]["conta"] == "600 cotas a 10,00 cada"
    assert "5% do valor bruto" in linhas[2]["conta"]
    assert "28/03/2026" in linhas[2]["conta"]
    assert "8 meses completos" in linhas[2]["conta"]
    assert linhas[2]["regra"] == "ALV v1.0 item 9"
    assert contas["resgate"]["valor_liquido"] == "5.700,00"
    assert contas["data_referencia"] == date(2026, 11, 28)


def test_apresentacao_marca_so_as_saidas_que_o_parecer_permite(regras):
    calculo = calcular_saidas(_caso("04-caio-com-representante.json"), regras)
    contas = apresentar_saidas(calculo, ["portabilidade"])
    assert contas["portabilidade"]["permitida"] is True
    assert contas["resgate"]["permitida"] is False
    assert contas["portabilidade"]["cotas"] == "400"


def test_textos_da_conta_nao_prometem_rentabilidade_nem_recomendam(regras):
    contas = apresentar_saidas(calcular_saidas(_caso("01-marina-completo.json"), regras), ["portabilidade", "resgate"])
    texto = json.dumps(contas, default=str, ensure_ascii=False).lower()
    for termo in ("recomend", "rentab", "lucro", "garant", "melhor opção", "vale a pena"):
        assert termo not in texto

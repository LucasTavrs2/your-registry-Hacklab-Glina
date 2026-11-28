"""Testes da regra de conflito entre países.

Tests of the conflict rule between countries.
"""
import pytest

from motor import avaliar, carregar_regras
from motor.conflito import combinar_regras


@pytest.fixture(scope="module")
def regras():
    return carregar_regras()


def _valores(efetiva):
    """Só os valores da regra efetiva, sem a regra de origem.

    Only the values of the effective rule, without the source rule.
    """
    return {
        "documentos": {documento for documento, _ in efetiva["documentos"]},
        "confirmacoes_minimas": efetiva["confirmacoes_minimas"][0],
        "exige_revisao_analista": efetiva["exige_revisao_analista"][0],
        "prazo_contestacao_dias": efetiva["prazo_contestacao_dias"][0],
        "recebimento": efetiva["recebimento"][0],
        "maioridade": efetiva["maioridade"][0],
        "menor_exige_representante": efetiva["menor_exige_representante"][0],
        "menor_saidas": set(efetiva["menor_saidas"]),
        "saidas_adulto": set(efetiva["saidas_adulto"]),
    }


def test_mesmo_pais_aplica_uma_regra_so(regras):
    efetiva = combinar_regras(regras["ALV"], regras["ALV"])
    assert [regra["pais"] for regra in efetiva["aplicaveis"]] == ["ALV"]
    assert efetiva["prazo_contestacao_dias"][0] == 30
    assert efetiva["recebimento"][0] == "direto"


def test_paises_diferentes_vale_a_mais_restritiva(regras):
    efetiva = combinar_regras(regras["ALV"], regras["BRI"])
    assert [regra["pais"] for regra in efetiva["aplicaveis"]] == ["ALV", "BRI"]

    prazo, origem = efetiva["prazo_contestacao_dias"]
    assert (prazo, origem["pais"]) == (45, "BRI")

    maioridade, origem = efetiva["maioridade"]
    assert (maioridade, origem["pais"]) == (21, "BRI")

    exige_analista, origem = efetiva["exige_revisao_analista"]
    assert (exige_analista, origem["pais"]) == (True, "BRI")

    recebimento, origem = efetiva["recebimento"]
    assert (recebimento, origem["pais"]) == ("indireto", "BRI")

    # Cada documento cita o país que o exige primeiro.
    # Each document cites the country that requires it first.
    origem_documento = {documento: regra["pais"] for documento, regra in efetiva["documentos"]}
    assert origem_documento["atestado_obito"] == "ALV"
    assert origem_documento["comprovante_vinculo"] == "BRI"


def test_ordem_dos_paises_nao_muda_as_exigencias(regras):
    ida = combinar_regras(regras["ALV"], regras["BRI"])
    volta = combinar_regras(regras["BRI"], regras["ALV"])
    assert _valores(ida) == _valores(volta)


def test_jovem_de_19_anos_em_brisa_e_menor(regras):
    # Em Alvor a maioridade é 18; em Brisa, 21. Vale a maior.
    # In Alvor the age of majority is 18; in Brisa, 21. The higher one applies.
    caso = {
        "caso_id": "CASO-TESTE",
        "pais_estrutura": "ALV",
        "data_referencia": "2026-11-28",
        "posicao": {"cotas": 1000, "valor_cota": 10.0, "data_aporte": "2026-03-28"},
        "beneficiario": {
            "id": "BEN-TESTE",
            "pais": "BRI",
            "percentual": 100,
            "idade": 19,
            "representante_id": None,
        },
        "documentos": ["atestado_obito", "documento_identidade", "prova_facial", "comprovante_vinculo"],
        "confirmacoes": ["GUARDIAO-1", "GUARDIAO-2"],
        "revisao_analista": "aprovada",
    }
    parecer = avaliar(caso, regras)
    assert parecer["decisao"] == "pede_documentos"
    assert [pendencia["tipo"] for pendencia in parecer["pendencias"]] == ["representante"]
    assert parecer["exigencias"]["recebimento"] == "representante_legal"
    assert parecer["exigencias"]["saidas_permitidas"] == ["portabilidade"]

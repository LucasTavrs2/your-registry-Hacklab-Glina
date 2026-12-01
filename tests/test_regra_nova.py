"""Testes de que um país novo entra só com um arquivo de regra (RF15), sem banco.

O teste cria uma pasta de regras temporária com um país inventado e chama o
mesmo motor, sem nenhuma linha de código para esse país.

Tests that a new country comes in with a rule file alone (RF15), with no database.

The test builds a temporary rules folder with a made-up country and calls the
same engine, with not a single line of code for that country.
"""
import json
import shutil
from pathlib import Path

import pytest
import yaml

from motor import avaliar, carregar_regras
from motor.regras import ITENS

RAIZ = Path(__file__).resolve().parent.parent
REGRAS = RAIZ / "regras"

# País inventado só para este teste. Não existe arquivo dele em regras/.
# Country made up for this test only. There is no file for it in regras/.
PAIS_DE_TESTE = {
    "pais": "TST",
    "nome": "País de Teste",
    "versao": "0.1",
    "vigencia_inicio": "2026-01-01",
    "ficticio": True,
    "documentos_exigidos": ["atestado_obito", "documento_identidade", "prova_facial", "comprovante_vinculo"],
    "confirmacoes_minimas": 3,
    "exige_revisao_analista": False,
    "prazo_contestacao_dias": 90,
    "recebimento": "direto",
    "maioridade": 18,
    "menor": {"exige_representante": True, "saidas_permitidas": ["portabilidade"]},
    "saidas_adulto": ["portabilidade"],
    "penalidade_resgate": [{"ate_meses": None, "taxa": 0.0}],
}


@pytest.fixture
def pasta(tmp_path):
    """Pasta de regras temporária: a regra de Alvor de verdade e o arquivo do país de teste.

    Temporary rules folder: the real Alvor rule and the test country's file.
    """
    shutil.copy(REGRAS / "ALV.yaml", tmp_path / "ALV.yaml")
    (tmp_path / "TST.yaml").write_text(yaml.safe_dump(PAIS_DE_TESTE, allow_unicode=True), encoding="utf-8")
    return tmp_path


def _caso_do_tiago(pais, documentos, confirmacoes):
    caso = json.loads((RAIZ / "casos" / "08-tiago-completo.json").read_text(encoding="utf-8"))["caso"]
    caso["beneficiario"]["pais"] = pais
    caso["documentos"] = documentos
    caso["confirmacoes"] = confirmacoes
    return caso


def test_sem_o_arquivo_o_pais_e_negado(tmp_path):
    shutil.copy(REGRAS / "ALV.yaml", tmp_path / "ALV.yaml")
    caso = _caso_do_tiago("TST", PAIS_DE_TESTE["documentos_exigidos"], ["A", "B", "C"])
    parecer = avaliar(caso, carregar_regras(tmp_path))
    assert parecer["decisao"] == "nega"
    assert parecer["justificativa"][0]["regra"] is None


def test_com_o_arquivo_o_mesmo_caso_e_avaliado_pela_regra_nova(pasta):
    caso = _caso_do_tiago("TST", PAIS_DE_TESTE["documentos_exigidos"], ["A", "B", "C"])
    parecer = avaliar(caso, carregar_regras(pasta))

    assert parecer["decisao"] == "aprova"
    assert parecer["regras_aplicadas"] == [{"pais": "ALV", "versao": "1.0"}, {"pais": "TST", "versao": "0.1"}]
    # Vale o mais restritivo dos dois países: o prazo e as saídas vêm do arquivo novo.
    # The stricter of the two countries applies: the deadline and the exits come from the new file.
    assert parecer["exigencias"] == {
        "prazo_contestacao_dias": 90, "recebimento": "direto", "saidas_permitidas": ["portabilidade"]}


def test_a_regra_nova_e_citada_no_que_falta(pasta):
    caso = _caso_do_tiago("TST", ["atestado_obito", "documento_identidade", "prova_facial"], ["A", "B"])
    parecer = avaliar(caso, carregar_regras(pasta))

    assert parecer["decisao"] == "pede_documentos"
    assert parecer["pendencias"] == [
        {"tipo": "documento", "item": "comprovante_vinculo", "regra": "TST v0.1 item 1"},
        {"tipo": "confirmacoes", "regra": "TST v0.1 item 2"},
    ]


def test_arquivo_sem_um_dos_nove_itens_e_recusado(tmp_path):
    incompleto = {campo: valor for campo, valor in PAIS_DE_TESTE.items() if campo != "prazo_contestacao_dias"}
    (tmp_path / "TST.yaml").write_text(yaml.safe_dump(incompleto, allow_unicode=True), encoding="utf-8")
    with pytest.raises(ValueError, match="prazo_contestacao_dias"):
        carregar_regras(tmp_path)


@pytest.mark.parametrize("arquivo", sorted(REGRAS.glob("*.yaml")), ids=lambda arquivo: arquivo.name)
def test_todo_arquivo_de_regra_tem_os_nove_itens_e_e_ficticio(arquivo):
    regra = yaml.safe_load(arquivo.read_text(encoding="utf-8"))
    assert set(ITENS) <= set(regra)
    assert regra["pais"] == arquivo.stem
    assert regra["ficticio"] is True
    assert regra["nome"] and regra["versao"]
    # O arquivo avisa, logo no começo, que a regra é inventada.
    # The file states, right at the top, that the rule is made up.
    assert arquivo.read_text(encoding="utf-8").startswith("# FICTÍCIO")

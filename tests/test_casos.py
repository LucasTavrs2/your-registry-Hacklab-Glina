"""Testes do motor com os casos de casos/*.json.

Cada arquivo traz o caso (o que o núcleo envia) e o parecer esperado.
O teste compara só as chaves presentes em parecer_esperado.

Engine tests using the cases in casos/*.json.

Each file holds the case (what the core sends) and the expected opinion.
The test compares only the keys present in parecer_esperado.
"""
import copy
import json
from pathlib import Path

import pytest

from motor import avaliar, carregar_regras

RAIZ = Path(__file__).resolve().parent.parent
ARQUIVOS = sorted((RAIZ / "casos").glob("*.json"))


def _diferencas(esperado, obtido, caminho="parecer"):
    """Lista as diferenças entre o esperado e o obtido.

    Em dicionários, confere só as chaves do esperado.
    Em listas, confere tamanho e ordem.

    Lists the differences between expected and actual.

    For dicts, only the expected keys are checked.
    For lists, length and order are checked.
    """
    if isinstance(esperado, dict):
        if not isinstance(obtido, dict):
            return [f"{caminho}: esperado um objeto, veio {obtido!r}"]
        problemas = []
        for chave, valor in esperado.items():
            if chave not in obtido:
                problemas.append(f"{caminho}.{chave}: ausente")
            else:
                problemas += _diferencas(valor, obtido[chave], f"{caminho}.{chave}")
        return problemas
    if isinstance(esperado, list):
        if not isinstance(obtido, list) or len(esperado) != len(obtido):
            return [f"{caminho}: esperado {esperado!r}, veio {obtido!r}"]
        problemas = []
        for i, (e, o) in enumerate(zip(esperado, obtido)):
            problemas += _diferencas(e, o, f"{caminho}[{i}]")
        return problemas
    if esperado != obtido:
        return [f"{caminho}: esperado {esperado!r}, veio {obtido!r}"]
    return []


@pytest.fixture(scope="module")
def regras():
    return carregar_regras()


def test_existem_casos():
    assert ARQUIVOS, "nenhum arquivo encontrado em casos/"


def test_regras_carregadas(regras):
    assert {"ALV", "BRI"} <= set(regras)


@pytest.mark.parametrize("arquivo", ARQUIVOS, ids=lambda a: a.stem)
def test_parecer_esperado(arquivo, regras):
    dados = json.loads(arquivo.read_text(encoding="utf-8"))
    parecer = avaliar(dados["caso"], regras)
    assert _diferencas(dados["parecer_esperado"], parecer) == []
    assert parecer["decisao"] in {"aprova", "nega", "pede_documentos"}
    assert parecer["justificativa"], "todo parecer precisa de justificativa"


@pytest.mark.parametrize("arquivo", ARQUIVOS, ids=lambda a: a.stem)
def test_motor_nao_altera_o_caso(arquivo, regras):
    # O motor é uma função pura: o caso sai igual ao que entrou.
    # The engine is a pure function: the case leaves exactly as it came in.
    caso = json.loads(arquivo.read_text(encoding="utf-8"))["caso"]
    original = copy.deepcopy(caso)
    avaliar(caso, regras)
    assert caso == original

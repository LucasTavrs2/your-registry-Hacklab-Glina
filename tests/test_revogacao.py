"""Testes da comparação que diz quem teve a indicação revogada (RF12), sem banco.

Tests of the comparison that tells whose nomination was revoked (RF12), with no database.
"""
from datetime import date

import pytest

from cartorio.revogacao import chave, em_texto, revogados

MARINA = ("Marina Duarte", date(1992, 5, 10))
CAIO = ("Caio Duarte", date(2011, 8, 20))
PAULO = ("Paulo Antunes", date(1976, 1, 12))


def test_quem_saiu_da_lista_foi_revogado():
    assert revogados([MARINA, CAIO], [MARINA]) == ["Caio Duarte"]


def test_trocar_todos_revoga_todos_na_ordem_da_versao_anterior():
    assert revogados([MARINA, CAIO], [PAULO]) == ["Marina Duarte", "Caio Duarte"]


def test_manter_as_mesmas_pessoas_nao_revoga_ninguem():
    # Só a ordem mudou. Percentual, país e representante nem entram na comparação.
    # Only the order changed. Percentage, country and representative are not even compared.
    assert revogados([MARINA, CAIO], [CAIO, MARINA]) == []


def test_incluir_uma_pessoa_nao_revoga_ninguem():
    assert revogados([MARINA], [MARINA, CAIO]) == []


def test_primeira_versao_nao_tem_o_que_revogar():
    assert revogados([], [MARINA, CAIO]) == []


def test_maiusculas_e_espacos_nas_pontas_nao_contam():
    assert revogados([MARINA], [("  marina DUARTE ", date(1992, 5, 10))]) == []
    assert chave("  marina DUARTE ", date(1992, 5, 10)) == chave(*MARINA)


def test_mesmo_nome_com_outra_data_de_nascimento_e_outra_pessoa():
    assert revogados([MARINA], [("Marina Duarte", date(1993, 5, 10))]) == ["Marina Duarte"]


def test_mudar_o_nome_conta_como_revogar_e_indicar_outra_pessoa():
    assert revogados([MARINA], [("Marina D. Antunes", date(1992, 5, 10))]) == ["Marina Duarte"]


@pytest.mark.parametrize("nomes, esperado", [
    ([], ""),
    (["Ana"], "Ana"),
    (["Ana", "Rui"], "Ana e Rui"),
    (["Ana", "Rui", "Leo"], "Ana, Rui e Leo"),
])
def test_nomes_em_uma_frase(nomes, esperado):
    assert em_texto(nomes) == esperado

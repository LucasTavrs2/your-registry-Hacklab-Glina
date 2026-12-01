"""Testes das contas das pessoas de confiança (RF13), sem banco.

Tests of the trusted people calculations (RF13), with no database.
"""
import pytest

from cartorio.confianca import confirmacao_ainda_possivel, houve_troca, trocas

OTAVIO, LIVIA, SERGIO, IVO, NADIA = (1, "Otávio Reis"), (2, "Lívia Duarte"), (3, "Sérgio Pires"), (4, "Ivo Sá"), (5, "Nádia Luz")


def test_trocar_uma_pessoa_diz_quem_entrou_e_quem_saiu():
    mudanca = trocas([OTAVIO, LIVIA, SERGIO], [OTAVIO, LIVIA, IVO])
    assert mudanca == {"entraram": ["Ivo Sá"], "sairam": ["Sérgio Pires"]}
    assert houve_troca(mudanca)


def test_trocar_duas_pessoas_mantem_a_ordem_de_cada_lista():
    mudanca = trocas([OTAVIO, LIVIA, SERGIO], [NADIA, LIVIA, IVO])
    assert mudanca == {"entraram": ["Nádia Luz", "Ivo Sá"], "sairam": ["Otávio Reis", "Sérgio Pires"]}


def test_mudar_so_a_ordem_nao_e_troca():
    mudanca = trocas([OTAVIO, LIVIA, SERGIO], [SERGIO, OTAVIO, LIVIA])
    assert mudanca == {"entraram": [], "sairam": []}
    assert not houve_troca(mudanca)


def test_primeira_versao_so_tem_entradas():
    assert trocas([], [OTAVIO, LIVIA, SERGIO]) == {
        "entraram": ["Otávio Reis", "Lívia Duarte", "Sérgio Pires"], "sairam": []}


def test_a_pessoa_e_reconhecida_pelo_identificador_e_nao_pelo_nome():
    homonimo = (9, "Otávio Reis")
    assert trocas([OTAVIO, LIVIA, SERGIO], [homonimo, LIVIA, SERGIO]) == {
        "entraram": ["Otávio Reis"], "sairam": ["Otávio Reis"]}


@pytest.mark.parametrize("indicadas, negativas, exigidas, esperado", [
    (3, 0, 2, True),    # ninguém negou / nobody denied
    (3, 1, 2, True),    # sobram duas, que é o exigido / two remain, which is the requirement
    (3, 2, 2, False),   # sobra uma só / only one remains
    (3, 3, 2, False),   # todas negaram / all denied
    (3, 1, 3, False),   # a regra pede as três / the rule asks for all three
    (3, 0, 3, True),
    (0, 0, 2, False),   # cadastro sem pessoas indicadas / registration with nobody named
    (3, 3, 0, True),    # sem exigência / no requirement
])
def test_confirmacao_ainda_possivel(indicadas, negativas, exigidas, esperado):
    assert confirmacao_ainda_possivel(indicadas, negativas, exigidas) is esperado

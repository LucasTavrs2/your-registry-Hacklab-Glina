"""Testes das contas do prazo de contestação (RF10), sem banco.

Tests of the contestation deadline calculations (RF10), with no database.
"""
from datetime import date

import pytest

from cartorio import estados, papeis, prazos, trilha

APROVADO_EM = date(2026, 11, 30)


# --- Data-limite / Deadline ---------------------------------------------------

@pytest.mark.parametrize("dias, esperado", [
    (30, date(2026, 12, 30)),   # Alvor
    (45, date(2027, 1, 14)),    # Brisa
    (0, date(2026, 11, 30)),
])
def test_data_limite_soma_os_dias_da_regra(dias, esperado):
    assert prazos.data_limite(APROVADO_EM, dias) == esperado


def test_data_limite_atravessa_o_fim_de_fevereiro_em_ano_bissexto():
    assert prazos.data_limite(date(2028, 2, 1), 30) == date(2028, 3, 2)


def test_prazo_negativo_e_recusado():
    with pytest.raises(ValueError):
        prazos.data_limite(APROVADO_EM, -1)


# --- Vencimento / Expiry ------------------------------------------------------

def test_no_ultimo_dia_o_prazo_ainda_esta_aberto():
    limite = prazos.data_limite(APROVADO_EM, 30)
    assert not prazos.vencido(limite, limite)
    assert prazos.dias_restantes(limite, limite) == 0


def test_no_dia_seguinte_ao_ultimo_o_prazo_venceu():
    limite = prazos.data_limite(APROVADO_EM, 30)
    assert prazos.vencido(date(2026, 12, 31), limite)
    assert prazos.dias_restantes(date(2026, 12, 31), limite) == -1


def test_no_dia_da_aprovacao_faltam_todos_os_dias():
    limite = prazos.data_limite(APROVADO_EM, 30)
    assert prazos.dias_restantes(APROVADO_EM, limite) == 30
    assert not prazos.vencido(APROVADO_EM, limite)


@pytest.mark.parametrize("hoje, esperado", [
    (date(2026, 11, 30), 31),   # do dia da aprovação até o dia seguinte ao último
    (date(2026, 12, 29), 2),
    (date(2026, 12, 30), 1),    # no último dia, falta um dia para vencer
    (date(2026, 12, 31), 1),    # já vencido: o relógio de teste adianta no mínimo um dia
    (date(2027, 3, 1), 1),
])
def test_dias_para_vencer(hoje, esperado):
    limite = date(2026, 12, 30)
    assert prazos.dias_para_vencer(hoje, limite) == esperado
    # Adiantar esse número de dias sempre deixa o prazo vencido.
    # Moving forward by that number of days always leaves the deadline expired.
    assert prazos.vencido(prazos.data_limite(hoje, esperado), limite)


# --- Texto da tela / On-screen text -------------------------------------------

@pytest.mark.parametrize("hoje, esperado", [
    (date(2026, 11, 30), "Faltam 30 dias"),
    (date(2026, 12, 28), "Faltam 2 dias"),
    (date(2026, 12, 29), "Falta 1 dia"),
    (date(2026, 12, 30), "Hoje é o último dia"),
    (date(2026, 12, 31), "O prazo terminou"),
])
def test_texto_do_prazo(hoje, esperado):
    assert prazos.texto_do_prazo(hoje, date(2026, 12, 30)) == esperado


# --- Trilha e matriz / Trail and matrix ---------------------------------------

def test_trilha_aceita_os_dias_do_relogio_de_teste_e_nada_alem_disso():
    assert trilha.conferir_dados({"dias": 31}) == {"dias": 31}
    with pytest.raises(ValueError):
        trilha.conferir_dados({"motivo": "texto livre não entra na trilha"})


def test_eventos_de_demonstracao_tem_nome_e_nao_repetem_transicao():
    nomes = dict(trilha.EVENTOS)
    assert "simulado" in nomes[trilha.ADIANTAR_RELOGIO].lower()
    assert trilha.REINICIAR_DEMONSTRACAO in nomes
    transicoes = {codigo for codigo, _ in estados.ACOES}
    assert not {trilha.ADIANTAR_RELOGIO, trilha.REINICIAR_DEMONSTRACAO} & transicoes


def test_so_assessor_e_analista_adiantam_o_relogio_de_teste():
    assert papeis.papeis_da_acao(trilha.ADIANTAR_RELOGIO) == [papeis.ASSESSOR, papeis.ANALISTA]
    # O reinício da demonstração não é ação de nenhum papel: fica fora da matriz.
    # The demo reset is no role's action: it stays outside the matrix.
    assert trilha.REINICIAR_DEMONSTRACAO not in papeis.MATRIZ

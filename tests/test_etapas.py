"""Testes das etapas mostradas na tela (trilho de progresso e tom do selo).

Não usam banco de dados: as etapas são Python puro.

Tests of the steps shown on screen (progress track and badge tone).

They use no database: the steps are plain Python.
"""
import pytest

from cartorio import estados as e
from cartorio import etapas


def test_todo_estado_em_andamento_pertence_a_uma_etapa():
    # Se alguém criar um estado novo e esquecer o trilho, este teste avisa.
    # If someone adds a new state and forgets the track, this test tells them.
    for estado in e.ESTADOS_EM_ANDAMENTO:
        assert etapas.etapas_do_pedido(estado), estado


def test_nenhum_estado_aparece_em_duas_etapas():
    codigos = [codigo for _, grupo in etapas.ETAPAS for codigo in grupo]
    assert len(codigos) == len(set(codigos))


@pytest.mark.parametrize(
    "estado, feitas, atual",
    [
        (e.EVENTO_COMUNICADO, 0, "Aviso"),
        (e.EM_VERIFICACAO, 1, "Verificação"),
        (e.AGUARDANDO_CONFIRMACOES, 2, "Confirmações"),
        (e.EM_PARECER, 3, "Parecer"),
        (e.PRAZO_CONTESTACAO, 4, "Contestação"),
        (e.REVISAO_HUMANA, 4, "Contestação"),
        (e.AGUARDANDO_ESCOLHA, 5, "Escolha"),
    ],
)
def test_trilho_marca_as_feitas_a_atual_e_as_seguintes(estado, feitas, atual):
    trilho = etapas.etapas_do_pedido(estado)
    assert [item["numero"] for item in trilho] == [1, 2, 3, 4, 5, 6]
    assert [item["situacao"] for item in trilho].count(etapas.FEITA) == feitas
    atuais = [item["nome"] for item in trilho if item["situacao"] == etapas.ATUAL]
    assert atuais == [atual]
    # Depois da etapa atual, todas ainda estão por vir.
    # After the current step, every step is still to come.
    assert all(item["situacao"] == etapas.DEPOIS for item in trilho[feitas + 1:])


def test_pedido_executado_tem_todas_as_etapas_feitas():
    trilho = etapas.etapas_do_pedido(e.EXECUTADO)
    assert {item["situacao"] for item in trilho} == {etapas.FEITA}
    assert etapas.resumo_das_etapas(e.EXECUTADO) == "As 6 etapas foram concluídas"


def test_pedido_encerrado_nao_tem_trilho():
    assert etapas.etapas_do_pedido(e.ENCERRADO) == []
    assert etapas.resumo_das_etapas(e.ENCERRADO) == ""


def test_resumo_diz_a_posicao_e_o_nome_da_etapa():
    assert etapas.resumo_das_etapas(e.EM_VERIFICACAO) == "Etapa 2 de 6: Verificação"
    assert etapas.resumo_das_etapas(e.REVISAO_HUMANA) == "Etapa 5 de 6: Contestação"


def test_tom_do_selo_por_estado():
    for estado in e.ESTADOS_EM_ANDAMENTO:
        assert etapas.tom_do_estado(estado) == etapas.TOM_ANDAMENTO
    assert etapas.tom_do_estado(e.EXECUTADO) == etapas.TOM_OK
    assert etapas.tom_do_estado(e.ENCERRADO) == etapas.TOM_NEUTRO

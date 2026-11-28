"""Testes da tabela de transições do pedido (RF7): um teste por linha.

Não usam banco de dados: a tabela é Python puro.

Tests of the request transition table (RF7): one test per row.

They use no database: the table is plain Python.
"""
import pytest

from cartorio import estados as e

# As 14 linhas, escritas aqui de novo de propósito: se alguém mudar a tabela
# sem querer, o teste da linha quebra.
# The 14 rows, written here again on purpose: if someone changes the table by
# accident, that row's test breaks.
LINHAS_ESPERADAS = [
    (1, e.NADA, e.COMUNICAR_EVENTO, e.EVENTO_COMUNICADO, {e.ASSESSOR, e.BENEFICIARIO}),
    (2, e.EVENTO_COMUNICADO, e.INICIAR_VERIFICACAO, e.EM_VERIFICACAO, {e.RESPONSAVEL}),
    (3, e.EM_VERIFICACAO, e.CONCLUIR_DOCUMENTOS, e.AGUARDANDO_CONFIRMACOES, {e.RESPONSAVEL}),
    (4, e.AGUARDANDO_CONFIRMACOES, e.CONFIRMAR_EVENTO, e.EM_PARECER, {e.PESSOA_CONFIANCA}),
    (5, e.EM_PARECER, e.PARECER_PEDE_DOCUMENTOS, e.EM_VERIFICACAO, {e.SISTEMA}),
    (6, e.EM_PARECER, e.REGISTRAR_REVISAO, e.EM_PARECER, {e.ANALISTA}),
    (7, e.EM_PARECER, e.PARECER_APROVA, e.PRAZO_CONTESTACAO, {e.SISTEMA}),
    (8, e.EM_PARECER, e.PARECER_NEGA, e.ENCERRADO, {e.SISTEMA}),
    (9, e.PRAZO_CONTESTACAO, e.CONTESTAR, e.REVISAO_HUMANA, {e.OUTRO_BENEFICIARIO, e.ASSESSOR}),
    (10, e.PRAZO_CONTESTACAO, e.PRAZO_VENCE, e.AGUARDANDO_ESCOLHA, {e.SISTEMA}),
    (11, e.REVISAO_HUMANA, e.REJEITAR_CONTESTACAO, e.AGUARDANDO_ESCOLHA, {e.ANALISTA}),
    (12, e.REVISAO_HUMANA, e.ACEITAR_CONTESTACAO, e.ENCERRADO, {e.ANALISTA}),
    (13, e.AGUARDANDO_ESCOLHA, e.ESCOLHER_SAIDA, e.EXECUTADO, {e.RESPONSAVEL}),
]


@pytest.mark.parametrize(
    "numero, de, acao, para, quem",
    LINHAS_ESPERADAS,
    ids=[f"linha-{linha[0]:02d}" for linha in LINHAS_ESPERADAS],
)
def test_linha_da_tabela(numero, de, acao, para, quem):
    linha = e.transicao(de, acao)
    assert linha.numero == numero
    assert linha.de == de
    assert linha.para == para
    assert set(linha.quem) == quem


def test_linha_14_cancela_a_partir_de_qualquer_estado_em_andamento():
    assert len(e.ESTADOS_EM_ANDAMENTO) == 7
    for estado in e.ESTADOS_EM_ANDAMENTO:
        linha = e.transicao(estado, e.CANCELAR_CASO)
        assert linha.numero == 14
        assert linha.de == estado
        assert linha.para == e.ENCERRADO
        assert set(linha.quem) == {e.TITULAR, e.ANALISTA}


def test_toda_combinacao_fora_da_tabela_e_rejeitada():
    # 10 pontos de partida (os 9 estados e o "nada") vezes 14 ações.
    # 10 starting points (the 9 states plus "nothing") times 14 actions.
    permitidas = {(de, acao) for _, de, acao, _, _ in LINHAS_ESPERADAS}
    permitidas |= {(estado, e.CANCELAR_CASO) for estado in e.ESTADOS_EM_ANDAMENTO}

    origens = [e.NADA] + [codigo for codigo, _ in e.ESTADOS]
    rejeitadas = 0
    for origem in origens:
        for acao, _ in e.ACOES:
            if (origem, acao) in permitidas:
                continue
            with pytest.raises(e.TransicaoInvalida):
                e.transicao(origem, acao)
            rejeitadas += 1

    assert len(permitidas) == 20
    assert rejeitadas == 10 * 14 - 20


def test_estados_finais_nao_tem_saida():
    for estado in e.ESTADOS_FINAIS:
        assert e.acoes_possiveis(estado) == []


def test_todo_estado_em_andamento_tem_saida_e_pode_ser_alcancado():
    destinos = {linha.para for linha in e.TRANSICOES}
    for estado, _ in e.ESTADOS:
        assert estado in destinos
    for estado in e.ESTADOS_EM_ANDAMENTO:
        assert e.acoes_possiveis(estado)


def test_acao_desconhecida_e_rejeitada():
    with pytest.raises(e.TransicaoInvalida) as erro:
        e.transicao(e.EM_PARECER, "aprovar_na_mao")
    assert "não é permitida" in str(erro.value)


def test_numeros_das_linhas_vao_de_1_a_14_sem_repetir():
    assert [linha.numero for linha in e.TRANSICOES] == list(range(1, 15))

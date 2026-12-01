"""Testes da matriz de papel e ação (RF8), sem banco.

Tests of the role and action matrix (RF8), with no database.
"""
import pytest

from cartorio import estados as e
from cartorio import papeis, trilha

BENEFICIARIO_OU_REPRESENTANTE = {papeis.BENEFICIARIO, papeis.REPRESENTANTE}

# A matriz inteira, escrita à mão. Se a tabela de estados mudar, este teste obriga a rever a lista.
# The whole matrix, written by hand. If the state table changes, this test forces a review of the list.
ESPERADO = {
    e.COMUNICAR_EVENTO: BENEFICIARIO_OU_REPRESENTANTE | {papeis.ASSESSOR},
    e.INICIAR_VERIFICACAO: BENEFICIARIO_OU_REPRESENTANTE,
    e.CONCLUIR_DOCUMENTOS: BENEFICIARIO_OU_REPRESENTANTE,
    e.CONFIRMAR_EVENTO: {papeis.PESSOA_CONFIANCA},
    e.PARECER_PEDE_DOCUMENTOS: {papeis.SISTEMA},
    e.REGISTRAR_REVISAO: {papeis.ANALISTA},
    e.PARECER_APROVA: {papeis.SISTEMA},
    e.PARECER_NEGA: {papeis.SISTEMA},
    e.CONTESTAR: BENEFICIARIO_OU_REPRESENTANTE | {papeis.ASSESSOR},
    e.PRAZO_VENCE: {papeis.SISTEMA},
    e.REJEITAR_CONTESTACAO: {papeis.ANALISTA},
    e.ACEITAR_CONTESTACAO: {papeis.ANALISTA},
    e.ESCOLHER_SAIDA: BENEFICIARIO_OU_REPRESENTANTE,
    e.CANCELAR_CASO: {papeis.TITULAR, papeis.ANALISTA},
    trilha.ALTERAR_CADASTRO: {papeis.TITULAR},
    trilha.ENVIAR_DOCUMENTO: BENEFICIARIO_OU_REPRESENTANTE,
    trilha.RESPONDER_CONFIRMACAO: {papeis.PESSOA_CONFIANCA},
    trilha.EMITIR_PARECER: {papeis.SISTEMA},
    trilha.LIQUIDAR_SAIDA: {papeis.SISTEMA},
    trilha.PROVA_DE_VIDA: {papeis.TITULAR},
    trilha.CADASTRAR_REPRESENTANTE: {papeis.ASSESSOR},
    trilha.ADIANTAR_RELOGIO: {papeis.ASSESSOR, papeis.ANALISTA},
    papeis.VER_CASOS: set(papeis.EQUIPE),
    papeis.VER_CAIXA_DE_SAIDA: set(papeis.EQUIPE),
    papeis.VER_TRILHA: {papeis.AUDITOR},
}


def test_a_matriz_e_exatamente_a_esperada():
    assert {acao: set(permitidos) for acao, permitidos in papeis.MATRIZ.items()} == ESPERADO


@pytest.mark.parametrize("linha", e.TRANSICOES, ids=lambda linha: f"linha {linha.numero}")
def test_cada_transicao_segue_a_coluna_quem_dispara(linha):
    esperados = set()
    for vinculo in linha.quem:
        esperados.update(papeis.PAPEIS_DO_VINCULO[vinculo])
    assert set(papeis.MATRIZ[linha.acao]) == esperados


@pytest.mark.parametrize("acao", sorted(ESPERADO))
@pytest.mark.parametrize("papel", papeis.PAPEIS)
def test_pode_responde_pela_matriz(papel, acao):
    assert papeis.pode(papel, acao) is (papel in ESPERADO[acao])


def test_toda_acao_tem_nome_e_pelo_menos_um_papel():
    for acao, permitidos in papeis.MATRIZ.items():
        assert permitidos, acao
        assert acao in papeis.NOMES_DAS_ACOES, acao


def test_todo_papel_tem_pelo_menos_uma_acao():
    for papel in papeis.PAPEIS:
        assert papeis.acoes_do_papel(papel), papel


@pytest.mark.parametrize("papel", ["", "sem_papel", "administrador", None])
def test_papel_desconhecido_nao_pode_nada(papel):
    assert not any(papeis.pode(papel, acao) for acao in papeis.MATRIZ)


def test_acao_desconhecida_ninguem_faz():
    assert not any(papeis.pode(papel, "apagar_tudo") for papel in (*papeis.PAPEIS, papeis.SISTEMA))


def test_o_que_e_do_sistema_nenhuma_pessoa_faz():
    do_sistema = [acao for acao, permitidos in papeis.MATRIZ.items() if papeis.SISTEMA in permitidos]
    assert set(do_sistema) == {e.PARECER_PEDE_DOCUMENTOS, e.PARECER_APROVA, e.PARECER_NEGA, e.PRAZO_VENCE,
                               trilha.EMITIR_PARECER, trilha.LIQUIDAR_SAIDA}
    for acao in do_sistema:
        assert set(papeis.MATRIZ[acao]) == {papeis.SISTEMA}


def test_auditor_so_le():
    assert set(papeis.acoes_do_papel(papeis.AUDITOR)) <= papeis.SO_LEITURA
    assert papeis.pode(papeis.AUDITOR, papeis.VER_TRILHA)


# --- Separação de funções / Separation of duties -----------------------------

def test_quem_pode_comunicar_nao_pode_confirmar():
    for papel in papeis.PAPEIS:
        comunica = papeis.pode(papel, e.COMUNICAR_EVENTO)
        confirma = papeis.pode(papel, e.CONFIRMAR_EVENTO) or papeis.pode(papel, trilha.RESPONDER_CONFIRMACAO)
        assert not (comunica and confirma), papel


def test_quem_pode_confirmar_nao_pode_executar():
    for papel in papeis.PAPEIS:
        confirma = papeis.pode(papel, e.CONFIRMAR_EVENTO) or papeis.pode(papel, trilha.RESPONDER_CONFIRMACAO)
        executa = papeis.pode(papel, e.ESCOLHER_SAIDA)
        assert not (confirma and executa), papel


def test_quem_revisa_ou_decide_contestacao_nao_recebe():
    # O analista decide, mas não é parte: não comunica, não confirma e não escolhe a saída.
    # The analyst decides, but is not a party: no reporting, no confirming and no choosing the exit.
    for acao in (e.COMUNICAR_EVENTO, e.CONFIRMAR_EVENTO, e.ESCOLHER_SAIDA, trilha.ENVIAR_DOCUMENTO):
        assert not papeis.pode(papeis.ANALISTA, acao)


# --- Documentação / Documentation --------------------------------------------

def test_a_tabela_de_docs_permissoes_e_a_mesma_matriz():
    from pathlib import Path

    texto = (Path(__file__).resolve().parent.parent / "docs" / "permissoes.md").read_text(encoding="utf-8")
    nomes = {nome: acao for acao, nome in papeis.NOMES_DAS_ACOES.items() if acao in papeis.MATRIZ}
    colunas = (*papeis.PAPEIS, papeis.SISTEMA)
    lidas = {}
    for linha in texto.splitlines():
        celulas = [celula.strip() for celula in linha.strip().strip("|").split("|")]
        if len(celulas) == len(colunas) + 1 and celulas[0] in nomes:
            lidas[nomes[celulas[0]]] = {papel for papel, marca in zip(colunas, celulas[1:]) if marca == "sim"}
    assert lidas == ESPERADO

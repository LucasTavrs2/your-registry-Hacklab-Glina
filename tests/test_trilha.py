"""Testes do hash encadeado da trilha de auditoria (RF6), sem banco.

Tests of the audit trail's chained hash (RF6), with no database.
"""
from datetime import datetime, timedelta, timezone

import pytest

from cartorio import estados, trilha

INSTANTE = datetime(2026, 11, 28, 15, 30, 0, 123456, tzinfo=timezone.utc)


def _conteudo(sequencia, **mudancas):
    campos = dict(
        sequencia=sequencia, instante=INSTANTE, caso=1, pedido=2, ator=3, papel="assessor",
        acao="comunicar_evento", estado_anterior="", estado_novo="evento_comunicado",
        versao_regra="ALV v1.0", dados={"linha": 1},
    )
    campos.update(mudancas)
    return trilha.montar_conteudo(**campos)


def _cadeia(tamanho):
    """Cadeia íntegra com a quantidade pedida de registros.

    Intact chain with the requested number of records.
    """
    registros, anterior = [], trilha.GENESE
    for sequencia in range(1, tamanho + 1):
        conteudo = _conteudo(sequencia)
        atual = trilha.calcular_hash(anterior, conteudo)
        registros.append({"sequencia": sequencia, "hash_anterior": anterior, "hash": atual, "conteudo": conteudo})
        anterior = atual
    return registros


# --- Hash --------------------------------------------------------------------

def test_o_mesmo_conteudo_da_sempre_o_mesmo_hash():
    assert trilha.calcular_hash(trilha.GENESE, _conteudo(1)) == trilha.calcular_hash(trilha.GENESE, _conteudo(1))
    assert len(trilha.calcular_hash(trilha.GENESE, _conteudo(1))) == 64


@pytest.mark.parametrize("mudanca", [
    {"sequencia": 2},
    {"instante": INSTANTE + timedelta(microseconds=1)},
    {"caso": 9},
    {"pedido": 9},
    {"ator": 9},
    {"ator": None},
    {"papel": "analista"},
    {"acao": "cancelar_caso"},
    {"estado_anterior": "em_parecer"},
    {"estado_novo": "executado"},
    {"versao_regra": "ALV v1.1"},
    {"dados": {"linha": 2}},
])
def test_mudar_qualquer_campo_muda_o_hash(mudanca):
    original = trilha.calcular_hash(trilha.GENESE, _conteudo(1))
    campos = {"sequencia": 1, **mudanca}
    assert trilha.calcular_hash(trilha.GENESE, _conteudo(**campos)) != original


def test_o_hash_depende_do_registro_anterior():
    assert trilha.calcular_hash(trilha.GENESE, _conteudo(1)) != trilha.calcular_hash("a" * 64, _conteudo(1))


def test_a_ordem_das_chaves_nao_muda_o_texto():
    assert trilha.serializar({"b": 1, "a": {"d": 2, "c": 3}}) == trilha.serializar({"a": {"c": 3, "d": 2}, "b": 1})


def test_o_instante_sai_igual_em_qualquer_fuso():
    # O mesmo momento, escrito no fuso de Brasília e em UTC.
    # The same moment, written in the Brasília time zone and in UTC.
    brasilia = timezone(timedelta(hours=-3))
    assert trilha.formatar_instante(INSTANTE.astimezone(brasilia)) == "2026-11-28T15:30:00.123456Z"
    assert trilha.formatar_instante(INSTANTE) == "2026-11-28T15:30:00.123456Z"


# --- Verificação da cadeia / Chain verification ------------------------------

def test_cadeia_integra_nao_tem_problema():
    assert trilha.verificar_cadeia(_cadeia(5)) == []


def test_cadeia_vazia_nao_tem_problema():
    assert trilha.verificar_cadeia([]) == []


def test_conteudo_alterado_e_apontado_no_registro_certo():
    registros = _cadeia(5)
    registros[2]["conteudo"] = _conteudo(3, estado_novo="executado")
    problemas = trilha.verificar_cadeia(registros)
    assert [problema.sequencia for problema in problemas] == [3]
    assert "alterado" in problemas[0].texto


def test_refazer_o_hash_do_registro_alterado_quebra_o_elo_seguinte():
    # Quem altera um registro e recalcula o hash dele ainda é pego no registro seguinte.
    # Whoever changes a record and recomputes its hash is still caught at the next record.
    registros = _cadeia(5)
    registros[2]["conteudo"] = _conteudo(3, estado_novo="executado")
    registros[2]["hash"] = trilha.calcular_hash(registros[2]["hash_anterior"], registros[2]["conteudo"])
    problemas = trilha.verificar_cadeia(registros)
    assert [problema.sequencia for problema in problemas] == [4]
    assert "elo" in problemas[0].texto


def test_registro_apagado_do_meio_e_apontado():
    registros = _cadeia(5)
    del registros[2]
    problemas = trilha.verificar_cadeia(registros)
    assert [problema.sequencia for problema in problemas] == [4]
    assert "Faltam registros" in problemas[0].texto


def test_registro_apagado_do_comeco_e_apontado():
    problemas = trilha.verificar_cadeia(_cadeia(5)[1:])
    assert [problema.sequencia for problema in problemas] == [2]


def test_primeiro_registro_precisa_partir_da_genese():
    registros = _cadeia(2)
    registros[0]["hash_anterior"] = "f" * 64
    registros[0]["hash"] = trilha.calcular_hash("f" * 64, registros[0]["conteudo"])
    registros[1]["hash_anterior"] = registros[0]["hash"]
    registros[1]["hash"] = trilha.calcular_hash(registros[1]["hash_anterior"], registros[1]["conteudo"])
    assert [problema.sequencia for problema in trilha.verificar_cadeia(registros)] == [1]


# --- Dados que não entram / Data that stays out ------------------------------

@pytest.mark.parametrize("chave", ["senha", "password", "token", "sessao", "sessionid", "cpf", "numero_documento", "nome"])
def test_dado_fora_da_lista_e_recusado(chave):
    with pytest.raises(ValueError):
        trilha.conferir_dados({chave: "qualquer valor"})


def test_texto_longo_e_recusado():
    with pytest.raises(ValueError):
        trilha.conferir_dados({"documento": "x" * (trilha.TAMANHO_MAXIMO_DO_TEXTO + 1)})


def test_lista_e_dicionario_sao_recusados():
    with pytest.raises(ValueError):
        trilha.conferir_dados({"documento": ["atestado_obito"]})
    with pytest.raises(ValueError):
        trilha.conferir_dados({"documento": {"tipo": "atestado_obito"}})


def test_dados_permitidos_passam():
    dados = {"linha": 7, "documento": "atestado_obito", "confirma": False, "parecer": 2,
             "decisao": "aprova", "versao_cadastro": 3}
    assert trilha.conferir_dados(dados) == dados


def test_eventos_da_trilha_nao_repetem_codigo_de_transicao():
    transicoes = {codigo for codigo, _ in estados.ACOES}
    eventos = {codigo for codigo, _ in trilha.EVENTOS}
    assert not transicoes & eventos

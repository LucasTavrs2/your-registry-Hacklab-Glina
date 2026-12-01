"""Testes da trilha de auditoria (RF6), com banco.

Usam a família Duarte (tudo em Alvor) e a família Mendes (três países) da
carga de demonstração. As adulterações são feitas com SQL direto, por fora
do sistema, que é exatamente o que a verificação precisa acusar.

Tests of the audit trail (RF6), with database.

They use the Duarte family (all in Alvor) and the Mendes family (three
countries) from the demo data. Tampering is done with raw SQL, outside the
system, which is exactly what the verification must report.
"""
from io import StringIO
from types import SimpleNamespace

import pytest
from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.urls import reverse

from cartorio import estados as e
from cartorio import trilha
from cartorio.auditoria import importar_historico, registrar, verificar
from cartorio.cancelamento import cancelar_com_prova_de_vida
from cartorio.confirmacoes import responder
from cartorio.models import Beneficiario, Pedido, RegistroAuditoria, RegistroTransicao, Usuario
from cartorio.pedidos import abrir_caso, executar
from cartorio.verificacao import concluir_envio, enviar_documento

DOCUMENTOS_DE_ALVOR = ["atestado_obito", "documento_identidade", "prova_facial"]
ACOES_DE_TRANSICAO = [codigo for codigo, _ in e.ACOES]


@pytest.fixture
def perfis(db):
    call_command("criar_demo")
    return {usuario.username: usuario for usuario in Usuario.objects.filter(demo=True)}


@pytest.fixture
def duarte(perfis):
    """Caso da Helena aberto pelo assessor, com os pedidos da Marina e do Caio.

    Helena's case opened by the advisor, with Marina's and Caio's requests.
    """
    caso = abrir_caso(perfis["helena"], comunicado_por=perfis["renato"])
    pedidos = {pedido.beneficiario.nome: pedido for pedido in caso.pedidos.all()}
    return SimpleNamespace(p=perfis, caso=caso, marina=pedidos["Marina Duarte"], caio=pedidos["Caio Duarte"])


@pytest.fixture
def aprovado(duarte):
    """Pedido da Marina levado até o prazo de contestação, com Sérgio respondendo "não confirmo".

    Marina's request taken up to the contestation period, with Sérgio answering "não confirmo".
    """
    marina = duarte.p["marina"]
    executar(duarte.marina, e.INICIAR_VERIFICACAO, marina)
    for tipo in DOCUMENTOS_DE_ALVOR:
        enviar_documento(duarte.marina, tipo, marina)
    concluir_envio(duarte.marina, marina)
    responder(duarte.caso, duarte.p["sergio"], confirma=False, observacao="Falei com a Helena ontem.")
    responder(duarte.caso, duarte.p["otavio"], confirma=True)
    responder(duarte.caso, duarte.p["livia"], confirma=True)
    duarte.marina = Pedido.objects.get(pk=duarte.marina.pk)
    assert duarte.marina.estado == e.PRAZO_CONTESTACAO
    return duarte


def _sql(comando, parametros=()):
    """Roda um comando direto no banco, sem passar pelo sistema.

    Runs a command straight on the database, bypassing the system.
    """
    with connection.cursor() as cursor:
        cursor.execute(comando, parametros)


def _tabela(modelo):
    return connection.ops.quote_name(modelo._meta.db_table)


def _do_pedido(pedido, acao=None):
    registros = RegistroAuditoria.objects.filter(pedido=pedido)
    return registros.filter(acao=acao) if acao else registros


def _textos(resultado):
    return " | ".join(problema.texto for problema in resultado.problemas)


# --- Toda transição gera um registro / Every transition writes a record ------

def test_comunicar_o_evento_grava_um_registro_por_pedido_com_todos_os_campos(duarte):
    registro = _do_pedido(duarte.marina).get()
    transicao = RegistroTransicao.objects.get(pedido=duarte.marina)

    assert registro.caso_id == duarte.caso.pk
    assert registro.pedido_id == duarte.marina.pk
    assert registro.ator == duarte.p["renato"]
    assert registro.papel == "assessor"
    assert registro.acao == e.COMUNICAR_EVENTO
    assert registro.ocorrido_em == transicao.ocorrida_em
    assert registro.estado_anterior == e.NADA
    assert registro.estado_novo == e.EVENTO_COMUNICADO
    assert registro.versao_regra == "ALV v1.0"
    assert registro.dados == {"linha": 1}
    assert _do_pedido(duarte.caio).count() == 1


def test_cada_transicao_do_historico_tem_um_registro_igual_na_trilha(aprovado):
    transicoes = list(RegistroTransicao.objects.order_by("id"))
    registros = list(RegistroAuditoria.objects.filter(acao__in=ACOES_DE_TRANSICAO).order_by("sequencia"))

    assert len(transicoes) == len(registros)
    for transicao, registro in zip(transicoes, registros):
        assert (registro.pedido_id, registro.acao, registro.estado_anterior, registro.estado_novo) == (
            transicao.pedido_id, transicao.acao, transicao.de, transicao.para)
        assert registro.ator_id == transicao.autor_id
        assert registro.dados["linha"] == transicao.numero
    # Marina passou pelas linhas 1, 2, 3, 4 e 7 da tabela.
    # Marina went through rows 1, 2, 3, 4 and 7 of the table.
    linhas = [r.dados["linha"] for r in _do_pedido(aprovado.marina).filter(acao__in=ACOES_DE_TRANSICAO)]
    assert linhas == [1, 2, 3, 4, 7]


def test_transicao_do_sistema_fica_sem_ator_e_com_o_papel_sistema(aprovado):
    registro = _do_pedido(aprovado.marina, e.PARECER_APROVA).get()
    assert registro.ator is None
    assert registro.papel == trilha.SISTEMA
    assert registro.nome_ator == "Sistema"


def test_cancelar_o_caso_grava_um_registro_por_pedido_em_andamento(duarte):
    cancelar_com_prova_de_vida(duarte.caso, duarte.p["helena"], "Comunicação feita por engano")
    registros = RegistroAuditoria.objects.filter(acao=e.CANCELAR_CASO)
    assert registros.count() == 2
    assert {registro.papel for registro in registros} == {"titular"}
    assert {registro.estado_novo for registro in registros} == {e.ENCERRADO}
    assert verificar().problemas == []


def test_a_versao_da_regra_junta_o_pais_da_estrutura_e_o_do_beneficiario(perfis):
    # A Sofia passa a morar em um país fictício que nunca tem arquivo de regra.
    # Sofia now lives in a fictional country that never has a rule file.
    Beneficiario.objects.filter(nome="Sofia Mendes").update(pais="NRT")
    caso = abrir_caso(perfis["alvaro"], comunicado_por=perfis["renato"])
    versoes = {
        registro.pedido.beneficiario.nome: registro.versao_regra
        for registro in RegistroAuditoria.objects.filter(caso=caso).select_related("pedido__beneficiario")
    }
    assert versoes["Clara Mendes"] == "ALV v1.0, BRI v1.0"
    assert versoes["Tiago Mendes"] == "ALV v1.0"
    # País sem arquivo de regra: só a regra da estrutura aparece.
    # Country with no rule file: only the structure's rule shows up.
    assert versoes["Sofia Mendes"] == "ALV v1.0"


def test_acao_recusada_nao_deixa_registro(duarte):
    antes = RegistroAuditoria.objects.count()
    with pytest.raises(PermissionDenied):
        executar(duarte.marina, e.INICIAR_VERIFICACAO, duarte.p["tiago"])
    with pytest.raises(e.TransicaoInvalida):
        executar(duarte.marina, e.ESCOLHER_SAIDA, duarte.p["marina"])
    assert RegistroAuditoria.objects.count() == antes


# --- Outros acontecimentos / Other events ------------------------------------

def test_alterar_o_cadastro_fica_na_trilha(perfis):
    # A carga de demonstração cria três versões: duas da Helena e uma do Álvaro.
    # The demo data creates three versions: two for Helena and one for Álvaro.
    registros = list(RegistroAuditoria.objects.filter(acao=trilha.ALTERAR_CADASTRO))
    assert [(registro.ator.username, registro.dados["versao_cadastro"]) for registro in registros] == [
        ("helena", 1), ("helena", 2), ("alvaro", 1)]
    assert all(registro.papel == "titular" and registro.caso is None for registro in registros)


def test_documento_enviado_fica_na_trilha_uma_vez(duarte):
    marina = duarte.p["marina"]
    executar(duarte.marina, e.INICIAR_VERIFICACAO, marina)
    enviar_documento(duarte.marina, "atestado_obito", marina)
    enviar_documento(duarte.marina, "atestado_obito", marina)

    registro = _do_pedido(duarte.marina, trilha.ENVIAR_DOCUMENTO).get()
    assert registro.dados == {"documento": "atestado_obito"}
    assert registro.estado_anterior == registro.estado_novo == e.EM_VERIFICACAO
    assert registro.papel == "beneficiario"


def test_resposta_que_nao_confirma_tambem_fica_na_trilha(aprovado):
    respostas = RegistroAuditoria.objects.filter(acao=trilha.RESPONDER_CONFIRMACAO).order_by("sequencia")
    assert [(registro.ator.username, registro.dados["confirma"]) for registro in respostas] == [
        ("sergio", False), ("otavio", True), ("livia", True)]
    assert all(registro.caso_id == aprovado.caso.pk and registro.pedido is None for registro in respostas)


def test_parecer_emitido_fica_na_trilha(aprovado):
    registro = _do_pedido(aprovado.marina, trilha.EMITIR_PARECER).get()
    assert registro.dados == {"parecer": 1, "decisao": "aprova"}
    assert registro.papel == trilha.SISTEMA


# --- Hash encadeado / Chained hash -------------------------------------------

def test_cada_registro_guarda_o_hash_do_anterior(aprovado):
    registros = list(RegistroAuditoria.objects.order_by("sequencia"))
    assert [registro.sequencia for registro in registros] == list(range(1, len(registros) + 1))
    assert registros[0].hash_anterior == trilha.GENESE
    for anterior, atual in zip(registros, registros[1:]):
        assert atual.hash_anterior == anterior.hash_registro
    for registro in registros:
        assert registro.hash_registro == trilha.calcular_hash(registro.hash_anterior, registro.conteudo())


def test_trilha_sem_adulteracao_esta_integra(aprovado):
    resultado = verificar()
    assert resultado.problemas == []
    assert resultado.total == RegistroAuditoria.objects.count()
    assert resultado.ultimo_hash == RegistroAuditoria.objects.order_by("-sequencia").first().hash_registro


# --- Só acréscimo / Append-only ----------------------------------------------

def test_registro_nao_pode_ser_editado_nem_apagado(duarte):
    registro = RegistroAuditoria.objects.order_by("sequencia").first()
    registro.estado_novo = e.EXECUTADO
    with pytest.raises(RuntimeError):
        registro.save()
    with pytest.raises(RuntimeError):
        registro.delete()


def test_consulta_nao_altera_nem_apaga_varios_registros(duarte):
    with pytest.raises(RuntimeError):
        RegistroAuditoria.objects.all().update(estado_novo=e.EXECUTADO)
    with pytest.raises(RuntimeError):
        RegistroAuditoria.objects.filter(acao=e.COMUNICAR_EVENTO).delete()
    assert verificar().problemas == []


# --- Adulteração direto no banco / Tampering straight on the database --------

def test_verificacao_acusa_registro_alterado_direto_no_banco(aprovado):
    alvo = _do_pedido(aprovado.marina, e.CONCLUIR_DOCUMENTOS).get()
    _sql(f"UPDATE {_tabela(RegistroAuditoria)} SET papel = %s WHERE sequencia = %s", ["analista", alvo.sequencia])

    resultado = verificar()
    assert [problema.sequencia for problema in resultado.problemas] == [alvo.sequencia]
    assert "alterado" in _textos(resultado)


def test_verificacao_acusa_quem_alterou_e_refez_o_hash(aprovado):
    alvo = _do_pedido(aprovado.marina, e.CONCLUIR_DOCUMENTOS).get()
    alvo.papel = "analista"
    refeito = trilha.calcular_hash(alvo.hash_anterior, alvo.conteudo())
    _sql(f"UPDATE {_tabela(RegistroAuditoria)} SET papel = %s, hash_registro = %s WHERE sequencia = %s",
         ["analista", refeito, alvo.sequencia])

    resultado = verificar()
    assert [problema.sequencia for problema in resultado.problemas] == [alvo.sequencia + 1]
    assert "elo" in _textos(resultado)


def test_verificacao_acusa_registro_apagado_do_meio(aprovado):
    alvo = _do_pedido(aprovado.marina, trilha.ENVIAR_DOCUMENTO).first()
    _sql(f"DELETE FROM {_tabela(RegistroAuditoria)} WHERE sequencia = %s", [alvo.sequencia])

    resultado = verificar()
    assert "Faltam registros" in _textos(resultado)
    assert resultado.problemas[0].sequencia == alvo.sequencia + 1


def test_verificacao_acusa_os_ultimos_registros_apagados(aprovado):
    # A cadeia continua fechando, mas o histórico do pedido mostra o que sumiu.
    # The chain still closes, but the request history shows what is gone.
    ultimo = RegistroAuditoria.objects.order_by("-sequencia").first()
    assert ultimo.acao == e.PARECER_APROVA
    _sql(f"DELETE FROM {_tabela(RegistroAuditoria)} WHERE sequencia = %s", [ultimo.sequencia])

    resultado = verificar()
    assert "não está na trilha" in _textos(resultado)


def test_verificacao_acusa_estado_do_pedido_mudado_direto_no_banco(aprovado):
    _sql(f"UPDATE {_tabela(Pedido)} SET estado = %s WHERE id = %s", [e.EXECUTADO, aprovado.marina.pk])

    resultado = verificar()
    assert "Executado" in _textos(resultado)
    assert "Prazo de contestação" in _textos(resultado)


def test_verificacao_acusa_historico_do_pedido_alterado_direto_no_banco(aprovado):
    transicao = RegistroTransicao.objects.get(pedido=aprovado.marina, acao=e.PARECER_APROVA)
    _sql(f"UPDATE {_tabela(RegistroTransicao)} SET para = %s WHERE id = %s", [e.EXECUTADO, transicao.pk])

    assert "não bate com a trilha" in _textos(verificar())


# --- Nada sensível na trilha / Nothing sensitive in the trail ----------------

def test_trilha_recusa_dado_que_nao_esta_na_lista(duarte):
    antes = RegistroAuditoria.objects.count()
    for dados in ({"senha": "segredo"}, {"token_de_sessao": "abc123"}, {"cpf": "000.000.000-00"}):
        with pytest.raises(ValueError):
            registrar(e.COMUNICAR_EVENTO, ator=duarte.p["renato"], caso=duarte.caso, dados=dados)
    assert RegistroAuditoria.objects.count() == antes


def test_conteudo_da_trilha_nao_tem_nome_nem_texto_escrito_pelas_pessoas(aprovado):
    tudo = " ".join(trilha.serializar(registro.conteudo()) for registro in RegistroAuditoria.objects.all())
    for texto in ("Marina", "Helena", "Renato", "Sérgio", "Falei com a Helena", "sessionid", "password"):
        assert texto not in tudo


# --- Comandos / Commands -----------------------------------------------------

def test_comando_diz_que_a_trilha_esta_integra(aprovado):
    saida = StringIO()
    call_command("verificar_trilha", stdout=saida)
    assert "Trilha íntegra" in saida.getvalue()
    assert verificar().ultimo_hash in saida.getvalue()


def test_comando_termina_com_erro_quando_a_trilha_foi_adulterada(aprovado):
    _sql(f"UPDATE {_tabela(RegistroAuditoria)} SET acao = %s WHERE sequencia = %s", [e.CANCELAR_CASO, 2])
    with pytest.raises(CommandError):
        call_command("verificar_trilha", stdout=StringIO(), stderr=StringIO())


def test_importar_historico_grava_as_transicoes_antigas_uma_unica_vez(aprovado):
    # Banco que já tinha casos antes de a trilha existir: histórico cheio, trilha vazia.
    # A database that already had cases before the trail existed: full history, empty trail.
    _sql(f"DELETE FROM {_tabela(RegistroAuditoria)}")
    assert verificar().problemas != []

    assert importar_historico() == RegistroTransicao.objects.count()
    assert verificar().problemas == []
    assert importar_historico() == 0
    assert RegistroAuditoria.objects.count() == RegistroTransicao.objects.count()


# --- Tela do auditor / Auditor's screen --------------------------------------

def test_auditor_ve_a_trilha_integra(client, aprovado):
    client.force_login(aprovado.p["marcos"])
    pagina = client.get(reverse("trilha_auditoria")).content.decode()

    assert "Trilha íntegra" in pagina
    assert verificar().ultimo_hash in pagina
    assert aprovado.caso.codigo in pagina
    assert "Parecer aprova" in pagina
    assert "Não confirmou" in pagina


def test_tela_mostra_o_problema_quando_a_trilha_foi_adulterada(client, aprovado):
    _sql(f"UPDATE {_tabela(RegistroAuditoria)} SET estado_novo = %s WHERE sequencia = %s", [e.EXECUTADO, 5])
    client.force_login(aprovado.p["marcos"])
    pagina = client.get(reverse("trilha_auditoria")).content.decode()

    assert "Com problemas" in pagina
    assert "Registro 5:" in pagina
    assert "Trilha íntegra" not in pagina


@pytest.mark.parametrize("quem", ["renato", "julia", "helena", "marina", "bruno", "otavio"])
def test_so_o_auditor_abre_a_trilha(client, perfis, quem):
    client.force_login(perfis[quem])
    assert client.get(reverse("trilha_auditoria")).status_code == 403
    assert "Trilha de auditoria" not in client.get(reverse("painel")).content.decode()


def test_quem_nao_entrou_nao_abre_a_trilha(client, perfis):
    assert client.get(reverse("trilha_auditoria")).status_code == 302


def test_auditor_tem_o_atalho_da_trilha_no_menu_e_no_painel(client, perfis):
    client.force_login(perfis["marcos"])
    pagina = client.get(reverse("painel")).content.decode()
    assert pagina.count(reverse("trilha_auditoria")) == 2

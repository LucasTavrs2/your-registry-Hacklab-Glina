"""Testes das permissões por papel (RF8), com banco.

Cada papel tem um teste tentando ações que não são dele, direto nas funções
do sistema, sem passar pela tela. Assim fica provado que a recusa vem do
servidor, e não de um botão escondido.

Tests of the role permissions (RF8), with database.

Each role has a test attempting actions that are not its own, straight on the
system functions, bypassing the screen. This proves the refusal comes from
the server, not from a hidden button.
"""
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest
from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.urls import reverse

from cartorio import estados as e
from cartorio import papeis, trilha
from cartorio.auditoria import verificar
from cartorio.cadastro import criar_versao, versao_vigente
from cartorio.cancelamento import cancelar_com_prova_de_vida
from cartorio.confirmacoes import responder
from cartorio.contestacao import vencer_prazos
from cartorio.models import (
    Beneficiario,
    Caso,
    Confirmacao,
    Pedido,
    PessoaConfianca,
    RegistroAuditoria,
    RegistroTransicao,
    Usuario,
    VersaoCadastro,
)
from cartorio.parecer import registrar_revisao
from cartorio.pedidos import abrir_caso, cancelar_caso, executar
from cartorio.saidas import escolher_saida
from cartorio.verificacao import concluir_envio, enviar_documento

# Um perfil de demonstração para cada papel.
# One demo profile for each role.
PERFIL_DO_PAPEL = {
    papeis.TITULAR: "helena",
    papeis.BENEFICIARIO: "marina",
    papeis.REPRESENTANTE: "bruno",
    papeis.PESSOA_CONFIANCA: "otavio",
    papeis.ASSESSOR: "renato",
    papeis.ANALISTA: "julia",
    papeis.AUDITOR: "marcos",
}

# Telas protegidas por papel e a ação que cada uma representa na matriz.
# Screens protected by role and the action each one stands for in the matrix.
TELAS = [
    ("cadastro", trilha.ALTERAR_CADASTRO),
    ("comunicar_evento", e.COMUNICAR_EVENTO),
    ("casos", papeis.VER_CASOS),
    ("caixa_saida", papeis.VER_CAIXA_DE_SAIDA),
    ("trilha_auditoria", papeis.VER_TRILHA),
]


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


def _estado(pedido):
    return Pedido.objects.get(pk=pedido.pk).estado


def _negados():
    return RegistroAuditoria.objects.filter(acao=trilha.ACESSO_NEGADO)


def _recusa(funcao, *argumentos, **nomeados):
    with pytest.raises(PermissionDenied):
        funcao(*argumentos, **nomeados)


def _versao_direta(titular, perfis, beneficiario):
    """Grava uma versão do cadastro direto no banco, sem as validações do cadastro.

    Serve para montar combinações que o cadastro não deixa criar, e provar que
    as permissões seguram mesmo assim.

    Writes a registration version straight to the database, skipping the
    registration validations.

    It builds combinations the registration would not allow, to prove the
    permissions hold anyway.
    """
    numero = versao_vigente(titular).numero + 1
    versao = VersaoCadastro.objects.create(titular=titular, numero=numero, criada_por=titular)
    Beneficiario.objects.create(
        versao=versao, nome=beneficiario.get_full_name(), pais="ALV",
        data_nascimento=date(1980, 1, 1), percentual=Decimal("100"), usuario=beneficiario)
    for nome in ("otavio", "livia", "sergio"):
        PessoaConfianca.objects.create(versao=versao, usuario=perfis[nome])
    return versao


# --- Telas: a matriz conferida no servidor / Screens: the matrix checked on the server ---

@pytest.mark.parametrize("rota, acao", TELAS)
@pytest.mark.parametrize("papel", papeis.PAPEIS)
def test_cada_tela_abre_so_para_os_papeis_da_matriz(client, perfis, papel, rota, acao):
    client.force_login(perfis[PERFIL_DO_PAPEL[papel]])
    esperado = 200 if papeis.pode(papel, acao) else 403
    assert client.get(reverse(rota)).status_code == esperado


@pytest.mark.parametrize("papel", [papel for papel in papeis.PAPEIS if papel != papeis.ANALISTA])
def test_so_o_analista_envia_a_revisao_pela_tela(client, duarte, papel):
    client.force_login(duarte.p[PERFIL_DO_PAPEL[papel]])
    endereco = reverse("revisao_registrar", args=[duarte.caso.codigo, duarte.marina.pk])
    resposta = client.post(endereco, {"resultado": "aprovar", "justificativa": "Tentativa"})
    assert resposta.status_code == 403


# --- Um teste de acesso negado por papel / One denied-access test per role ---

def test_titular_nao_comunica_nao_confirma_e_nao_age_no_pedido(duarte):
    helena = duarte.p["helena"]
    _recusa(abrir_caso, duarte.p["alvaro"], comunicado_por=helena)
    _recusa(executar, duarte.marina, e.INICIAR_VERIFICACAO, helena)
    _recusa(responder, duarte.caso, helena, confirma=True)
    _recusa(registrar_revisao, duarte.marina, helena, True, "Tentativa")
    assert _estado(duarte.marina) == e.EVENTO_COMUNICADO


def test_beneficiario_nao_cancela_nao_revisa_nao_confirma_e_nao_mexe_no_cadastro(duarte):
    marina = duarte.p["marina"]
    _recusa(cancelar_caso, duarte.caso, marina, "Tentativa")
    _recusa(registrar_revisao, duarte.marina, marina, True, "Tentativa")
    _recusa(responder, duarte.caso, marina, confirma=True)
    _recusa(criar_versao, duarte.p["helena"], marina, [], [])
    # No pedido do irmão, o papel está certo, mas o vínculo não.
    # On the brother's request, the role is right, but the link is not.
    _recusa(executar, duarte.caio, e.INICIAR_VERIFICACAO, marina)
    assert Caso.objects.get(pk=duarte.caso.pk).cancelado_em is None


def test_representante_so_age_pelo_beneficiario_que_representa(duarte):
    bruno = duarte.p["bruno"]
    _recusa(executar, duarte.marina, e.INICIAR_VERIFICACAO, bruno)
    _recusa(enviar_documento, duarte.marina, "atestado_obito", bruno)
    _recusa(cancelar_caso, duarte.caso, bruno, "Tentativa")
    _recusa(responder, duarte.caso, bruno, confirma=True)
    assert _estado(duarte.marina) == e.EVENTO_COMUNICADO


def test_pessoa_de_confianca_so_confirma(duarte):
    otavio = duarte.p["otavio"]
    _recusa(abrir_caso, duarte.p["alvaro"], comunicado_por=otavio)
    _recusa(executar, duarte.marina, e.INICIAR_VERIFICACAO, otavio)
    _recusa(enviar_documento, duarte.marina, "atestado_obito", otavio)
    _recusa(cancelar_caso, duarte.caso, otavio, "Tentativa")
    _recusa(registrar_revisao, duarte.marina, otavio, True, "Tentativa")
    assert _estado(duarte.marina) == e.EVENTO_COMUNICADO


def test_assessor_comunica_mas_nao_confirma_nao_cancela_e_nao_age_no_pedido(duarte):
    renato = duarte.p["renato"]
    _recusa(responder, duarte.caso, renato, confirma=True)
    _recusa(cancelar_caso, duarte.caso, renato, "Tentativa")
    _recusa(executar, duarte.marina, e.INICIAR_VERIFICACAO, renato)
    _recusa(registrar_revisao, duarte.marina, renato, True, "Tentativa")
    _recusa(criar_versao, duarte.p["helena"], renato, [], [])
    assert Confirmacao.objects.count() == 0


def test_analista_nao_comunica_nao_confirma_e_nao_age_no_pedido(duarte):
    julia = duarte.p["julia"]
    _recusa(abrir_caso, duarte.p["alvaro"], comunicado_por=julia)
    _recusa(responder, duarte.caso, julia, confirma=True)
    _recusa(executar, duarte.marina, e.INICIAR_VERIFICACAO, julia)
    _recusa(enviar_documento, duarte.marina, "atestado_obito", julia)
    _recusa(criar_versao, duarte.p["helena"], julia, [], [])
    assert _estado(duarte.marina) == e.EVENTO_COMUNICADO


def test_auditor_nao_altera_nada(duarte):
    marcos = duarte.p["marcos"]
    transicoes = RegistroTransicao.objects.count()
    registros = RegistroAuditoria.objects.count()

    _recusa(abrir_caso, duarte.p["alvaro"], comunicado_por=marcos)
    _recusa(executar, duarte.marina, e.INICIAR_VERIFICACAO, marcos)
    _recusa(enviar_documento, duarte.marina, "atestado_obito", marcos)
    _recusa(responder, duarte.caso, marcos, confirma=True)
    _recusa(cancelar_caso, duarte.caso, marcos, "Tentativa")
    _recusa(registrar_revisao, duarte.marina, marcos, True, "Tentativa")
    _recusa(criar_versao, duarte.p["helena"], marcos, [], [])

    assert RegistroTransicao.objects.count() == transicoes
    assert RegistroAuditoria.objects.count() == registros
    assert Caso.objects.count() == 1
    assert Confirmacao.objects.count() == 0


def test_acao_do_sistema_nao_e_feita_por_pessoa(duarte):
    # O pedido da Marina é posto no prazo de contestação, de onde só o sistema o tira quando o prazo vence.
    # Marina's request is put in the contestation period, which only the system ends when the deadline passes.
    Pedido.objects.filter(pk=duarte.marina.pk).update(estado=e.PRAZO_CONTESTACAO)
    for nome in PERFIL_DO_PAPEL.values():
        _recusa(executar, duarte.marina, e.PRAZO_VENCE, duarte.p[nome])
    assert _estado(duarte.marina) == e.PRAZO_CONTESTACAO
    # E o sistema não faz o que é de uma pessoa.
    # And the system does not do what belongs to a person.
    _recusa(executar, duarte.caio, e.INICIAR_VERIFICACAO)
    assert _estado(duarte.caio) == e.EVENTO_COMUNICADO


# --- Acesso permitido / Allowed access ---------------------------------------

def test_cada_papel_faz_a_propria_acao(duarte):
    p = duarte.p
    assert executar(duarte.marina, e.INICIAR_VERIFICACAO, p["marina"]).estado == e.EM_VERIFICACAO
    assert executar(duarte.caio, e.INICIAR_VERIFICACAO, p["bruno"]).estado == e.EM_VERIFICACAO
    assert responder(duarte.caso, p["otavio"], confirma=True).confirma is True
    assert abrir_caso(p["alvaro"], comunicado_por=p["renato"]).pedidos.count() == 3
    assert cancelar_caso(duarte.caso, p["julia"], "Comunicação feita por engano").cancelado_em is not None


def test_titular_cancela_o_proprio_caso(duarte):
    assert cancelar_com_prova_de_vida(duarte.caso, duarte.p["helena"], "Estou viva").cancelado_em is not None
    assert _estado(duarte.marina) == e.ENCERRADO


# --- Papel e vínculo juntos / Role and link together -------------------------

def test_vinculo_sem_o_papel_certo_nao_basta(perfis):
    # Um assessor gravado como beneficiário, por fora do cadastro: o vínculo existe, o papel não serve.
    # An advisor stored as a beneficiary, bypassing the registration: the link exists, the role does not fit.
    helena, renato = perfis["helena"], perfis["renato"]
    _versao_direta(helena, perfis, beneficiario=renato)
    caso = abrir_caso(helena, comunicado_por=renato)
    pedido = caso.pedidos.get()

    with pytest.raises(PermissionDenied, match="papel"):
        executar(pedido, e.INICIAR_VERIFICACAO, renato)
    with pytest.raises(PermissionDenied, match="papel"):
        enviar_documento(pedido, "atestado_obito", renato)
    assert _estado(pedido) == e.EVENTO_COMUNICADO


# --- Separação de funções / Separation of duties -----------------------------

def test_quem_comunicou_o_falecimento_nao_confirma(perfis):
    helena, otavio = perfis["helena"], perfis["otavio"]
    # Caso gravado direto no banco: pela tela, uma pessoa de confiança nem consegue comunicar.
    # Case written straight to the database: from the screen, a trusted person cannot even report.
    caso = Caso.objects.create(titular=helena, versao=versao_vigente(helena), comunicado_por=otavio)

    with pytest.raises(PermissionDenied, match="comunicou"):
        responder(caso, otavio, confirma=True)
    assert Confirmacao.objects.count() == 0


def test_quem_tem_a_receber_no_caso_nao_confirma(perfis):
    helena, otavio = perfis["helena"], perfis["otavio"]
    # Otávio como beneficiário e pessoa de confiança ao mesmo tempo, o que o cadastro não deixa.
    # Otávio as beneficiary and trusted person at once, which the registration does not allow.
    _versao_direta(helena, perfis, beneficiario=otavio)
    caso = abrir_caso(helena, comunicado_por=perfis["renato"])

    with pytest.raises(PermissionDenied, match="Beneficiário"):
        responder(caso, otavio, confirma=True)
    assert Confirmacao.objects.count() == 0


def test_quem_respondeu_sobre_o_falecimento_nao_executa_a_saida(duarte):
    marina = duarte.p["marina"]
    Confirmacao.objects.create(caso=duarte.caso, pessoa=marina, confirma=True)
    Pedido.objects.filter(pk=duarte.marina.pk).update(estado=e.AGUARDANDO_ESCOLHA)

    with pytest.raises(PermissionDenied, match="respondeu"):
        executar(duarte.marina, e.ESCOLHER_SAIDA, marina)
    assert _estado(duarte.marina) == e.AGUARDANDO_ESCOLHA


def test_quem_nao_respondeu_executa_a_saida_do_proprio_pedido(duarte):
    # O pedido percorre o caminho inteiro: sem parecer aprovado e sem prazo vencido não há saída.
    # The request goes the whole way: with no approving opinion and no expired deadline there is no exit.
    marina = duarte.p["marina"]
    responder(duarte.caso, duarte.p["otavio"], confirma=True)
    responder(duarte.caso, duarte.p["livia"], confirma=True)
    pedido = executar(duarte.marina, e.INICIAR_VERIFICACAO, marina)
    for tipo in ("atestado_obito", "documento_identidade", "prova_facial"):
        enviar_documento(pedido, tipo, marina)
    pedido = concluir_envio(pedido, marina)
    Caso.objects.filter(pk=duarte.caso.pk).update(dias_adiantados=31)
    vencer_prazos(duarte.caso)
    assert escolher_saida(pedido, marina, "portabilidade").estado == e.EXECUTADO


# --- Recusas na trilha de auditoria / Refusals in the audit trail ------------

def test_tela_recusada_pelo_papel_fica_na_trilha(client, perfis):
    client.force_login(perfis["marina"])
    assert client.get(reverse("casos")).status_code == 403

    registro = _negados().get()
    assert registro.ator == perfis["marina"]
    assert registro.papel == papeis.BENEFICIARIO
    assert registro.dados == {"rota": "casos"}
    assert registro.caso is None
    assert verificar().problemas == []


def test_caso_sem_vinculo_recebe_nao_encontrado_e_a_tentativa_fica_na_trilha(client, duarte):
    client.force_login(duarte.p["tiago"])
    assert client.get(reverse("caso", args=[duarte.caso.codigo])).status_code == 404

    registro = _negados().get()
    assert registro.ator == duarte.p["tiago"]
    assert registro.caso_id == duarte.caso.pk
    assert registro.dados == {"rota": "caso"}


def test_tentativa_no_pedido_de_outro_fica_na_trilha_com_o_pedido(client, duarte):
    client.force_login(duarte.p["bruno"])
    endereco = reverse("pedido_iniciar", args=[duarte.caso.codigo, duarte.marina.pk])
    assert client.post(endereco).status_code == 404

    registro = _negados().get()
    assert registro.pedido_id == duarte.marina.pk
    assert registro.papel == papeis.REPRESENTANTE
    assert registro.estado_novo == e.EVENTO_COMUNICADO
    assert registro.dados == {"rota": "pedido_iniciar"}
    assert _estado(duarte.marina) == e.EVENTO_COMUNICADO
    assert verificar().problemas == []


def test_quem_nao_entrou_e_mandado_para_a_entrada_e_nao_gera_registro(client, duarte):
    assert client.get(reverse("casos")).status_code == 302
    assert client.get(reverse("caso", args=[duarte.caso.codigo])).status_code == 302
    assert _negados().count() == 0


def test_acesso_permitido_nao_gera_registro_de_recusa(client, duarte):
    client.force_login(duarte.p["renato"])
    assert client.get(reverse("casos")).status_code == 200
    assert client.get(reverse("caso", args=[duarte.caso.codigo])).status_code == 200
    assert _negados().count() == 0


def test_auditor_ve_as_recusas_na_tela_da_trilha(client, perfis):
    client.force_login(perfis["marina"])
    client.get(reverse("casos"))
    client.force_login(perfis["marcos"])
    pagina = client.get(reverse("trilha_auditoria")).content.decode()

    assert "Acesso negado" in pagina
    assert "Tentou: casos" in pagina
    assert "Trilha íntegra" in pagina

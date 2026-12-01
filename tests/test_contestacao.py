"""Testes do prazo de contestação, da contestação e da revisão humana (RF10), com banco.

Usam a família Duarte: o pedido da Marina é aprovado pelas regras de Alvor e
entra no prazo de 30 dias. Bruno, que representa o Caio, é o outro
beneficiário do caso. Renato é o assessor e Júlia, a analista.

Tests of the contestation deadline, the contestation and the human review
(RF10), with database.

They use the Duarte family: Marina's request is approved under Alvor's rules
and enters the 30-day deadline. Bruno, who represents Caio, is the case's
other beneficiary. Renato is the advisor and Júlia, the analyst.
"""
from datetime import date, timedelta
from decimal import Decimal
from io import StringIO
from types import SimpleNamespace

import pytest
from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone

from cartorio import estados as e
from cartorio import trilha
from cartorio.auditoria import verificar
from cartorio.cadastro import versao_vigente
from cartorio.confirmacoes import responder
from cartorio.contestacao import (
    TAMANHO_MAXIMO_DO_TEXTO,
    adiantar_relogio,
    contestar,
    decidir,
    preencher_prazos_antigos,
    vencer_prazos,
)
from cartorio.models import (
    Beneficiario,
    Caso,
    Contestacao,
    DecisaoContestacao,
    Pedido,
    PessoaConfianca,
    RegistroAuditoria,
    Usuario,
    VersaoCadastro,
)
from cartorio.parecer import registrar_revisao
from cartorio.pedidos import CondicaoNaoAtendida, abrir_caso, cancelar_caso, executar
from cartorio.verificacao import concluir_envio, enviar_documento

DOCUMENTOS_DE_ALVOR = ["atestado_obito", "documento_identidade", "prova_facial"]
PRAZO_DE_ALVOR = 30
PRAZO_DE_BRISA = 45


@pytest.fixture
def perfis(db):
    call_command("criar_demo")
    return {usuario.username: usuario for usuario in Usuario.objects.filter(demo=True)}


def _verificar(pedido, responsavel, tipos=DOCUMENTOS_DE_ALVOR):
    pedido = executar(pedido, e.INICIAR_VERIFICACAO, responsavel)
    for tipo in tipos:
        enviar_documento(pedido, tipo, responsavel)
    return concluir_envio(pedido, responsavel)


def _recarregar(pedido):
    return Pedido.objects.get(pk=pedido.pk)


def _adiantar_sem_conferir(caso, dias):
    """Muda o "hoje" do caso direto no banco, sem rodar a conferência dos prazos.

    Changes the case's "today" straight in the database, without running the deadline check.
    """
    Caso.objects.filter(pk=caso.pk).update(dias_adiantados=dias)


def _pagina(resposta):
    return resposta.content.decode()


@pytest.fixture
def duarte(perfis):
    """Caso da Helena com as duas confirmações e o pedido da Marina já aprovado, no prazo de contestação.

    Helena's case with both confirmations and Marina's request already approved, within the contestation deadline.
    """
    caso = abrir_caso(perfis["helena"], comunicado_por=perfis["renato"])
    responder(caso, perfis["otavio"], confirma=True)
    responder(caso, perfis["livia"], confirma=True)
    pedidos = {pedido.beneficiario.nome: pedido for pedido in caso.pedidos.all()}
    marina = _verificar(pedidos["Marina Duarte"], perfis["marina"])
    return SimpleNamespace(p=perfis, caso=caso, marina=marina, caio=pedidos["Caio Duarte"])


@pytest.fixture
def contestado(duarte):
    """O mesmo caso, com o pedido da Marina contestado pelo Bruno e à espera da analista.

    The same case, with Marina's request contested by Bruno and waiting for the analyst.
    """
    duarte.marina = contestar(duarte.marina, duarte.p["bruno"], "O percentual do Caio foi combinado em 50%")
    return duarte


def _versao_direta(titular, perfis, beneficiarios):
    """Grava uma versão do cadastro direto no banco, para montar famílias que a carga de demonstração não tem.

    Writes a registration version straight to the database, to build families the demo data lacks.
    """
    versao = VersaoCadastro.objects.create(
        titular=titular, numero=versao_vigente(titular).numero + 1, criada_por=titular)
    for dados in beneficiarios:
        Beneficiario.objects.create(versao=versao, **dados)
    for nome in ("ivo", "nadia", "raul"):
        PessoaConfianca.objects.create(versao=versao, usuario=perfis[nome])
    return versao


def _caso_do_alvaro(perfis, beneficiarios):
    _versao_direta(perfis["alvaro"], perfis, beneficiarios)
    caso = abrir_caso(perfis["alvaro"], comunicado_por=perfis["renato"])
    responder(caso, perfis["ivo"], confirma=True)
    responder(caso, perfis["nadia"], confirma=True)
    return caso


# --- A data-limite / The deadline ---------------------------------------------

def test_ao_aprovar_o_sistema_grava_a_data_limite_com_os_30_dias_de_alvor(duarte):
    assert duarte.marina.estado == e.PRAZO_CONTESTACAO
    assert duarte.marina.contestacao_ate == timezone.localdate() + timedelta(days=PRAZO_DE_ALVOR)
    # O número de dias é o do parecer, que cita a regra.
    # The number of days is the one in the opinion, which cites the rule.
    assert duarte.marina.pareceres.get().resultado["exigencias"]["prazo_contestacao_dias"] == PRAZO_DE_ALVOR


def test_beneficiaria_de_brisa_tem_os_45_dias_da_regra_efetiva(perfis):
    # Clara mora em Brisa e a estrutura é de Alvor: vale o maior prazo, o de Brisa.
    # Clara lives in Brisa and the structure is in Alvor: the longer deadline, Brisa's, applies.
    caso = _caso_do_alvaro(perfis, [{
        "nome": "Clara Mendes", "pais": "BRI", "data_nascimento": date(1968, 3, 2),
        "percentual": Decimal("100"), "usuario": perfis["clara"], "representante": perfis["bruno"],
    }])
    clara = _verificar(caso.pedidos.get(), perfis["clara"], DOCUMENTOS_DE_ALVOR + ["comprovante_vinculo"])
    assert clara.estado == e.EM_PARECER
    assert clara.contestacao_ate is None

    clara = registrar_revisao(clara, perfis["julia"], aprovada=True, justificativa="Documentos conferidos")
    assert clara.estado == e.PRAZO_CONTESTACAO
    assert clara.contestacao_ate == timezone.localdate() + timedelta(days=PRAZO_DE_BRISA)


def test_data_limite_conta_a_partir_do_hoje_do_caso(perfis):
    caso = abrir_caso(perfis["helena"], comunicado_por=perfis["renato"])
    responder(caso, perfis["otavio"], confirma=True)
    responder(caso, perfis["livia"], confirma=True)
    _adiantar_sem_conferir(caso, 10)

    marina = _verificar(caso.pedidos.get(beneficiario__nome="Marina Duarte"), perfis["marina"])
    assert marina.contestacao_ate == timezone.localdate() + timedelta(days=10 + PRAZO_DE_ALVOR)
    # O parecer usa a mesma data de referência do relógio do caso.
    # The opinion uses the same reference date as the case's clock.
    referencia = (timezone.localdate() + timedelta(days=10)).isoformat()
    assert marina.pareceres.get().entrada["data_referencia"] == referencia


def test_pedido_que_nao_foi_aprovado_nao_tem_data_limite(duarte):
    assert _recarregar(duarte.caio).contestacao_ate is None


# --- Transição 9: contestar / Transition 9: contest ---------------------------

def test_outro_beneficiario_contesta_dentro_do_prazo_com_motivo(duarte):
    bruno = duarte.p["bruno"]
    pedido = contestar(duarte.marina, bruno, "  O percentual do Caio foi combinado em 50%  ")

    assert pedido.estado == e.REVISAO_HUMANA
    contestacao = Contestacao.objects.get(pedido=pedido)
    assert (contestacao.autor, contestacao.motivo) == (bruno, "O percentual do Caio foi combinado em 50%")
    registro = pedido.transicoes.last()
    assert (registro.numero, registro.autor, registro.detalhe) == (9, bruno, "Contestação registrada")


def test_contestacao_vai_para_a_trilha_sem_o_motivo(duarte):
    contestar(duarte.marina, duarte.p["bruno"], "Motivo que não pode aparecer na trilha")

    registro = RegistroAuditoria.objects.get(acao=e.CONTESTAR)
    assert (registro.ator, registro.pedido_id) == (duarte.p["bruno"], duarte.marina.pk)
    assert (registro.estado_anterior, registro.estado_novo) == (e.PRAZO_CONTESTACAO, e.REVISAO_HUMANA)
    assert registro.dados == {"linha": 9}
    assert registro.versao_regra == "ALV v1.0"
    for gravado in RegistroAuditoria.objects.all():
        assert "Motivo" not in str(gravado.dados)
    assert verificar().problemas == []


def test_assessor_tambem_contesta(duarte):
    pedido = contestar(duarte.marina, duarte.p["renato"], "Documento de identidade em dúvida")
    assert pedido.estado == e.REVISAO_HUMANA
    assert Contestacao.objects.get().autor == duarte.p["renato"]


def test_no_ultimo_dia_do_prazo_ainda_da_para_contestar(duarte):
    _adiantar_sem_conferir(duarte.caso, PRAZO_DE_ALVOR)
    assert contestar(duarte.marina, duarte.p["bruno"], "No último dia").estado == e.REVISAO_HUMANA


def test_contestacao_fora_do_prazo_e_recusada(duarte):
    _adiantar_sem_conferir(duarte.caso, PRAZO_DE_ALVOR + 1)
    with pytest.raises(CondicaoNaoAtendida, match="terminou"):
        contestar(duarte.marina, duarte.p["bruno"], "Chegou tarde")
    assert _recarregar(duarte.marina).estado == e.PRAZO_CONTESTACAO
    assert Contestacao.objects.count() == 0


@pytest.mark.parametrize("motivo", ["", "   ", "x" * (TAMANHO_MAXIMO_DO_TEXTO + 1)])
def test_contestacao_exige_motivo_e_recusa_texto_sem_fim(duarte, motivo):
    with pytest.raises(CondicaoNaoAtendida):
        contestar(duarte.marina, duarte.p["bruno"], motivo)
    assert _recarregar(duarte.marina).estado == e.PRAZO_CONTESTACAO
    assert Contestacao.objects.count() == 0


def test_beneficiario_nao_contesta_o_proprio_pedido(duarte):
    with pytest.raises(PermissionDenied):
        contestar(duarte.marina, duarte.p["marina"], "Tentativa")
    assert Contestacao.objects.count() == 0


def test_representante_de_dois_beneficiarios_nao_contesta_o_pedido_pelo_qual_responde(perfis):
    # Bruno representa as duas crianças: é "outro beneficiário" e também responde pelo pedido da Lia.
    # Bruno represents both children: he is "another beneficiary" and also answers for Lia's request.
    bruno = perfis["bruno"]
    caso = _caso_do_alvaro(perfis, [
        {"nome": "Lia Mendes", "pais": "ALV", "data_nascimento": date(2012, 4, 9),
         "percentual": Decimal("50"), "representante": bruno},
        {"nome": "Davi Mendes", "pais": "ALV", "data_nascimento": date(2014, 6, 21),
         "percentual": Decimal("50"), "representante": bruno},
    ])
    lia = _verificar(caso.pedidos.get(beneficiario__nome="Lia Mendes"), bruno)
    assert lia.estado == e.PRAZO_CONTESTACAO

    with pytest.raises(PermissionDenied, match="próprio pedido"):
        contestar(lia, bruno, "Tentativa")
    assert _recarregar(lia).estado == e.PRAZO_CONTESTACAO
    assert Contestacao.objects.count() == 0


@pytest.mark.parametrize("quem", ["helena", "otavio", "julia", "marcos", "tiago"])
def test_quem_nao_e_outro_beneficiario_do_caso_nem_assessor_nao_contesta(duarte, quem):
    with pytest.raises(PermissionDenied):
        contestar(duarte.marina, duarte.p[quem], "Tentativa")
    assert _recarregar(duarte.marina).estado == e.PRAZO_CONTESTACAO
    assert Contestacao.objects.count() == 0


def test_chamada_direta_sem_contestacao_registrada_e_recusada(duarte):
    # Nem por fora da função contestar() o pedido vai à revisão humana sem um motivo gravado.
    # Not even around the contestar() function does the request reach human review without a stored reason.
    with pytest.raises(CondicaoNaoAtendida, match="motivo"):
        executar(duarte.marina, e.CONTESTAR, duarte.p["bruno"])
    assert _recarregar(duarte.marina).estado == e.PRAZO_CONTESTACAO


def test_pedido_recebe_uma_contestacao_so(contestado):
    with pytest.raises(e.TransicaoInvalida):
        contestar(contestado.marina, contestado.p["renato"], "Segunda contestação")
    assert Contestacao.objects.count() == 1


def test_contestacao_nao_pode_ser_editada_nem_apagada(contestado):
    contestacao = Contestacao.objects.get()
    contestacao.motivo = "Outro motivo"
    with pytest.raises(RuntimeError):
        contestacao.save()
    with pytest.raises(RuntimeError):
        contestacao.delete()


# --- Transição 10: o prazo vence / Transition 10: the deadline expires --------

def test_prazo_vencido_sem_contestacao_libera_o_pedido(duarte):
    _adiantar_sem_conferir(duarte.caso, PRAZO_DE_ALVOR + 1)
    liberados = vencer_prazos()

    assert [pedido.pk for pedido in liberados] == [duarte.marina.pk]
    pedido = _recarregar(duarte.marina)
    assert pedido.estado == e.AGUARDANDO_ESCOLHA
    registro = pedido.transicoes.last()
    assert (registro.numero, registro.autor) == (10, None)
    assert "sem contestação" in registro.detalhe
    # Rodar de novo não repete nada.
    # Running it again repeats nothing.
    assert vencer_prazos() == []
    assert list(pedido.transicoes.values_list("numero", flat=True)).count(10) == 1


@pytest.mark.parametrize("dias", [0, 1, PRAZO_DE_ALVOR])
def test_antes_do_fim_do_prazo_nem_o_sistema_libera_o_pedido(duarte, dias):
    _adiantar_sem_conferir(duarte.caso, dias)
    assert vencer_prazos() == []
    with pytest.raises(CondicaoNaoAtendida, match="vai até"):
        executar(duarte.marina, e.PRAZO_VENCE)
    assert _recarregar(duarte.marina).estado == e.PRAZO_CONTESTACAO


def test_pedido_contestado_nao_vence_por_prazo(contestado):
    _adiantar_sem_conferir(contestado.caso, 200)
    assert vencer_prazos() == []
    assert _recarregar(contestado.marina).estado == e.REVISAO_HUMANA


def test_conferencia_de_um_caso_nao_mexe_nos_outros(duarte):
    perfis = duarte.p
    outro = abrir_caso(perfis["alvaro"], comunicado_por=perfis["renato"])
    responder(outro, perfis["ivo"], confirma=True)
    responder(outro, perfis["nadia"], confirma=True)
    tiago = _verificar(outro.pedidos.get(beneficiario__nome="Tiago Mendes"), perfis["tiago"])
    _adiantar_sem_conferir(duarte.caso, PRAZO_DE_ALVOR + 1)
    _adiantar_sem_conferir(outro, PRAZO_DE_ALVOR + 1)

    assert [pedido.pk for pedido in vencer_prazos(duarte.caso)] == [duarte.marina.pk]
    assert _recarregar(tiago).estado == e.PRAZO_CONTESTACAO


def test_comando_vencer_prazos_libera_e_informa(duarte):
    _adiantar_sem_conferir(duarte.caso, PRAZO_DE_ALVOR + 1)
    saida = StringIO()
    call_command("vencer_prazos", stdout=saida)
    assert "Marina Duarte: Aguardando escolha" in saida.getvalue()
    assert "1 pedido(s) liberado(s)." in saida.getvalue()
    assert _recarregar(duarte.marina).estado == e.AGUARDANDO_ESCOLHA


def test_pedido_antigo_sem_data_limite_recebe_a_data_pela_aprovacao(duarte):
    # Simula um pedido que entrou no prazo antes de a data-limite existir.
    # Simulates a request that entered the period before the deadline field existed.
    Pedido.objects.filter(pk=duarte.marina.pk).update(contestacao_ate=None)
    assert vencer_prazos() == []

    assert preencher_prazos_antigos() == 1
    assert _recarregar(duarte.marina).contestacao_ate == timezone.localdate() + timedelta(days=PRAZO_DE_ALVOR)
    assert preencher_prazos_antigos() == 0


# --- Transições 11 e 12: a analista decide / Transitions 11 and 12: the analyst decides ---

def test_analista_rejeita_a_contestacao_e_o_pedido_segue_para_a_escolha(contestado):
    julia = contestado.p["julia"]
    pedido = decidir(contestado.marina, julia, aceita=False, justificativa="O cadastro vigente indica 60% e 40%")

    assert pedido.estado == e.AGUARDANDO_ESCOLHA
    decisao = DecisaoContestacao.objects.get()
    assert (decisao.analista, decisao.aceita) == (julia, False)
    assert decisao.justificativa == "O cadastro vigente indica 60% e 40%"
    registro = pedido.transicoes.last()
    assert (registro.numero, registro.autor, registro.detalhe) == (11, julia, "Contestação rejeitada")


def test_analista_aceita_a_contestacao_e_o_pedido_e_encerrado(contestado):
    pedido = decidir(contestado.marina, contestado.p["julia"], aceita=True, justificativa="Documento vencido")
    assert pedido.estado == e.ENCERRADO
    assert pedido.finalizado
    assert DecisaoContestacao.objects.get().aceita is True
    assert pedido.transicoes.last().numero == 12


@pytest.mark.parametrize("justificativa", ["", "   ", "x" * (TAMANHO_MAXIMO_DO_TEXTO + 1)])
def test_decisao_exige_justificativa(contestado, justificativa):
    with pytest.raises(CondicaoNaoAtendida):
        decidir(contestado.marina, contestado.p["julia"], aceita=True, justificativa=justificativa)
    assert _recarregar(contestado.marina).estado == e.REVISAO_HUMANA
    assert DecisaoContestacao.objects.count() == 0


@pytest.mark.parametrize("quem", ["renato", "bruno", "marina", "helena", "marcos", "otavio"])
def test_so_a_analista_decide_a_contestacao(contestado, quem):
    with pytest.raises(PermissionDenied):
        decidir(contestado.marina, contestado.p[quem], aceita=False, justificativa="Tentativa")
    assert _recarregar(contestado.marina).estado == e.REVISAO_HUMANA
    assert DecisaoContestacao.objects.count() == 0


def test_chamada_direta_sem_decisao_registrada_e_recusada(contestado):
    for acao in (e.REJEITAR_CONTESTACAO, e.ACEITAR_CONTESTACAO):
        with pytest.raises(CondicaoNaoAtendida, match="justificativa"):
            executar(contestado.marina, acao, contestado.p["julia"])
    assert _recarregar(contestado.marina).estado == e.REVISAO_HUMANA


def test_contestacao_e_decidida_uma_vez_so(contestado):
    julia = contestado.p["julia"]
    decidir(contestado.marina, julia, aceita=False, justificativa="Rejeitada")
    with pytest.raises(e.TransicaoInvalida):
        decidir(contestado.marina, julia, aceita=True, justificativa="Mudou de ideia")
    assert DecisaoContestacao.objects.count() == 1
    assert _recarregar(contestado.marina).estado == e.AGUARDANDO_ESCOLHA


def test_trilha_fica_integra_depois_do_caminho_inteiro_da_contestacao(contestado):
    decidir(contestado.marina, contestado.p["julia"], aceita=False, justificativa="Rejeitada")
    acoes = list(RegistroAuditoria.objects.filter(pedido=contestado.marina).values_list("acao", flat=True))
    assert acoes[-3:] == [e.PARECER_APROVA, e.CONTESTAR, e.REJEITAR_CONTESTACAO]
    assert verificar().problemas == []


# --- Relógio de teste / Test clock --------------------------------------------

def test_adiantar_o_relogio_vence_o_prazo_e_fica_na_trilha_como_simulacao(duarte):
    renato = duarte.p["renato"]
    caso = adiantar_relogio(duarte.caso, PRAZO_DE_ALVOR + 1, renato)

    assert caso.dias_adiantados == PRAZO_DE_ALVOR + 1
    assert _recarregar(duarte.marina).estado == e.AGUARDANDO_ESCOLHA
    registro = RegistroAuditoria.objects.get(acao=trilha.ADIANTAR_RELOGIO)
    assert (registro.ator, registro.caso_id, registro.papel) == (renato, duarte.caso.pk, "assessor")
    assert registro.dados == {"dias": PRAZO_DE_ALVOR + 1}
    assert "simula" in registro.nome_acao.lower()
    assert "simula" in registro.detalhe.lower()
    assert verificar().problemas == []


def test_adiantar_menos_que_o_prazo_nao_libera_o_pedido(duarte):
    adiantar_relogio(duarte.caso, 10, duarte.p["julia"])
    adiantar_relogio(duarte.caso, 20, duarte.p["julia"])
    assert Caso.objects.get(pk=duarte.caso.pk).dias_adiantados == 30
    assert _recarregar(duarte.marina).estado == e.PRAZO_CONTESTACAO

    adiantar_relogio(duarte.caso, 1, duarte.p["julia"])
    assert _recarregar(duarte.marina).estado == e.AGUARDANDO_ESCOLHA


def test_relogio_nao_muda_a_data_dos_registros(duarte):
    antes = list(duarte.marina.transicoes.values_list("id", "ocorrida_em"))
    adiantar_relogio(duarte.caso, 5, duarte.p["renato"])
    assert list(duarte.marina.transicoes.values_list("id", "ocorrida_em")) == antes


@pytest.mark.parametrize("quem", ["helena", "marina", "bruno", "otavio", "marcos"])
def test_so_assessor_e_analista_adiantam_o_relogio(duarte, quem):
    with pytest.raises(PermissionDenied):
        adiantar_relogio(duarte.caso, PRAZO_DE_ALVOR + 1, duarte.p[quem])
    assert Caso.objects.get(pk=duarte.caso.pk).dias_adiantados == 0
    assert _recarregar(duarte.marina).estado == e.PRAZO_CONTESTACAO


def test_perfil_que_nao_e_de_demonstracao_nao_adianta_o_relogio(duarte):
    analista = Usuario.objects.create_user(username="analista-real", papel="analista", demo=False)
    with pytest.raises(PermissionDenied):
        adiantar_relogio(duarte.caso, 31, analista)
    with pytest.raises(PermissionDenied):
        adiantar_relogio(duarte.caso, 31, None)
    assert Caso.objects.get(pk=duarte.caso.pk).dias_adiantados == 0


def test_fora_do_modo_de_demonstracao_o_relogio_nao_existe(duarte, settings):
    settings.MODO_DEMONSTRACAO = False
    with pytest.raises(PermissionDenied):
        adiantar_relogio(duarte.caso, 31, duarte.p["renato"])
    assert Caso.objects.get(pk=duarte.caso.pk).dias_adiantados == 0


@pytest.mark.parametrize("dias", [0, -1, 366, "31", 1.5, True, None])
def test_relogio_recusa_numero_de_dias_invalido(duarte, dias):
    with pytest.raises(CondicaoNaoAtendida):
        adiantar_relogio(duarte.caso, dias, duarte.p["renato"])
    assert Caso.objects.get(pk=duarte.caso.pk).dias_adiantados == 0
    assert not RegistroAuditoria.objects.filter(acao=trilha.ADIANTAR_RELOGIO).exists()


def test_relogio_de_caso_cancelado_nao_adianta(duarte):
    cancelar_caso(duarte.caso, duarte.p["julia"], "Evento falso")
    with pytest.raises(CondicaoNaoAtendida):
        adiantar_relogio(duarte.caso, 5, duarte.p["julia"])


# --- Telas / Screens ----------------------------------------------------------

def test_tela_do_caso_mostra_ate_quando_o_pedido_pode_ser_contestado(client, duarte):
    client.force_login(duarte.p["marina"])
    pagina = _pagina(client.get(reverse("caso", args=[duarte.caso.codigo])))
    limite = timezone.localdate() + timedelta(days=PRAZO_DE_ALVOR)
    assert "Pode ser contestado até" in pagina
    assert limite.strftime("%d/%m/%Y") in pagina
    assert "Faltam 30 dias" in pagina
    assert "ALV v1.0 item 4" in pagina
    # Ninguém contesta o próprio pedido: a Marina não vê o botão.
    # Nobody contests their own request: Marina does not see the button.
    assert reverse("contestar_pedido", args=[duarte.caso.codigo, duarte.marina.pk]) not in pagina


def test_outro_beneficiario_ve_o_que_pode_contestar_sem_ver_o_pedido(client, duarte):
    client.force_login(duarte.p["bruno"])
    pagina = _pagina(client.get(reverse("caso", args=[duarte.caso.codigo])))
    assert "Pedidos de outros beneficiários" in pagina
    assert "Marina Duarte" in pagina
    assert reverse("contestar_pedido", args=[duarte.caso.codigo, duarte.marina.pk]) in pagina
    # O parecer e os documentos da Marina não aparecem para o Bruno.
    # Marina's opinion and documents do not show up for Bruno.
    assert "Parecer 1" not in pagina
    assert "Documentos apresentados" not in pagina


def test_assessor_ve_o_botao_de_contestar_e_o_auditor_nao(client, duarte):
    endereco = reverse("contestar_pedido", args=[duarte.caso.codigo, duarte.marina.pk])
    client.force_login(duarte.p["renato"])
    assert endereco in _pagina(client.get(reverse("caso", args=[duarte.caso.codigo])))
    client.force_login(duarte.p["marcos"])
    assert endereco not in _pagina(client.get(reverse("caso", args=[duarte.caso.codigo])))


def test_outro_beneficiario_contesta_pela_tela(client, duarte):
    endereco = reverse("contestar_pedido", args=[duarte.caso.codigo, duarte.marina.pk])
    pagina_do_caso = reverse("caso", args=[duarte.caso.codigo])
    client.force_login(duarte.p["bruno"])
    assert "Contestar o pedido de Marina Duarte" in _pagina(client.get(endereco))

    resposta = client.post(endereco, {"motivo": "O percentual do Caio foi combinado em 50%", "ciente": "sim"})
    assert resposta.status_code == 302
    assert resposta.url == pagina_do_caso
    assert Contestacao.objects.get().autor == duarte.p["bruno"]
    assert _recarregar(duarte.marina).estado == e.REVISAO_HUMANA

    pagina = _pagina(client.get(pagina_do_caso))
    assert "Você contestou este pedido" in pagina
    assert "O percentual do Caio foi combinado em 50%" in pagina
    assert endereco not in pagina


def test_contestar_pela_tela_exige_a_declaracao_e_o_motivo(client, duarte):
    endereco = reverse("contestar_pedido", args=[duarte.caso.codigo, duarte.marina.pk])
    client.force_login(duarte.p["bruno"])

    pagina = _pagina(client.post(endereco, {"motivo": "Sem marcar a declaração"}))
    assert "Marque a declaração para continuar." in pagina
    assert "Sem marcar a declaração" in pagina
    pagina = _pagina(client.post(endereco, {"motivo": "   ", "ciente": "sim"}))
    assert "Escreva o motivo da contestação." in pagina

    assert Contestacao.objects.count() == 0
    assert _recarregar(duarte.marina).estado == e.PRAZO_CONTESTACAO


@pytest.mark.parametrize("quem", ["marina", "julia", "marcos", "tiago", "otavio"])
def test_tela_de_contestar_nao_abre_para_quem_nao_pode_contestar(client, duarte, quem):
    endereco = reverse("contestar_pedido", args=[duarte.caso.codigo, duarte.marina.pk])
    client.force_login(duarte.p[quem])
    assert client.get(endereco).status_code == 404
    assert client.post(endereco, {"motivo": "Tentativa", "ciente": "sim"}).status_code == 404
    assert Contestacao.objects.count() == 0
    # As duas tentativas ficam na trilha de auditoria.
    # Both attempts go into the audit trail.
    negados = RegistroAuditoria.objects.filter(acao=trilha.ACESSO_NEGADO, ator=duarte.p[quem])
    assert negados.count() == 2
    assert negados.first().dados == {"rota": "contestar_pedido"}


def test_tela_de_contestar_pede_perfil_a_quem_nao_entrou(client, duarte):
    endereco = reverse("contestar_pedido", args=[duarte.caso.codigo, duarte.marina.pk])
    assert client.get(endereco).status_code == 302
    assert Contestacao.objects.count() == 0


def test_tela_de_contestar_fora_do_prazo_volta_para_o_caso(client, duarte):
    _adiantar_sem_conferir(duarte.caso, PRAZO_DE_ALVOR + 1)
    endereco = reverse("contestar_pedido", args=[duarte.caso.codigo, duarte.marina.pk])
    client.force_login(duarte.p["bruno"])
    for resposta in (client.get(endereco), client.post(endereco, {"motivo": "Chegou tarde", "ciente": "sim"})):
        assert resposta.status_code == 302
        assert resposta.url == reverse("caso", args=[duarte.caso.codigo])
    assert Contestacao.objects.count() == 0


def test_quem_responde_pelo_pedido_sabe_da_contestacao_mas_nao_le_o_motivo(client, contestado):
    client.force_login(contestado.p["marina"])
    pagina = _pagina(client.get(reverse("caso", args=[contestado.caso.codigo])))
    assert "Contestação" in pagina
    assert "em revisão por uma analista" in pagina
    assert "O percentual do Caio foi combinado em 50%" not in pagina
    assert "Bruno Duarte" not in pagina


def test_painel_da_analista_lista_a_contestacao_que_espera_decisao(client, contestado):
    client.force_login(contestado.p["julia"])
    pagina = _pagina(client.get(reverse("painel")))
    assert "Contestações aguardando a sua decisão" in pagina
    assert "Marina Duarte" in pagina
    assert reverse("caso", args=[contestado.caso.codigo]) in pagina


def test_analista_decide_pela_tela_e_a_justificativa_aparece_para_as_partes(client, contestado):
    endereco = reverse("contestacao_decidir", args=[contestado.caso.codigo, contestado.marina.pk])
    pagina_do_caso = reverse("caso", args=[contestado.caso.codigo])
    client.force_login(contestado.p["julia"])
    pagina = _pagina(client.get(pagina_do_caso))
    assert endereco in pagina
    # A analista lê o motivo e quem contestou.
    # The analyst reads the reason and who contested.
    assert "O percentual do Caio foi combinado em 50%" in pagina
    assert "Bruno Duarte" in pagina

    resposta = client.post(endereco, {"decisao": "rejeitar", "justificativa": "O cadastro vigente indica 60% e 40%"})
    assert resposta.status_code == 302
    assert resposta.url == pagina_do_caso
    assert _recarregar(contestado.marina).estado == e.AGUARDANDO_ESCOLHA
    assert endereco not in _pagina(client.get(pagina_do_caso))

    for quem in ("marina", "bruno"):
        client.force_login(contestado.p[quem])
        pagina = _pagina(client.get(pagina_do_caso))
        assert "Contestação rejeitada" in pagina
        assert "O cadastro vigente indica 60% e 40%" in pagina


def test_decisao_pela_tela_sem_justificativa_ou_sem_escolha_nao_grava(client, contestado):
    endereco = reverse("contestacao_decidir", args=[contestado.caso.codigo, contestado.marina.pk])
    client.force_login(contestado.p["julia"])
    assert client.post(endereco, {"decisao": "aceitar", "justificativa": ""}).status_code == 302
    assert client.post(endereco, {"decisao": "talvez", "justificativa": "Texto"}).status_code == 302
    assert client.get(endereco).status_code == 405
    assert DecisaoContestacao.objects.count() == 0
    assert _recarregar(contestado.marina).estado == e.REVISAO_HUMANA


@pytest.mark.parametrize("quem", ["renato", "marcos", "bruno", "marina"])
def test_decisao_pela_tela_e_so_da_analista(client, contestado, quem):
    endereco = reverse("contestacao_decidir", args=[contestado.caso.codigo, contestado.marina.pk])
    client.force_login(contestado.p[quem])
    assert client.post(endereco, {"decisao": "aceitar", "justificativa": "Tentativa"}).status_code == 403
    assert DecisaoContestacao.objects.count() == 0
    assert _recarregar(contestado.marina).estado == e.REVISAO_HUMANA


def test_assessor_adianta_o_relogio_pela_tela_e_o_prazo_vence(client, duarte):
    endereco = reverse("relogio_adiantar", args=[duarte.caso.codigo])
    pagina_do_caso = reverse("caso", args=[duarte.caso.codigo])
    client.force_login(duarte.p["renato"])
    pagina = _pagina(client.get(pagina_do_caso))
    assert "Relógio de teste" in pagina
    assert "Simulado" in pagina
    assert endereco in pagina
    # O campo já vem com os dias que faltam para o prazo vencer.
    # The field comes filled with the days left until the deadline expires.
    assert 'value="31"' in pagina

    assert client.get(endereco).status_code == 405
    resposta = client.post(endereco, {"dias": "31"})
    assert resposta.status_code == 302
    assert resposta.url == pagina_do_caso
    assert _recarregar(duarte.marina).estado == e.AGUARDANDO_ESCOLHA

    # A Marina é avisada de que a data do caso está adiantada, e não vê o formulário.
    # Marina is told that the case's date is moved forward, and does not see the form.
    client.force_login(duarte.p["marina"])
    pagina = _pagina(client.get(pagina_do_caso))
    assert "Relógio de teste, simulado" in pagina
    assert "31 dias" in pagina
    assert endereco not in pagina


@pytest.mark.parametrize("dias", ["", "abc", "0", "366", "-5"])
def test_relogio_pela_tela_ignora_valor_invalido(client, duarte, dias):
    client.force_login(duarte.p["renato"])
    resposta = client.post(reverse("relogio_adiantar", args=[duarte.caso.codigo]), {"dias": dias})
    assert resposta.status_code == 302
    assert Caso.objects.get(pk=duarte.caso.pk).dias_adiantados == 0


@pytest.mark.parametrize("quem", ["marina", "bruno", "helena", "otavio", "marcos"])
def test_relogio_pela_tela_e_so_do_assessor_e_da_analista(client, duarte, quem):
    client.force_login(duarte.p[quem])
    resposta = client.post(reverse("relogio_adiantar", args=[duarte.caso.codigo]), {"dias": "31"})
    assert resposta.status_code == 403
    assert Caso.objects.get(pk=duarte.caso.pk).dias_adiantados == 0
    assert RegistroAuditoria.objects.filter(acao=trilha.ACESSO_NEGADO, ator=duarte.p[quem]).count() == 1


def test_fora_do_modo_de_demonstracao_a_tela_nao_tem_relogio(client, duarte, settings):
    settings.MODO_DEMONSTRACAO = False
    endereco = reverse("relogio_adiantar", args=[duarte.caso.codigo])
    client.force_login(duarte.p["renato"])
    assert client.post(endereco, {"dias": "31"}).status_code == 404
    pagina = _pagina(client.get(reverse("caso", args=[duarte.caso.codigo])))
    assert endereco not in pagina
    assert "Relógio de teste" not in pagina
    assert Caso.objects.get(pk=duarte.caso.pk).dias_adiantados == 0

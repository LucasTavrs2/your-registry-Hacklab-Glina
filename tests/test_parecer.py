"""Testes da integração do núcleo com o motor de regras.

Tests of the integration between the core and the rules engine.
"""
from datetime import date
from types import SimpleNamespace

import pytest
from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.urls import reverse

from cartorio import estados as e
from cartorio.confirmacoes import responder
from cartorio.models import Beneficiario, Parecer, Pedido, RevisaoAnalista, Usuario
from cartorio.parecer import aguarda_revisao, emitir_parecer, montar_caso, pedidos_aguardando_revisao, registrar_revisao
from cartorio.pedidos import CondicaoNaoAtendida, abrir_caso, executar
from cartorio.verificacao import concluir_envio, enviar_documento
from motor import avaliar, carregar_regras

DOCUMENTOS_DE_ALVOR = ["atestado_obito", "documento_identidade", "prova_facial"]
DATA_DE_REFERENCIA = date(2026, 11, 28)

# País fictício que nunca tem arquivo de regra, para o teste não depender de Costa Nova ter ou não ter regra.
# Fictional country that never has a rule file, so the test does not depend on Costa Nova having a rule or not.
PAIS_SEM_REGRA = "NRT"


@pytest.fixture
def perfis(db):
    call_command("criar_demo")
    return {usuario.username: usuario for usuario in Usuario.objects.filter(demo=True)}


def _verificar(pedido, responsavel, tipos):
    pedido = executar(pedido, e.INICIAR_VERIFICACAO, responsavel)
    for tipo in tipos:
        enviar_documento(pedido, tipo, responsavel)
    return concluir_envio(pedido, responsavel)


def _recarregar(pedido):
    return Pedido.objects.get(pk=pedido.pk)


@pytest.fixture
def duarte(perfis):
    """Caso da Helena já com as duas confirmações. Os pedidos ainda não enviaram documentos.

    Helena's case already with both confirmations. The requests have not submitted documents yet.
    """
    caso = abrir_caso(perfis["helena"], comunicado_por=perfis["renato"])
    responder(caso, perfis["otavio"], confirma=True)
    responder(caso, perfis["livia"], confirma=True)
    pedidos = {pedido.beneficiario.nome: pedido for pedido in caso.pedidos.all()}
    return SimpleNamespace(p=perfis, caso=caso, marina=pedidos["Marina Duarte"], caio=pedidos["Caio Duarte"])


@pytest.fixture
def mendes(perfis):
    """Caso do Álvaro já com as duas confirmações, com beneficiários em três países.

    Álvaro's case already with both confirmations, with beneficiaries in three countries.
    """
    # A Sofia fica em um país fictício que nunca tem arquivo de regra, para o teste
    # do país sem regra não depender de Costa Nova ter ou não ter regra.
    # Sofia is placed in a fictional country that never has a rule file, so the
    # no-rule test does not depend on Costa Nova having a rule or not.
    Beneficiario.objects.filter(nome="Sofia Mendes").update(pais=PAIS_SEM_REGRA)
    caso = abrir_caso(perfis["alvaro"], comunicado_por=perfis["renato"])
    responder(caso, perfis["ivo"], confirma=True)
    responder(caso, perfis["nadia"], confirma=True)
    pedidos = {pedido.beneficiario.nome: pedido for pedido in caso.pedidos.all()}
    return SimpleNamespace(
        p=perfis, caso=caso,
        clara=pedidos["Clara Mendes"], tiago=pedidos["Tiago Mendes"], sofia=pedidos["Sofia Mendes"])


@pytest.fixture
def clara_em_parecer(mendes):
    """Clara com os quatro documentos: o pedido para em parecer, à espera da analista.

    Clara with all four documents: the request rests at the opinion stage, waiting for the analyst.
    """
    return _verificar(mendes.clara, mendes.p["clara"], DOCUMENTOS_DE_ALVOR + ["comprovante_vinculo"])


def _pagina(resposta):
    return resposta.content.decode()


# --- O caso enviado ao motor / The case sent to the engine --------------------

def test_caso_montado_segue_o_contrato(duarte):
    enviar = _verificar(duarte.marina, duarte.p["marina"], DOCUMENTOS_DE_ALVOR)
    caso = montar_caso(enviar, DATA_DE_REFERENCIA)

    assert caso["caso_id"] == duarte.caso.codigo
    assert caso["pais_estrutura"] == "ALV"
    assert caso["data_referencia"] == "2026-11-28"
    assert caso["posicao"] == {"cotas": 1000, "valor_cota": 10.0, "data_aporte": "2026-03-28"}
    assert caso["beneficiario"]["pais"] == "ALV"
    assert caso["beneficiario"]["percentual"] == 60.0
    assert caso["beneficiario"]["idade"] == 34
    assert caso["beneficiario"]["representante_id"] is None
    assert caso["documentos"] == DOCUMENTOS_DE_ALVOR
    assert len(set(caso["confirmacoes"])) == 2
    assert caso["revisao_analista"] == "pendente"


def test_caso_do_menor_leva_a_idade_e_o_representante(duarte):
    caso = montar_caso(duarte.caio, DATA_DE_REFERENCIA)
    assert caso["beneficiario"]["idade"] == 15
    assert caso["beneficiario"]["representante_id"] == f"USU-{duarte.p['bruno'].pk}"
    assert caso["documentos"] == []


# --- Decisões do motor movem o pedido / Engine decisions move the request -----

def test_tudo_em_ordem_o_motor_aprova_e_abre_o_prazo(duarte):
    pedido = _verificar(duarte.marina, duarte.p["marina"], DOCUMENTOS_DE_ALVOR)
    assert pedido.estado == e.PRAZO_CONTESTACAO

    parecer = pedido.pareceres.get()
    assert (parecer.numero, parecer.decisao) == (1, "aprova")
    assert parecer.resultado["regras_aplicadas"] == [{"pais": "ALV", "versao": "1.0"}]
    assert parecer.resultado["exigencias"] == {
        "prazo_contestacao_dias": 30,
        "recebimento": "direto",
        "saidas_permitidas": ["portabilidade", "resgate"],
    }


def test_menor_com_representante_e_aprovado_so_com_portabilidade(duarte):
    pedido = _verificar(duarte.caio, duarte.p["bruno"], DOCUMENTOS_DE_ALVOR)
    assert pedido.estado == e.PRAZO_CONTESTACAO
    exigencias = pedido.pareceres.get().resultado["exigencias"]
    assert exigencias["recebimento"] == "representante_legal"
    assert exigencias["saidas_permitidas"] == ["portabilidade"]


def test_documento_faltando_o_motor_devolve_citando_a_regra(duarte):
    pedido = _verificar(duarte.marina, duarte.p["marina"], ["atestado_obito", "documento_identidade"])
    assert pedido.estado == e.EM_VERIFICACAO

    parecer = pedido.pareceres.get()
    assert parecer.decisao == "pede_documentos"
    assert parecer.resultado["pendencias"] == [
        {"tipo": "documento", "item": "prova_facial", "regra": "ALV v1.0 item 1"},
    ]


def test_depois_de_completar_o_motor_emite_o_parecer_2_e_aprova(duarte):
    marina = duarte.p["marina"]
    pedido = _verificar(duarte.marina, marina, ["atestado_obito", "documento_identidade"])
    enviar_documento(pedido, "prova_facial", marina)
    pedido = concluir_envio(pedido, marina)

    assert pedido.estado == e.PRAZO_CONTESTACAO
    assert [(parecer.numero, parecer.decisao) for parecer in pedido.pareceres.all()] == [
        (1, "pede_documentos"), (2, "aprova")]


def test_concluir_de_novo_sem_mudar_nada_nao_grava_parecer_repetido(duarte):
    marina = duarte.p["marina"]
    pedido = _verificar(duarte.marina, marina, ["documento_identidade"])
    pedido = concluir_envio(pedido, marina)

    assert pedido.estado == e.EM_VERIFICACAO
    assert pedido.pareceres.count() == 1
    assert list(pedido.transicoes.values_list("numero", flat=True)) == [1, 2, 3, 4, 5, 3, 4, 5]


def test_pais_sem_regra_o_motor_nega_e_encerra(mendes):
    pedido = _verificar(mendes.sofia, mendes.p["sofia"], DOCUMENTOS_DE_ALVOR)
    assert pedido.estado == e.ENCERRADO
    parecer = pedido.pareceres.get()
    assert parecer.decisao == "nega"
    assert PAIS_SEM_REGRA in parecer.resultado["justificativa"][0]["texto"]


def test_adulto_de_alvor_na_estrutura_de_alvor_e_aprovado(mendes):
    pedido = _verificar(mendes.tiago, mendes.p["tiago"], DOCUMENTOS_DE_ALVOR)
    assert pedido.estado == e.PRAZO_CONTESTACAO


def test_brisa_exige_analista_e_o_pedido_fica_em_parecer(mendes, clara_em_parecer):
    assert clara_em_parecer.estado == e.EM_PARECER
    resultado = clara_em_parecer.pareceres.get().resultado
    assert resultado["regras_aplicadas"] == [{"pais": "ALV", "versao": "1.0"}, {"pais": "BRI", "versao": "1.0"}]
    assert resultado["pendencias"] == [
        {"tipo": "revisao_analista", "regra": "BRI v1.0 item 3"},
        {"tipo": "representante", "regra": "BRI v1.0 item 5"},
    ]
    assert aguarda_revisao(clara_em_parecer)
    assert pedidos_aguardando_revisao() == [clara_em_parecer]


# --- Parecer guardado e reexecutável / Opinion stored and re-runnable ---------

def test_parecer_guardado_pode_ser_reexecutado_com_o_mesmo_resultado(duarte, mendes, clara_em_parecer):
    _verificar(duarte.marina, duarte.p["marina"], ["documento_identidade"])
    _verificar(mendes.sofia, mendes.p["sofia"], DOCUMENTOS_DE_ALVOR)
    regras = carregar_regras()

    assert Parecer.objects.count() == 3
    for parecer in Parecer.objects.all():
        assert avaliar(parecer.entrada, regras) == parecer.resultado


def test_parecer_nao_pode_ser_editado_nem_apagado(duarte):
    pedido = _verificar(duarte.marina, duarte.p["marina"], DOCUMENTOS_DE_ALVOR)
    parecer = pedido.pareceres.get()
    parecer.decisao = "nega"
    with pytest.raises(RuntimeError):
        parecer.save()
    with pytest.raises(RuntimeError):
        parecer.delete()
    assert Parecer.objects.get(pk=parecer.pk).decisao == "aprova"


def test_emitir_parecer_nao_age_fora_do_estado_em_parecer(duarte):
    pedido = emitir_parecer(duarte.marina)
    assert pedido.estado == e.EVENTO_COMUNICADO
    assert Parecer.objects.count() == 0


def test_comando_emitir_pareceres_nao_repete_parecer(mendes, clara_em_parecer):
    call_command("emitir_pareceres")
    assert clara_em_parecer.pareceres.count() == 1
    assert _recarregar(clara_em_parecer).estado == e.EM_PARECER


# --- Revisão do analista / Analyst review ------------------------------------

def test_analista_reprova_e_o_motor_nega(mendes, clara_em_parecer):
    pedido = registrar_revisao(clara_em_parecer, mendes.p["julia"], aprovada=False,
                               justificativa="Comprovante de vínculo inconsistente")
    assert pedido.estado == e.ENCERRADO
    assert list(pedido.transicoes.values_list("numero", flat=True)) == [1, 2, 3, 4, 6, 8]
    assert [parecer.decisao for parecer in pedido.pareceres.all()] == ["pede_documentos", "nega"]

    revisao = RevisaoAnalista.objects.get(pedido=pedido)
    assert revisao.analista == mendes.p["julia"]
    assert revisao.aprovada is False


def test_analista_aprova_e_a_pendencia_de_analista_some(mendes, clara_em_parecer):
    pedido = registrar_revisao(clara_em_parecer, mendes.p["julia"], aprovada=True,
                               justificativa="Documentos conferidos")
    assert pedido.estado == e.EM_PARECER
    assert not aguarda_revisao(pedido)
    assert pedido.pareceres.last().entrada["revisao_analista"] == "aprovada"


@pytest.mark.parametrize("quem", ["renato", "marcos", "clara", "alvaro"])
def test_so_o_analista_registra_revisao(mendes, clara_em_parecer, quem):
    with pytest.raises(PermissionDenied):
        registrar_revisao(clara_em_parecer, mendes.p[quem], aprovada=True, justificativa="Tentativa")
    assert RevisaoAnalista.objects.count() == 0


def test_revisao_exige_justificativa(mendes, clara_em_parecer):
    with pytest.raises(CondicaoNaoAtendida):
        registrar_revisao(clara_em_parecer, mendes.p["julia"], aprovada=True, justificativa="  ")
    assert RevisaoAnalista.objects.count() == 0


def test_nao_ha_revisao_quando_a_regra_nao_pede(duarte):
    # Em Alvor a regra não exige analista: o pedido já foi aprovado pelo motor.
    # In Alvor the rule requires no analyst: the request was already approved by the engine.
    pedido = _verificar(duarte.marina, duarte.p["marina"], DOCUMENTOS_DE_ALVOR)
    with pytest.raises(CondicaoNaoAtendida):
        registrar_revisao(pedido, duarte.p["julia"], aprovada=False, justificativa="Sem motivo")
    assert _recarregar(pedido).estado == e.PRAZO_CONTESTACAO
    assert RevisaoAnalista.objects.count() == 0


# --- Telas / Screens ---------------------------------------------------------

def test_beneficiario_ve_o_parecer_aprovado_com_as_regras(client, duarte):
    _verificar(duarte.marina, duarte.p["marina"], DOCUMENTOS_DE_ALVOR)
    client.force_login(duarte.p["marina"])
    pagina = _pagina(client.get(reverse("caso", args=[duarte.caso.codigo])))
    assert "Parecer 1: Aprovado" in pagina
    assert "Prazo de contestação: 30 dias" in pagina
    assert "ALV v1.0 item 4" in pagina


def test_beneficiario_ve_o_que_falta_e_a_regra_que_exige(client, duarte):
    pedido = _verificar(duarte.marina, duarte.p["marina"], ["atestado_obito", "documento_identidade"])
    client.force_login(duarte.p["marina"])
    pagina = _pagina(client.get(reverse("caso", args=[duarte.caso.codigo])))
    assert "Parecer 1: Com pendências" in pagina
    assert "Falta apresentar: prova facial." in pagina
    assert "ALV v1.0 item 1" in pagina
    assert "prova_facial" not in pagina
    assert reverse("verificacao", args=[duarte.caso.codigo, pedido.pk]) in pagina


def test_painel_da_analista_lista_o_pedido_que_aguarda_revisao(client, mendes, clara_em_parecer):
    client.force_login(mendes.p["julia"])
    pagina = _pagina(client.get(reverse("painel")))
    assert "Pedidos aguardando a sua revisão" in pagina
    assert "Clara Mendes" in pagina
    assert reverse("caso", args=[mendes.caso.codigo]) in pagina


def test_analista_registra_a_revisao_pela_tela(client, mendes, clara_em_parecer):
    endereco = reverse("revisao_registrar", args=[mendes.caso.codigo, clara_em_parecer.pk])
    pagina_do_caso = reverse("caso", args=[mendes.caso.codigo])
    client.force_login(mendes.p["julia"])
    assert endereco in _pagina(client.get(pagina_do_caso))

    resposta = client.post(endereco, {"resultado": "aprovar", "justificativa": "Documentos conferidos"})
    assert resposta.status_code == 302
    assert resposta.url == pagina_do_caso
    assert RevisaoAnalista.objects.get(pedido=clara_em_parecer).aprovada is True

    pagina = _pagina(client.get(pagina_do_caso))
    assert "Revisão do analista" in pagina
    assert "Documentos conferidos" in pagina
    assert "Parecer 2: Com pendências" in pagina
    assert endereco not in pagina


def test_revisao_pela_tela_sem_justificativa_nao_grava(client, mendes, clara_em_parecer):
    endereco = reverse("revisao_registrar", args=[mendes.caso.codigo, clara_em_parecer.pk])
    client.force_login(mendes.p["julia"])
    assert client.post(endereco, {"resultado": "reprovar", "justificativa": ""}).status_code == 302
    assert client.post(endereco, {"resultado": "talvez", "justificativa": "Texto"}).status_code == 302
    assert RevisaoAnalista.objects.count() == 0
    assert _recarregar(clara_em_parecer).estado == e.EM_PARECER


@pytest.mark.parametrize("quem", ["renato", "marcos", "clara"])
def test_revisao_pela_tela_e_so_da_analista(client, mendes, clara_em_parecer, quem):
    endereco = reverse("revisao_registrar", args=[mendes.caso.codigo, clara_em_parecer.pk])
    client.force_login(mendes.p[quem])
    assert client.post(endereco, {"resultado": "aprovar", "justificativa": "Tentativa"}).status_code == 403
    assert RevisaoAnalista.objects.count() == 0
    # Quem não é analista também não vê o formulário de revisão.
    # Anyone who is not the analyst does not see the review form either.
    if quem != "clara":
        assert endereco not in _pagina(client.get(reverse("caso", args=[mendes.caso.codigo])))


def test_revisao_exige_post(client, mendes, clara_em_parecer):
    endereco = reverse("revisao_registrar", args=[mendes.caso.codigo, clara_em_parecer.pk])
    client.force_login(mendes.p["julia"])
    assert client.get(endereco).status_code == 405

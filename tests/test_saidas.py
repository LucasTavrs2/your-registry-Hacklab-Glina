"""Testes da escolha e da execução da saída (RF11), com banco.

Usam a família Duarte: o pedido da Marina, adulta, pode sair por portabilidade
ou resgate; o do Caio, menor, só por portabilidade, pelo Bruno. Como a faixa
da penalidade depende da data, cada teste põe o aporte a um número certo de
meses do "hoje" do caso.

Tests of the choice and execution of the exit (RF11), with database.

They use the Duarte family: Marina's request, an adult, may exit by
portability or redemption; Caio's, a minor, only by portability, through
Bruno. Since the penalty bracket depends on the date, each test places the
deposit a known number of months before the case's "today".
"""
from datetime import date
from types import SimpleNamespace

import pytest
from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.urls import reverse

from cartorio import estados as e
from cartorio import relogio, trilha
from cartorio.auditoria import verificar
from cartorio.confirmacoes import responder
from cartorio.contestacao import vencer_prazos
from cartorio.demonstracao import reiniciar
from cartorio.models import Caso, Confirmacao, Pedido, Posicao, RegistroAuditoria, Saida, Usuario
from cartorio.pedidos import CondicaoNaoAtendida, abrir_caso, executar
from cartorio.saidas import apresentar, escolher_saida, saidas_permitidas
from cartorio.verificacao import concluir_envio, enviar_documento

DOCUMENTOS_DE_ALVOR = ["atestado_obito", "documento_identidade", "prova_facial"]


@pytest.fixture
def perfis(db):
    call_command("criar_demo")
    return {usuario.username: usuario for usuario in Usuario.objects.filter(demo=True)}


def _verificar(pedido, responsavel):
    pedido = executar(pedido, e.INICIAR_VERIFICACAO, responsavel)
    for tipo in DOCUMENTOS_DE_ALVOR:
        enviar_documento(pedido, tipo, responsavel)
    return concluir_envio(pedido, responsavel)


def _recarregar(pedido):
    return Pedido.objects.get(pk=pedido.pk)


def _meses_atras(dia, meses):
    """Mesma data, tantos meses antes. O dia fica no máximo em 28, para existir em qualquer mês.

    Same date, that many months earlier. The day is capped at 28, so it exists in any month.
    """
    total = dia.year * 12 + (dia.month - 1) - meses
    return date(total // 12, total % 12 + 1, min(dia.day, 28))


def _aporte_ha(caso, meses):
    """Põe o aporte do titular a tantos meses completos do "hoje" do caso.

    Places the holder's deposit that many full months before the case's "today".
    """
    hoje = relogio.hoje(Caso.objects.get(pk=caso.pk))
    Posicao.objects.filter(titular=caso.titular).update(data_aporte=_meses_atras(hoje, meses))


def _liberar(caso):
    """Põe o relógio do caso depois do fim do prazo e roda a conferência diária.

    Puts the case's clock past the end of the deadline and runs the daily check.
    """
    Caso.objects.filter(pk=caso.pk).update(dias_adiantados=60)
    vencer_prazos(caso)


def _pagina(resposta):
    return resposta.content.decode()


@pytest.fixture
def duarte(perfis):
    """Caso da Helena com os pedidos da Marina e do Caio liberados, à espera da escolha. Aporte há 8 meses.

    Helena's case with Marina's and Caio's requests released, waiting for the choice. Deposit 8 months ago.
    """
    caso = abrir_caso(perfis["helena"], comunicado_por=perfis["renato"])
    responder(caso, perfis["otavio"], confirma=True)
    responder(caso, perfis["livia"], confirma=True)
    pedidos = {pedido.beneficiario.nome: pedido for pedido in caso.pedidos.all()}
    _verificar(pedidos["Marina Duarte"], perfis["marina"])
    _verificar(pedidos["Caio Duarte"], perfis["bruno"])
    _liberar(caso)
    _aporte_ha(caso, 8)
    marina, caio = _recarregar(pedidos["Marina Duarte"]), _recarregar(pedidos["Caio Duarte"])
    assert (marina.estado, caio.estado) == (e.AGUARDANDO_ESCOLHA, e.AGUARDANDO_ESCOLHA)
    return SimpleNamespace(p=perfis, caso=caso, marina=marina, caio=caio)


# --- Saídas que o parecer permite / Exits the opinion allows ------------------

def test_adulta_tem_as_duas_saidas_e_o_menor_so_a_portabilidade(duarte):
    assert saidas_permitidas(duarte.marina) == ["portabilidade", "resgate"]
    assert saidas_permitidas(duarte.caio) == ["portabilidade"]


def test_pedido_sem_parecer_aprovado_nao_tem_saida(perfis):
    caso = abrir_caso(perfis["helena"], comunicado_por=perfis["renato"])
    assert saidas_permitidas(caso.pedidos.first()) == []
    assert apresentar(caso.pedidos.first()) is None


# --- Resgate, com a penalidade / Redemption, with the penalty -----------------

def test_resgate_da_marina_bate_com_docs_familias(duarte):
    marina = duarte.p["marina"]
    pedido = escolher_saida(duarte.marina, marina, "resgate")

    assert pedido.estado == e.EXECUTADO
    saida = Saida.objects.get(pedido=pedido)
    assert (saida.tipo, saida.escolhida_por) == ("resgate", marina)
    assert saida.protocolo.startswith("SIM-")
    assert (saida.calculo["cotas"], saida.calculo["valor_bruto"]) == ("600", "6000.00")
    resgate = saida.calculo["resgate"]
    assert (resgate["meses"], resgate["taxa_percentual"]) == (8, "5")
    assert (resgate["penalidade"], resgate["valor_liquido"]) == ("300.00", "5700.00")
    assert resgate["regra"] == "ALV v1.0 item 9"
    registro = pedido.transicoes.last()
    assert (registro.numero, registro.autor, registro.detalhe) == (13, marina, "Resgate")


@pytest.mark.parametrize("meses, taxa, penalidade, liquido", [
    (11, "5", "300.00", "5700.00"),
    (12, "2", "120.00", "5880.00"),
    (18, "2", "120.00", "5880.00"),
    (24, "0", "0.00", "6000.00"),
    (30, "0", "0.00", "6000.00"),
])
def test_penalidade_segue_a_faixa_de_meses_desde_o_aporte(duarte, meses, taxa, penalidade, liquido):
    _aporte_ha(duarte.caso, meses)
    escolher_saida(duarte.marina, duarte.p["marina"], "resgate")
    resgate = Saida.objects.get().calculo["resgate"]
    assert (resgate["meses"], resgate["taxa_percentual"]) == (meses, taxa)
    assert (resgate["penalidade"], resgate["valor_liquido"]) == (penalidade, liquido)


def test_a_conta_usa_a_data_de_hoje_do_caso(duarte):
    # Aporte a 11 meses do "hoje" do caso. Trinta e um dias depois, já passou de 12 meses.
    # Deposit 11 months before the case's "today". Thirty-one days later, it is past 12 months.
    _aporte_ha(duarte.caso, 11)
    assert apresentar(_recarregar(duarte.marina))["resgate"]["taxa"] == "5"
    Caso.objects.filter(pk=duarte.caso.pk).update(dias_adiantados=60 + 31)
    assert apresentar(_recarregar(duarte.marina))["resgate"]["taxa"] == "2"

    escolher_saida(duarte.marina, duarte.p["marina"], "resgate")
    saida = Saida.objects.get()
    assert saida.calculo["resgate"]["taxa_percentual"] == "2"
    assert saida.entrada["data_referencia"] == relogio.hoje(Caso.objects.get(pk=duarte.caso.pk)).isoformat()


# --- Portabilidade / Portability ----------------------------------------------

def test_portabilidade_passa_as_cotas_sem_penalidade(duarte):
    pedido = escolher_saida(duarte.marina, duarte.p["marina"], "portabilidade")
    assert pedido.estado == e.EXECUTADO
    saida = Saida.objects.get()
    assert saida.tipo == "portabilidade"
    assert saida.calculo["portabilidade"] == {"cotas": "600", "penalidade": "0.00"}
    assert pedido.transicoes.last().detalhe == "Portabilidade"


def test_representante_escolhe_a_portabilidade_pelo_menor(duarte):
    pedido = escolher_saida(duarte.caio, duarte.p["bruno"], "portabilidade")
    assert pedido.estado == e.EXECUTADO
    saida = Saida.objects.get()
    assert (saida.escolhida_por, saida.calculo["cotas"]) == (duarte.p["bruno"], "400")


def test_a_posicao_do_titular_nao_muda_e_a_outra_conta_continua_a_mesma(duarte):
    # A liquidação é simulada: executar um pedido não altera a conta do outro.
    # The settlement is simulated: executing one request does not change the other's calculation.
    antes = Posicao.objects.get(titular=duarte.p["helena"]).cotas
    escolher_saida(duarte.marina, duarte.p["marina"], "resgate")
    assert Posicao.objects.get(titular=duarte.p["helena"]).cotas == antes
    assert apresentar(duarte.caio)["portabilidade"]["cotas"] == "400"


# --- Nada fora das regras / Nothing outside the rules -------------------------

def test_menor_nao_resgata(duarte):
    with pytest.raises(CondicaoNaoAtendida, match="não permite"):
        escolher_saida(duarte.caio, duarte.p["bruno"], "resgate")
    assert _recarregar(duarte.caio).estado == e.AGUARDANDO_ESCOLHA
    assert Saida.objects.count() == 0


@pytest.mark.parametrize("tipo", ["", "venda", "RESGATE", None])
def test_saida_desconhecida_e_recusada(duarte, tipo):
    with pytest.raises(CondicaoNaoAtendida):
        escolher_saida(duarte.marina, duarte.p["marina"], tipo)
    assert _recarregar(duarte.marina).estado == e.AGUARDANDO_ESCOLHA
    assert Saida.objects.count() == 0


def test_a_saida_e_executada_uma_unica_vez(duarte):
    marina = duarte.p["marina"]
    pedido = escolher_saida(duarte.marina, marina, "resgate")
    for tipo in ("resgate", "portabilidade"):
        with pytest.raises(e.TransicaoInvalida):
            escolher_saida(pedido, marina, tipo)

    assert Saida.objects.filter(pedido=pedido).count() == 1
    assert Saida.objects.get().tipo == "resgate"
    assert list(pedido.transicoes.values_list("numero", flat=True)).count(13) == 1
    assert RegistroAuditoria.objects.filter(pedido=pedido, acao=trilha.LIQUIDAR_SAIDA).count() == 1


def test_chamada_direta_sem_saida_registrada_e_recusada(duarte):
    # Nem por fora da função escolher_saida() o pedido é executado sem a conta gravada.
    # Not even around the escolher_saida() function is the request executed without the stored calculation.
    with pytest.raises(CondicaoNaoAtendida, match="conta"):
        executar(duarte.marina, e.ESCOLHER_SAIDA, duarte.p["marina"])
    assert _recarregar(duarte.marina).estado == e.AGUARDANDO_ESCOLHA


def test_saida_gravada_por_fora_que_o_parecer_nao_permite_nao_e_executada(duarte):
    # Mesmo com um registro de resgate gravado direto no banco, o menor não resgata.
    # Even with a redemption record written straight to the database, the minor does not redeem.
    Saida.objects.create(pedido=duarte.caio, tipo="resgate", escolhida_por=duarte.p["bruno"], entrada={}, calculo={})
    with pytest.raises(CondicaoNaoAtendida, match="não permite"):
        executar(duarte.caio, e.ESCOLHER_SAIDA, duarte.p["bruno"])
    assert _recarregar(duarte.caio).estado == e.AGUARDANDO_ESCOLHA


@pytest.mark.parametrize("quem", ["bruno", "renato", "julia", "marcos", "helena", "otavio", "tiago"])
def test_so_quem_responde_pelo_pedido_escolhe_a_saida(duarte, quem):
    with pytest.raises(PermissionDenied):
        escolher_saida(duarte.marina, duarte.p[quem], "portabilidade")
    assert _recarregar(duarte.marina).estado == e.AGUARDANDO_ESCOLHA
    assert Saida.objects.count() == 0


def test_quem_respondeu_sobre_o_falecimento_nao_executa_a_saida(duarte):
    Confirmacao.objects.create(caso=duarte.caso, pessoa=duarte.p["marina"], confirma=True)
    with pytest.raises(PermissionDenied, match="respondeu"):
        escolher_saida(duarte.marina, duarte.p["marina"], "portabilidade")
    assert Saida.objects.count() == 0


def test_antes_de_o_prazo_vencer_nao_ha_escolha(perfis):
    caso = abrir_caso(perfis["helena"], comunicado_por=perfis["renato"])
    responder(caso, perfis["otavio"], confirma=True)
    responder(caso, perfis["livia"], confirma=True)
    marina = _verificar(caso.pedidos.get(beneficiario__nome="Marina Duarte"), perfis["marina"])
    assert marina.estado == e.PRAZO_CONTESTACAO

    with pytest.raises(e.TransicaoInvalida):
        escolher_saida(marina, perfis["marina"], "resgate")
    assert Saida.objects.count() == 0


def test_saida_nao_pode_ser_editada_nem_apagada(duarte):
    escolher_saida(duarte.marina, duarte.p["marina"], "resgate")
    saida = Saida.objects.get()
    saida.tipo = "portabilidade"
    with pytest.raises(RuntimeError):
        saida.save()
    with pytest.raises(RuntimeError):
        saida.delete()
    assert Saida.objects.get().tipo == "resgate"


# --- Trilha de auditoria / Audit trail ----------------------------------------

def test_trilha_diz_o_que_foi_executado_sem_guardar_valores(duarte):
    escolher_saida(duarte.marina, duarte.p["marina"], "resgate")

    registros = list(RegistroAuditoria.objects.filter(pedido=duarte.marina))
    assert [registro.acao for registro in registros[-3:]] == [e.PRAZO_VENCE, e.ESCOLHER_SAIDA, trilha.LIQUIDAR_SAIDA]
    escolha, liquidacao = registros[-2], registros[-1]
    assert (escolha.ator, escolha.estado_anterior, escolha.estado_novo) == (
        duarte.p["marina"], e.AGUARDANDO_ESCOLHA, e.EXECUTADO)
    assert (liquidacao.ator, liquidacao.papel) == (None, trilha.SISTEMA)
    assert liquidacao.dados == {"saida": "resgate"}
    assert liquidacao.versao_regra == "ALV v1.0"
    assert liquidacao.detalhe == "Resgate, com liquidação simulada"
    for registro in registros:
        assert "5700" not in str(registro.dados)
    assert verificar().problemas == []


def test_recusa_nao_deixa_registro_na_trilha(duarte):
    antes = RegistroAuditoria.objects.count()
    with pytest.raises(CondicaoNaoAtendida):
        escolher_saida(duarte.caio, duarte.p["bruno"], "resgate")
    with pytest.raises(PermissionDenied):
        escolher_saida(duarte.marina, duarte.p["bruno"], "resgate")
    assert RegistroAuditoria.objects.count() == antes


def test_reinicio_da_demonstracao_apaga_as_saidas(duarte):
    escolher_saida(duarte.marina, duarte.p["marina"], "resgate")
    reiniciar()
    assert Saida.objects.count() == 0
    assert verificar().problemas == []


# --- Telas / Screens ----------------------------------------------------------

def test_quem_responde_pelo_pedido_ve_o_botao_de_escolher(client, duarte):
    endereco = reverse("saida_escolher", args=[duarte.caso.codigo, duarte.marina.pk])
    client.force_login(duarte.p["marina"])
    assert endereco in _pagina(client.get(reverse("caso", args=[duarte.caso.codigo])))
    # A equipe acompanha o caso, mas não escolhe pela beneficiária.
    # The staff follow the case, but do not choose for the beneficiary.
    client.force_login(duarte.p["renato"])
    assert endereco not in _pagina(client.get(reverse("caso", args=[duarte.caso.codigo])))


def test_tela_mostra_a_conta_do_resgate_linha_a_linha_com_a_regra(client, duarte):
    client.force_login(duarte.p["marina"])
    pagina = _pagina(client.get(reverse("saida_escolher", args=[duarte.caso.codigo, duarte.marina.pk])))
    for trecho in ("600 cotas", "6.000,00", "- 300,00", "5.700,00", "5% do valor bruto",
                   "8 meses completos", "ALV v1.0 item 9", "Portabilidade", "Resgate"):
        assert trecho in pagina
    assert "não recomenda" in pagina
    assert "simulada" in pagina
    # Abrir a tela não executa nada.
    # Opening the screen executes nothing.
    assert _recarregar(duarte.marina).estado == e.AGUARDANDO_ESCOLHA
    assert Saida.objects.count() == 0


def test_tela_do_menor_so_oferece_a_portabilidade(client, duarte):
    endereco = reverse("saida_escolher", args=[duarte.caso.codigo, duarte.caio.pk])
    client.force_login(duarte.p["bruno"])
    pagina = _pagina(client.get(endereco))
    assert 'value="portabilidade"' in pagina
    assert 'value="resgate"' not in pagina
    assert "Não disponível neste pedido" in pagina
    assert "400 cotas" in pagina

    # Um formulário montado à mão pedindo o resgate é recusado.
    # A hand-built form asking for redemption is refused.
    referencia = apresentar(duarte.caio)["referencia"]
    pagina = _pagina(client.post(endereco, {"saida": "resgate", "ciente": "sim", "referencia": referencia}))
    assert "Escolha uma das saídas disponíveis para este pedido." in pagina
    assert _recarregar(duarte.caio).estado == e.AGUARDANDO_ESCOLHA
    assert Saida.objects.count() == 0


def test_escolha_pela_tela_exige_a_saida_e_a_declaracao(client, duarte):
    endereco = reverse("saida_escolher", args=[duarte.caso.codigo, duarte.marina.pk])
    referencia = apresentar(duarte.marina)["referencia"]
    client.force_login(duarte.p["marina"])

    pagina = _pagina(client.post(endereco, {"ciente": "sim", "referencia": referencia}))
    assert "Escolha uma das saídas disponíveis para este pedido." in pagina
    pagina = _pagina(client.post(endereco, {"saida": "resgate", "referencia": referencia}))
    assert "Marque a declaração para continuar." in pagina

    assert _recarregar(duarte.marina).estado == e.AGUARDANDO_ESCOLHA
    assert Saida.objects.count() == 0


def test_se_a_data_da_conta_mudou_a_pessoa_confere_de_novo(client, duarte):
    endereco = reverse("saida_escolher", args=[duarte.caso.codigo, duarte.marina.pk])
    client.force_login(duarte.p["marina"])
    for referencia in ("2020-01-01", ""):
        pagina = _pagina(client.post(endereco, {"saida": "resgate", "ciente": "sim", "referencia": referencia}))
        assert "A data mudou" in pagina
    assert _recarregar(duarte.marina).estado == e.AGUARDANDO_ESCOLHA
    assert Saida.objects.count() == 0


def test_beneficiaria_resgata_pela_tela_e_ve_a_conta_gravada(client, duarte):
    endereco = reverse("saida_escolher", args=[duarte.caso.codigo, duarte.marina.pk])
    pagina_do_caso = reverse("caso", args=[duarte.caso.codigo])
    referencia = apresentar(duarte.marina)["referencia"]
    client.force_login(duarte.p["marina"])

    resposta = client.post(endereco, {"saida": "resgate", "ciente": "sim", "referencia": referencia})
    assert resposta.status_code == 302
    assert resposta.url == pagina_do_caso
    assert _recarregar(duarte.marina).estado == e.EXECUTADO

    pagina = _pagina(client.get(pagina_do_caso))
    saida = Saida.objects.get()
    for trecho in ("Saída executada: Resgate", "5.700,00", "- 300,00", "SIMULADO", saida.protocolo):
        assert trecho in pagina
    assert endereco not in pagina

    # Um segundo envio, ou a tela aberta de novo, só volta para o caso.
    # A second submission, or opening the screen again, just goes back to the case.
    for resposta in (client.get(endereco),
                     client.post(endereco, {"saida": "portabilidade", "ciente": "sim", "referencia": referencia})):
        assert resposta.status_code == 302
        assert resposta.url == pagina_do_caso
    assert Saida.objects.get().tipo == "resgate"


def test_equipe_e_auditor_veem_a_saida_executada(client, duarte):
    escolher_saida(duarte.caio, duarte.p["bruno"], "portabilidade")
    for quem in ("renato", "julia", "marcos"):
        client.force_login(duarte.p[quem])
        pagina = _pagina(client.get(reverse("caso", args=[duarte.caso.codigo])))
        assert "Saída executada: Portabilidade" in pagina
        assert "400 cotas" in pagina
        assert "SIMULADO" in pagina

    client.force_login(duarte.p["marcos"])
    pagina = _pagina(client.get(reverse("trilha_auditoria")))
    assert "Liquidar a saída (simulado)" in pagina
    assert "Portabilidade, com liquidação simulada" in pagina


@pytest.mark.parametrize("quem", ["bruno", "renato", "julia", "marcos", "tiago"])
def test_tela_de_escolha_nao_abre_para_quem_nao_responde_pelo_pedido(client, duarte, quem):
    endereco = reverse("saida_escolher", args=[duarte.caso.codigo, duarte.marina.pk])
    client.force_login(duarte.p[quem])
    assert client.get(endereco).status_code == 404
    assert client.post(endereco, {"saida": "portabilidade", "ciente": "sim"}).status_code == 404
    assert Saida.objects.count() == 0
    negados = RegistroAuditoria.objects.filter(acao=trilha.ACESSO_NEGADO, ator=duarte.p[quem])
    assert negados.count() == 2
    assert negados.first().dados == {"rota": "saida_escolher"}


def test_tela_de_escolha_pede_perfil_a_quem_nao_entrou(client, duarte):
    endereco = reverse("saida_escolher", args=[duarte.caso.codigo, duarte.marina.pk])
    assert client.get(endereco).status_code == 302
    assert Saida.objects.count() == 0


def test_quem_respondeu_sobre_o_falecimento_e_recusado_tambem_pela_tela(client, duarte):
    Confirmacao.objects.create(caso=duarte.caso, pessoa=duarte.p["marina"], confirma=True)
    endereco = reverse("saida_escolher", args=[duarte.caso.codigo, duarte.marina.pk])
    referencia = apresentar(duarte.marina)["referencia"]
    client.force_login(duarte.p["marina"])
    resposta = client.post(endereco, {"saida": "portabilidade", "ciente": "sim", "referencia": referencia})
    assert resposta.status_code == 403
    assert Saida.objects.count() == 0
    assert RegistroAuditoria.objects.filter(acao=trilha.ACESSO_NEGADO, ator=duarte.p["marina"]).count() == 1

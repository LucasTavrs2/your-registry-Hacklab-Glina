"""Testes do beneficiário menor e do recebimento indireto (RF14), com banco.

Os casos do Caio e da Clara em casos/ passam aqui pelo sistema inteiro: o
Caio, menor em Alvor, age pelo representante legal e só tem a portabilidade;
a Clara, em Brisa, precisa do representante local e chega ao prazo de
contestação depois que o assessor faz o cadastro.

Tests of the underage beneficiary and of indirect receipt (RF14), with database.

The cases of Caio and Clara in casos/ go through the whole system here: Caio,
underage in Alvor, acts through the legal representative and only has
portability; Clara, in Brisa, needs the local representative and reaches the
contestation deadline once the advisor registers one.
"""
import json
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest
from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.urls import reverse

from cartorio import estados as e
from cartorio import relogio, trilha
from cartorio.auditoria import verificar
from cartorio.cadastro import criar_versao
from cartorio.confirmacoes import responder
from cartorio.contestacao import contestar, vencer_prazos
from cartorio.demonstracao import reiniciar
from cartorio.models import Caso, Mensagem, Pedido, RegistroAuditoria, RepresentanteDoPedido, Saida, Usuario
from cartorio.parecer import (
    aguarda_representante,
    apresentar,
    pedidos_aguardando_representante,
    quem_recebe,
    registrar_revisao,
    ultimo_parecer,
)
from cartorio.pedidos import CondicaoNaoAtendida, abrir_caso, executar, vinculos
from cartorio.representantes import cadastrar_representante, o_que_falta, pode_cadastrar
from cartorio.saidas import escolher_saida
from cartorio.verificacao import concluir_envio, enviar_documento

DOCUMENTOS_DE_ALVOR = ["atestado_obito", "documento_identidade", "prova_facial"]
DOCUMENTOS_DE_BRISA = DOCUMENTOS_DE_ALVOR + ["comprovante_vinculo"]
CASOS = Path(__file__).resolve().parent.parent / "casos"


def _esperado(arquivo):
    return json.loads((CASOS / arquivo).read_text(encoding="utf-8"))["parecer_esperado"]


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


def _pagina(resposta):
    return resposta.content.decode()


def _liberar(pedido, dias):
    """Adianta o relógio do caso e roda a conferência dos prazos, para o pedido chegar à escolha da saída.

    Moves the case's clock forward and runs the deadline check, so the request reaches the choice of exit.
    """
    Caso.objects.filter(pk=pedido.caso_id).update(dias_adiantados=dias)
    vencer_prazos(pedido.caso)
    liberado = _recarregar(pedido)
    assert liberado.estado == e.AGUARDANDO_ESCOLHA
    return liberado


@pytest.fixture
def mendes(perfis):
    """Caso do Álvaro com as duas confirmações e a Clara com os quatro documentos: o pedido dela para em parecer.

    Álvaro's case with both confirmations and Clara with all four documents: her request stops at the opinion stage.
    """
    caso = abrir_caso(perfis["alvaro"], comunicado_por=perfis["renato"])
    responder(caso, perfis["ivo"], confirma=True)
    responder(caso, perfis["nadia"], confirma=True)
    pedidos = {pedido.beneficiario.nome: pedido for pedido in caso.pedidos.all()}
    clara = _verificar(pedidos["Clara Mendes"], perfis["clara"], DOCUMENTOS_DE_BRISA)
    return SimpleNamespace(
        p=perfis, caso=caso, clara=clara, tiago=pedidos["Tiago Mendes"], sofia=pedidos["Sofia Mendes"])


@pytest.fixture
def clara_aprovada(mendes):
    """A Clara com a revisão da analista aprovada e a Estela cadastrada: o pedido está no prazo de contestação.

    Clara with the analyst's review approved and Estela registered: the request is within the contestation deadline.
    """
    registrar_revisao(mendes.clara, mendes.p["julia"], True, "Documentos de Brisa conferidos")
    mendes.clara = cadastrar_representante(mendes.clara, mendes.p["renato"], mendes.p["estela"])
    return mendes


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
def menor_sem_representante(perfis):
    """Helena indica o Caio com perfil próprio e sem representante legal; ele envia os documentos e para em parecer.

    Helena names Caio with his own profile and no legal representative; he submits the documents and stops at the opinion stage.
    """
    caio = Usuario.objects.create_user(username="caio", first_name="Caio", last_name="Duarte", papel="beneficiario")
    helena = perfis["helena"]
    criar_versao(
        titular=helena, criada_por=helena,
        beneficiarios=[
            {"nome": "Marina Duarte", "pais": "ALV", "data_nascimento": date(1992, 5, 10),
             "percentual": Decimal("60"), "usuario": perfis["marina"]},
            {"nome": "Caio Duarte", "pais": "ALV", "data_nascimento": date(2011, 8, 20),
             "percentual": Decimal("40"), "usuario": caio},
        ],
        pessoas_confianca=[perfis["otavio"], perfis["livia"], perfis["sergio"]],
    )
    caso = abrir_caso(helena, comunicado_por=perfis["renato"])
    responder(caso, perfis["otavio"], confirma=True)
    responder(caso, perfis["livia"], confirma=True)
    pedido = _verificar(caso.pedidos.get(beneficiario__nome="Caio Duarte"), caio, DOCUMENTOS_DE_ALVOR)
    return SimpleNamespace(p=perfis, caso=caso, caio=pedido, perfil_do_caio=caio)


# --- Caio: menor de idade com representante legal no cadastro (casos/04) -------
# --- Caio: underage with a legal representative in the registration (casos/04) --

def test_caso_do_caio_passa_pelo_sistema_inteiro_pelo_representante_legal(duarte):
    bruno = duarte.p["bruno"]
    pedido = _verificar(duarte.caio, bruno, DOCUMENTOS_DE_ALVOR)
    esperado = _esperado("04-caio-com-representante.json")

    assert pedido.estado == e.PRAZO_CONTESTACAO
    resultado = ultimo_parecer(pedido).resultado
    assert resultado["decisao"] == esperado["decisao"] == "aprova"
    assert resultado["exigencias"] == esperado["exigencias"]
    assert resultado["exigencias"]["saidas_permitidas"] == ["portabilidade"]
    assert not aguarda_representante(pedido)
    assert RepresentanteDoPedido.objects.count() == 0

    # Com o prazo vencido, o representante legal escolhe. O resgate não existe para o menor.
    # With the deadline expired, the legal representative chooses. Redemption does not exist for the minor.
    liberado = _liberar(pedido, 31)
    with pytest.raises(CondicaoNaoAtendida):
        escolher_saida(liberado, bruno, "resgate")
    assert Saida.objects.count() == 0
    assert escolher_saida(liberado, bruno, "portabilidade").estado == e.EXECUTADO
    assert Saida.objects.get().tipo == "portabilidade"
    assert verificar().problemas == []


def test_parecer_do_caio_diz_quem_recebe_e_cita_a_regra(duarte):
    pedido = _verificar(duarte.caio, duarte.p["bruno"], DOCUMENTOS_DE_ALVOR)
    assert quem_recebe(pedido) == {
        "texto": "Bruno Duarte, representante legal de Caio Duarte", "regra": "ALV v1.0 item 7",
        "por_representante": True}
    justificativa = ultimo_parecer(pedido).resultado["justificativa"]
    assert any(item["regra"] == "ALV v1.0 item 7" and "representante legal" in item["texto"] for item in justificativa)


def test_adulto_de_alvor_recebe_diretamente(duarte):
    assert quem_recebe(duarte.marina) is None
    pedido = _verificar(duarte.marina, duarte.p["marina"], DOCUMENTOS_DE_ALVOR)
    assert quem_recebe(pedido) == {
        "texto": "Marina Duarte, diretamente", "regra": "ALV v1.0 item 5", "por_representante": False}
    justificativa = ultimo_parecer(pedido).resultado["justificativa"]
    assert {"regra": "ALV v1.0 item 5", "texto": "O recebimento é direto ao beneficiário."} in justificativa


# --- Menor sem representante (casos/03) / Underage with no representative (casos/03) ---

def test_menor_sem_representante_fica_em_parecer_com_a_pendencia_citando_a_regra(menor_sem_representante):
    pedido = menor_sem_representante.caio
    esperado = _esperado("03-caio-sem-representante.json")

    assert pedido.estado == e.EM_PARECER
    resultado = ultimo_parecer(pedido).resultado
    assert resultado["decisao"] == esperado["decisao"] == "pede_documentos"
    assert resultado["pendencias"] == esperado["pendencias"] == [{"tipo": "representante", "regra": "ALV v1.0 item 7"}]
    assert aguarda_representante(pedido)
    assert o_que_falta(pedido) == {"tipo": "legal", "nome": "representante legal", "regra": "ALV v1.0 item 7"}
    tela = apresentar(ultimo_parecer(pedido))
    assert tela["pendencias"] == [{
        "texto": "Falta o representante legal: o beneficiário é menor de idade e não age sozinho. "
                 "Procure o assessor, que faz o cadastro.",
        "regra": "ALV v1.0 item 7"}]


def test_com_o_representante_legal_cadastrado_o_menor_e_aprovado_so_com_portabilidade(menor_sem_representante):
    p = menor_sem_representante.p
    pedido = cadastrar_representante(menor_sem_representante.caio, p["renato"], p["bruno"])

    assert pedido.estado == e.PRAZO_CONTESTACAO
    assert ultimo_parecer(pedido).resultado["exigencias"] == _esperado("04-caio-com-representante.json")["exigencias"]
    assert quem_recebe(pedido)["texto"] == "Bruno Duarte, representante legal de Caio Duarte"
    assert e.RESPONSAVEL in vinculos(pedido, p["bruno"])

    liberado = _liberar(pedido, 31)
    with pytest.raises(CondicaoNaoAtendida):
        escolher_saida(liberado, p["bruno"], "resgate")
    assert escolher_saida(liberado, p["bruno"], "portabilidade").estado == e.EXECUTADO


# --- Clara: recebimento indireto em Brisa (casos/05 a 07) / Clara: indirect receipt in Brisa ---

def test_clara_fica_em_parecer_esperando_a_analista_e_o_representante_local(mendes):
    assert mendes.clara.estado == e.EM_PARECER
    assert ultimo_parecer(mendes.clara).resultado["pendencias"] == [
        {"tipo": "revisao_analista", "regra": "BRI v1.0 item 3"},
        {"tipo": "representante", "regra": "BRI v1.0 item 5"},
    ]
    assert aguarda_representante(mendes.clara)
    assert o_que_falta(mendes.clara) == {"tipo": "local", "nome": "representante local", "regra": "BRI v1.0 item 5"}
    assert pedidos_aguardando_representante() == [mendes.clara]
    assert quem_recebe(mendes.clara) == {
        "texto": "um representante local de Clara Mendes, ainda não cadastrado", "regra": "BRI v1.0 item 5",
        "por_representante": True}


def test_revisao_aprovada_sem_representante_nao_tira_o_pedido_de_em_parecer(mendes):
    pedido = registrar_revisao(mendes.clara, mendes.p["julia"], True, "Documentos de Brisa conferidos")
    assert pedido.estado == e.EM_PARECER
    assert ultimo_parecer(pedido).resultado["pendencias"] == [{"tipo": "representante", "regra": "BRI v1.0 item 5"}]
    assert pedidos_aguardando_representante() == [pedido]


def test_caso_da_clara_passa_pelo_sistema_e_chega_ao_prazo_de_contestacao(clara_aprovada):
    p = clara_aprovada.p
    pedido = clara_aprovada.clara
    esperado = _esperado("06-clara-completo.json")

    assert pedido.estado == e.PRAZO_CONTESTACAO
    parecer = ultimo_parecer(pedido)
    assert parecer.numero == 3
    assert parecer.resultado["decisao"] == esperado["decisao"] == "aprova"
    assert parecer.resultado["regras_aplicadas"] == esperado["regras_aplicadas"]
    assert parecer.resultado["pendencias"] == []
    assert parecer.resultado["exigencias"] == esperado["exigencias"]
    assert parecer.entrada["beneficiario"]["representante_id"] == f"USU-{p['estela'].pk}"
    # O prazo é o de Brisa, o mais longo dos dois países.
    # The deadline is Brisa's, the longer of the two countries.
    assert pedido.contestacao_ate == relogio.hoje(clara_aprovada.caso) + timedelta(days=45)

    registro = RepresentanteDoPedido.objects.get()
    assert (registro.pedido_id, registro.representante, registro.regra, registro.cadastrado_por) == (
        pedido.pk, p["estela"], "BRI v1.0 item 5", p["renato"])
    assert not aguarda_representante(pedido)
    assert pedidos_aguardando_representante() == []
    assert verificar().problemas == []


def test_parecer_da_clara_diz_quem_recebe_e_cita_a_regra(clara_aprovada):
    pedido = clara_aprovada.clara
    assert quem_recebe(pedido) == {
        "texto": "Estela Rocha, representante local de Clara Mendes", "regra": "BRI v1.0 item 5",
        "por_representante": True}
    justificativa = ultimo_parecer(pedido).resultado["justificativa"]
    assert any(item["regra"] == "BRI v1.0 item 5" and "representante local" in item["texto"] for item in justificativa)
    tela = apresentar(ultimo_parecer(pedido))
    assert tela["exigencias"]["quem_recebe"]["texto"] == "Estela Rocha, representante local de Clara Mendes"
    assert tela["exigencias"]["recebimento"] == "indireto, por um representante local"


def test_representante_cadastrado_antes_da_revisao_espera_a_analista(mendes):
    p = mendes.p
    pedido = cadastrar_representante(mendes.clara, p["renato"], p["estela"])
    assert pedido.estado == e.EM_PARECER
    assert ultimo_parecer(pedido).resultado["pendencias"] == [{"tipo": "revisao_analista", "regra": "BRI v1.0 item 3"}]
    assert not aguarda_representante(pedido)

    pedido = registrar_revisao(pedido, p["julia"], True, "Documentos de Brisa conferidos")
    assert pedido.estado == e.PRAZO_CONTESTACAO


def test_analista_reprova_e_o_pedido_e_negado_mesmo_com_representante(mendes):
    p = mendes.p
    pedido = cadastrar_representante(mendes.clara, p["renato"], p["estela"])
    pedido = registrar_revisao(pedido, p["julia"], False, "Comprovante de vínculo não confere")
    assert pedido.estado == e.ENCERRADO
    assert ultimo_parecer(pedido).resultado["decisao"] == _esperado("07-clara-analista-reprovou.json")["decisao"]


def test_cadastro_do_representante_fica_na_trilha_e_o_motor_avalia_em_seguida(mendes):
    p = mendes.p
    registrar_revisao(mendes.clara, p["julia"], True, "Documentos de Brisa conferidos")
    antes = RegistroAuditoria.objects.count()
    cadastrar_representante(mendes.clara, p["renato"], p["estela"])

    novos = list(RegistroAuditoria.objects.order_by("sequencia")[antes:])
    assert [registro.acao for registro in novos] == [trilha.CADASTRAR_REPRESENTANTE, trilha.EMITIR_PARECER, e.PARECER_APROVA]
    cadastro = novos[0]
    assert (cadastro.ator, cadastro.papel, cadastro.pedido_id) == (p["renato"], "assessor", mendes.clara.pk)
    assert (cadastro.estado_anterior, cadastro.estado_novo, cadastro.dados) == (e.EM_PARECER, e.EM_PARECER, {})
    # Quem aprova continua sendo o sistema, pelo motor de regras.
    # The system, through the rules engine, is still the one that approves.
    assert novos[2].ator is None
    assert verificar().problemas == []


def test_representante_recebe_um_aviso_sem_valores(clara_aprovada):
    aviso = Mensagem.objects.get(tipo=Mensagem.Tipo.AVISO_REPRESENTANTE)
    assert aviso.destinatario == clara_aprovada.p["estela"]
    assert aviso.pedido_id == clara_aprovada.clara.pk
    assert aviso.corpo.startswith("Olá, Estela.")
    assert "representante local de Clara Mendes" in aviso.corpo
    assert clara_aprovada.caso.codigo in aviso.corpo
    for escondido in ("%", "cotas", "percentual"):
        assert escondido not in aviso.corpo


# --- Quem cadastra e quando / Who registers and when ----------------------------

@pytest.mark.parametrize("quem", ["clara", "tiago", "estela", "bruno", "ivo", "alvaro", "julia", "marcos"])
def test_so_o_assessor_cadastra_o_representante(mendes, quem):
    antes = RegistroAuditoria.objects.count()
    with pytest.raises(PermissionDenied):
        cadastrar_representante(mendes.clara, mendes.p[quem], mendes.p["estela"])
    assert RepresentanteDoPedido.objects.count() == 0
    assert RegistroAuditoria.objects.count() == antes
    assert _recarregar(mendes.clara).estado == e.EM_PARECER
    assert not pode_cadastrar(mendes.clara, mendes.p[quem])


@pytest.mark.parametrize("quem", ["ivo", "clara", "tiago", "renato", "julia", "alvaro"])
def test_so_perfil_com_papel_de_representante_pode_ser_cadastrado(mendes, quem):
    with pytest.raises(CondicaoNaoAtendida, match="papel de representante"):
        cadastrar_representante(mendes.clara, mendes.p["renato"], mendes.p[quem])
    assert RepresentanteDoPedido.objects.count() == 0
    assert _recarregar(mendes.clara).estado == e.EM_PARECER


def test_cadastro_sem_representante_escolhido_e_recusado(mendes):
    with pytest.raises(CondicaoNaoAtendida):
        cadastrar_representante(mendes.clara, mendes.p["renato"], None)
    assert RepresentanteDoPedido.objects.count() == 0


def test_pedido_sem_essa_pendencia_nao_recebe_representante(mendes):
    p = mendes.p
    # Tiago, adulto em Alvor, é aprovado direto. Sofia ainda nem começou.
    # Tiago, an adult in Alvor, is approved straight away. Sofia has not even started.
    tiago = _verificar(mendes.tiago, p["tiago"], DOCUMENTOS_DE_ALVOR)
    assert tiago.estado == e.PRAZO_CONTESTACAO
    for pedido in (tiago, mendes.sofia):
        assert o_que_falta(pedido) is None
        assert not pode_cadastrar(pedido, p["renato"])
        with pytest.raises(CondicaoNaoAtendida, match="não tem representante pendente"):
            cadastrar_representante(pedido, p["renato"], p["estela"])
    assert RepresentanteDoPedido.objects.count() == 0


def test_cada_pedido_tem_no_maximo_um_representante(mendes):
    p = mendes.p
    cadastrar_representante(mendes.clara, p["renato"], p["estela"])
    with pytest.raises(CondicaoNaoAtendida):
        cadastrar_representante(mendes.clara, p["renato"], p["bruno"])
    assert RepresentanteDoPedido.objects.get().representante == p["estela"]


def test_registro_do_representante_nao_pode_ser_editado_nem_apagado(clara_aprovada):
    registro = RepresentanteDoPedido.objects.get()
    registro.representante = clara_aprovada.p["bruno"]
    with pytest.raises(RuntimeError):
        registro.save()
    with pytest.raises(RuntimeError):
        registro.delete()
    assert RepresentanteDoPedido.objects.get().representante == clara_aprovada.p["estela"]


# --- O representante cadastrado responde pelo pedido / The registered representative answers for the request ---

def test_representante_cadastrado_passa_a_responder_pelo_pedido(mendes):
    p = mendes.p
    assert vinculos(mendes.clara, p["estela"]) == set()

    cadastrar_representante(mendes.clara, p["renato"], p["estela"])
    assert vinculos(mendes.clara, p["estela"]) == {e.BENEFICIARIO, e.RESPONSAVEL}
    assert vinculos(mendes.tiago, p["estela"]) == {e.BENEFICIARIO, e.OUTRO_BENEFICIARIO}
    # A Clara continua respondendo pelo próprio pedido, e quem não foi cadastrado continua sem vínculo.
    # Clara still answers for her own request, and whoever was not registered still has no link.
    assert e.RESPONSAVEL in vinculos(mendes.clara, p["clara"])
    assert vinculos(mendes.clara, p["bruno"]) == set()


def test_representante_local_executa_a_saida_da_clara(clara_aprovada):
    estela = clara_aprovada.p["estela"]
    liberado = _liberar(clara_aprovada.clara, 46)
    executado = escolher_saida(liberado, estela, "portabilidade")
    assert executado.estado == e.EXECUTADO
    assert Saida.objects.get().escolhida_por == estela


def test_a_propria_clara_tambem_escolhe_e_o_adulto_tem_o_resgate(clara_aprovada):
    liberado = _liberar(clara_aprovada.clara, 46)
    assert escolher_saida(liberado, clara_aprovada.p["clara"], "resgate").estado == e.EXECUTADO


def test_outro_beneficiario_contesta_o_pedido_da_clara_mas_a_representante_dela_nao(clara_aprovada):
    p = clara_aprovada.p
    with pytest.raises(PermissionDenied):
        contestar(clara_aprovada.clara, p["estela"], "Tentativa da própria representante")
    assert _recarregar(clara_aprovada.clara).estado == e.PRAZO_CONTESTACAO

    contestado = contestar(clara_aprovada.clara, p["tiago"], "O percentual da Clara está em disputa")
    assert contestado.estado == e.REVISAO_HUMANA


def test_reiniciar_a_demonstracao_apaga_o_representante_cadastrado(clara_aprovada):
    reiniciar()
    assert RepresentanteDoPedido.objects.count() == 0
    assert Usuario.objects.filter(username="estela", papel="representante", demo=True).exists()


# --- Telas / Screens ------------------------------------------------------------

def test_painel_do_assessor_lista_o_pedido_que_aguarda_representante(client, mendes):
    endereco = reverse("representante_cadastrar", args=[mendes.caso.codigo, mendes.clara.pk])
    client.force_login(mendes.p["renato"])
    painel = _pagina(client.get(reverse("painel")))
    assert "Pedidos aguardando representante" in painel
    assert endereco in painel
    assert endereco in _pagina(client.get(reverse("caso", args=[mendes.caso.codigo])))

    for quem in ("julia", "marcos"):
        client.force_login(mendes.p[quem])
        assert "Pedidos aguardando representante" not in _pagina(client.get(reverse("painel")))
        assert endereco not in _pagina(client.get(reverse("caso", args=[mendes.caso.codigo])))


def test_clara_le_o_que_falta_a_regra_e_quem_procurar(client, mendes):
    client.force_login(mendes.p["clara"])
    pagina = _pagina(client.get(reverse("caso", args=[mendes.caso.codigo])))
    assert "Falta o representante local: a regra do país exige recebimento indireto." in pagina
    assert "Procure o assessor, que faz o cadastro." in pagina
    assert "BRI v1.0 item 5" in pagina
    assert reverse("representante_cadastrar", args=[mendes.caso.codigo, mendes.clara.pk]) not in pagina


def test_tela_do_cadastro_mostra_o_tipo_a_regra_e_os_perfis_de_representante(client, mendes):
    client.force_login(mendes.p["renato"])
    resposta = client.get(reverse("representante_cadastrar", args=[mendes.caso.codigo, mendes.clara.pk]))
    assert resposta.status_code == 200
    pagina = _pagina(resposta)
    assert "Cadastrar o representante local de Clara Mendes" in pagina
    assert "BRI v1.0 item 5" in pagina
    assert "Estela Rocha</option>" in pagina
    assert "Bruno Duarte</option>" in pagina
    assert "Ivo Braga</option>" not in pagina


@pytest.mark.parametrize("quem", ["clara", "tiago", "estela", "ivo", "alvaro", "julia", "marcos"])
def test_tela_do_cadastro_e_so_do_assessor(client, mendes, quem):
    client.force_login(mendes.p[quem])
    endereco = reverse("representante_cadastrar", args=[mendes.caso.codigo, mendes.clara.pk])
    assert client.get(endereco).status_code == 403
    dados = {"representante": str(mendes.p["estela"].pk), "ciente": "sim"}
    assert client.post(endereco, dados).status_code == 403
    assert RepresentanteDoPedido.objects.count() == 0


def test_tela_do_cadastro_exige_login(client, mendes):
    endereco = reverse("representante_cadastrar", args=[mendes.caso.codigo, mendes.clara.pk])
    assert client.get(endereco).status_code == 302
    assert RepresentanteDoPedido.objects.count() == 0


def test_tela_do_cadastro_mostra_o_erro_e_nao_grava(client, mendes):
    p = mendes.p
    client.force_login(p["renato"])
    endereco = reverse("representante_cadastrar", args=[mendes.caso.codigo, mendes.clara.pk])
    tentativas = [
        ({"ciente": "sim"}, "Escolha quem vai ser o representante."),
        ({"representante": str(p["ivo"].pk), "ciente": "sim"}, "Escolha quem vai ser o representante."),
        ({"representante": "abc", "ciente": "sim"}, "Escolha quem vai ser o representante."),
        ({"representante": str(p["estela"].pk)}, "Marque a declaração para continuar."),
    ]
    for dados, mensagem in tentativas:
        resposta = client.post(endereco, dados)
        assert resposta.status_code == 200
        assert mensagem in _pagina(resposta)
    assert RepresentanteDoPedido.objects.count() == 0
    assert _recarregar(mendes.clara).estado == e.EM_PARECER


def test_assessor_cadastra_pela_tela_e_o_pedido_sai_de_em_parecer(client, mendes):
    p = mendes.p
    registrar_revisao(mendes.clara, p["julia"], True, "Documentos de Brisa conferidos")
    client.force_login(p["renato"])
    endereco = reverse("representante_cadastrar", args=[mendes.caso.codigo, mendes.clara.pk])
    resposta = client.post(endereco, {"representante": str(p["estela"].pk), "ciente": "sim"})
    assert resposta.status_code == 302
    assert resposta.url == reverse("caso", args=[mendes.caso.codigo])

    assert _recarregar(mendes.clara).estado == e.PRAZO_CONTESTACAO
    assert RepresentanteDoPedido.objects.get().representante == p["estela"]
    # Com o representante cadastrado, a tela não existe mais para este pedido.
    # With the representative registered, the screen no longer exists for this request.
    assert client.get(endereco).status_code == 302
    assert "Pedidos aguardando representante" not in _pagina(client.get(reverse("painel")))


def test_tela_do_cadastro_de_pedido_sem_pendencia_volta_para_o_caso(client, mendes):
    client.force_login(mendes.p["renato"])
    resposta = client.get(reverse("representante_cadastrar", args=[mendes.caso.codigo, mendes.tiago.pk]))
    assert resposta.status_code == 302
    assert resposta.url == reverse("caso", args=[mendes.caso.codigo])


def test_telas_dizem_quem_recebe_e_qual_regra_exige(client, clara_aprovada):
    p = clara_aprovada.p
    endereco = reverse("caso", args=[clara_aprovada.caso.codigo])
    for quem in ("clara", "estela", "renato"):
        client.force_login(p[quem])
        pagina = _pagina(client.get(endereco))
        assert "Quem recebe: Estela Rocha, representante local de Clara Mendes." in pagina
        assert "BRI v1.0 item 5" in pagina
        assert "Representante cadastrado:" in pagina
    # Só a equipe lê quem fez o cadastro.
    # Only the staff read who made the registration.
    assert "por Renato Lima" in pagina
    client.force_login(p["clara"])
    assert "por Renato Lima" not in _pagina(client.get(endereco))


def test_representante_cadastrada_ve_o_aviso_e_chega_ao_pedido(client, clara_aprovada):
    client.force_login(clara_aprovada.p["estela"])
    painel = _pagina(client.get(reverse("painel")))
    assert "Você foi cadastrado como representante em um pedido" in painel
    resposta = client.post(reverse("recebi_aviso"), {"codigo": clara_aprovada.caso.codigo})
    assert resposta.status_code == 302
    assert resposta.url == reverse("caso", args=[clara_aprovada.caso.codigo])
    pagina = _pagina(client.get(resposta.url))
    assert "Clara Mendes" in pagina
    # Ela não vê o cartão do pedido do Tiago.
    # She does not see the card of Tiago's request.
    assert 'id="pedido-%d"' % clara_aprovada.tiago.pk not in pagina


def test_quem_nao_foi_cadastrado_continua_sem_ver_o_caso(client, clara_aprovada):
    client.force_login(clara_aprovada.p["bruno"])
    assert client.get(reverse("caso", args=[clara_aprovada.caso.codigo])).status_code == 404


def test_tela_da_saida_e_saida_executada_dizem_quem_recebe(client, clara_aprovada):
    p = clara_aprovada.p
    liberado = _liberar(clara_aprovada.clara, 46)
    client.force_login(p["clara"])
    tela = _pagina(client.get(reverse("saida_escolher", args=[clara_aprovada.caso.codigo, liberado.pk])))
    assert "Quem recebe: Estela Rocha, representante local de Clara Mendes." in tela
    assert "ficam com o representante, em nome de Clara Mendes." in tela
    assert "BRI v1.0 item 5" in tela

    escolher_saida(liberado, p["clara"], "portabilidade")
    pagina = _pagina(client.get(reverse("caso", args=[clara_aprovada.caso.codigo])))
    assert "Saída executada: Portabilidade" in pagina
    assert "ficam com o representante, em nome do beneficiário." in pagina


def test_tela_da_saida_de_quem_recebe_direto_nao_fala_em_representante(client, duarte):
    pedido = _verificar(duarte.marina, duarte.p["marina"], DOCUMENTOS_DE_ALVOR)
    liberado = _liberar(pedido, 31)
    client.force_login(duarte.p["marina"])
    tela = _pagina(client.get(reverse("saida_escolher", args=[duarte.caso.codigo, liberado.pk])))
    assert "Quem recebe:" not in tela
    assert "que assume a posição do titular" in tela
    pagina = _pagina(client.get(reverse("caso", args=[duarte.caso.codigo])))
    assert "Quem recebe: Marina Duarte, diretamente." in pagina
    assert "ALV v1.0 item 5" in pagina


def test_tela_do_menor_sem_representante_mostra_a_pendencia_e_o_cadastro(client, menor_sem_representante):
    p = menor_sem_representante.p
    pedido = menor_sem_representante.caio
    client.force_login(menor_sem_representante.perfil_do_caio)
    pagina = _pagina(client.get(reverse("caso", args=[menor_sem_representante.caso.codigo])))
    assert "Falta o representante legal: o beneficiário é menor de idade e não age sozinho." in pagina
    assert "ALV v1.0 item 7" in pagina

    client.force_login(p["renato"])
    endereco = reverse("representante_cadastrar", args=[menor_sem_representante.caso.codigo, pedido.pk])
    assert "Cadastrar o representante legal de Caio Duarte" in _pagina(client.get(endereco))
    assert client.post(endereco, {"representante": str(p["bruno"].pk), "ciente": "sim"}).status_code == 302
    assert _recarregar(pedido).estado == e.PRAZO_CONTESTACAO
    pagina = _pagina(client.get(reverse("caso", args=[menor_sem_representante.caso.codigo])))
    assert "Quem recebe: Bruno Duarte, representante legal de Caio Duarte." in pagina


def test_tela_de_entrada_alcanca_a_representante_local(client, perfis):
    pagina = _pagina(client.get(reverse("inicio"), {"papel": "representante"}))
    assert "Entrar como Bruno" in pagina
    assert "Entrar como Estela" in pagina
    assert "Representante local em Brisa" in pagina

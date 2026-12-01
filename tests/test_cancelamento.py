"""Testes da revogação, da prova de vida e do cancelamento do caso (RF12), com banco.

Usam a família Duarte da carga de demonstração: Helena é a titular, Marina
responde pelo próprio pedido e Bruno responde pelo pedido do Caio. Júlia é a
analista.

Tests of the revocation, the proof of life and the cancellation of the case (RF12), with database.

They use the Duarte family from the demo data: Helena is the holder, Marina
answers for her own request and Bruno answers for Caio's request. Júlia is
the analyst.
"""
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest
from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.urls import reverse

from cartorio import estados as e
from cartorio import trilha
from cartorio.auditoria import verificar
from cartorio.cadastro import CadastroInvalido, criar_versao, historico_com_revogacoes, versao_vigente
from cartorio.cancelamento import (
    cancelar_com_prova_de_vida,
    caso_aberto_do_titular,
    pode_cancelar,
    situacao_dos_pedidos,
)
from cartorio.confirmacoes import responder
from cartorio.contestacao import adiantar_relogio, contestar, vencer_prazos
from cartorio.demonstracao import reiniciar
from cartorio.models import (
    Caso,
    Mensagem,
    Pedido,
    ProvaDeVida,
    RegistroAuditoria,
    Saida,
    Usuario,
    VersaoCadastro,
)
from cartorio.pedidos import TAMANHO_MAXIMO_DO_MOTIVO, CondicaoNaoAtendida, abrir_caso, cancelar_caso, executar
from cartorio.saidas import escolher_saida
from cartorio.verificacao import concluir_envio, enviar_documento

DOCUMENTOS_DE_ALVOR = ["atestado_obito", "documento_identidade", "prova_facial"]

MOTIVO_DA_HELENA = "Estou viva. Alguém avisou o assessor por engano."
MOTIVO_DA_JULIA = "A família ligou: a comunicação foi feita por engano."


@pytest.fixture
def perfis(db):
    call_command("criar_demo")
    return {usuario.username: usuario for usuario in Usuario.objects.filter(demo=True)}


@pytest.fixture
def duarte(perfis):
    """Caso da Helena aberto pelo assessor, com os pedidos da Marina e do Caio ainda no começo.

    Helena's case opened by the advisor, with Marina's and Caio's requests still at the start.
    """
    caso = abrir_caso(perfis["helena"], comunicado_por=perfis["renato"])
    pedidos = {pedido.beneficiario.nome: pedido for pedido in caso.pedidos.all()}
    return SimpleNamespace(p=perfis, caso=caso, marina=pedidos["Marina Duarte"], caio=pedidos["Caio Duarte"])


def _estado(pedido):
    return Pedido.objects.get(pk=pedido.pk).estado


def _caso(duarte):
    return Caso.objects.get(pk=duarte.caso.pk)


def _pagina(resposta):
    return resposta.content.decode()


def _da_trilha(acao):
    return RegistroAuditoria.objects.filter(acao=acao)


def _liberar_a_marina(duarte):
    """Leva o pedido da Marina até a espera da escolha da saída: confirmações, documentos, parecer e prazo vencido.

    Takes Marina's request up to waiting for the choice of exit: confirmations, documents, opinion and expired deadline.
    """
    marina = duarte.p["marina"]
    responder(duarte.caso, duarte.p["otavio"], confirma=True)
    responder(duarte.caso, duarte.p["livia"], confirma=True)
    pedido = executar(duarte.marina, e.INICIAR_VERIFICACAO, marina)
    for tipo in DOCUMENTOS_DE_ALVOR:
        enviar_documento(pedido, tipo, marina)
    concluir_envio(pedido, marina)
    Caso.objects.filter(pk=duarte.caso.pk).update(dias_adiantados=31)
    vencer_prazos(duarte.caso)
    pedido = Pedido.objects.get(pk=duarte.marina.pk)
    assert pedido.estado == e.AGUARDANDO_ESCOLHA
    return pedido


def _executar_a_marina(duarte):
    pedido = escolher_saida(_liberar_a_marina(duarte), duarte.p["marina"], "portabilidade")
    assert pedido.estado == e.EXECUTADO
    return pedido


def _so_a_marina(perfis, **extras):
    """Versão nova do cadastro da Helena só com a Marina: a indicação do Caio é revogada.

    New version of Helena's registration with Marina only: Caio's nomination is revoked.
    """
    return criar_versao(
        titular=perfis["helena"],
        criada_por=perfis["helena"],
        beneficiarios=[
            {"nome": "Marina Duarte", "pais": "ALV", "data_nascimento": date(1992, 5, 10),
             "percentual": Decimal("100"), "usuario": perfis["marina"]},
        ],
        pessoas_confianca=[perfis["otavio"], perfis["livia"], perfis["sergio"]],
        **extras,
    )


# --- O titular: prova de vida e cancelamento / The holder: proof of life and cancellation ---

def test_titular_faz_a_prova_de_vida_e_cancela_o_caso(duarte):
    helena = duarte.p["helena"]
    caso = cancelar_com_prova_de_vida(duarte.caso, helena, MOTIVO_DA_HELENA)

    assert caso.cancelado_em is not None
    assert caso.cancelado_por == helena
    assert caso.motivo_cancelamento == MOTIVO_DA_HELENA
    assert _estado(duarte.marina) == e.ENCERRADO
    assert _estado(duarte.caio) == e.ENCERRADO
    prova = ProvaDeVida.objects.get()
    assert (prova.caso_id, prova.titular) == (duarte.caso.pk, helena)


def test_prova_de_vida_fica_na_trilha_antes_do_cancelamento(duarte):
    helena = duarte.p["helena"]
    cancelar_com_prova_de_vida(duarte.caso, helena, MOTIVO_DA_HELENA)

    prova = _da_trilha(trilha.PROVA_DE_VIDA).get()
    assert (prova.ator, prova.papel, prova.caso_id, prova.pedido) == (helena, "titular", duarte.caso.pk, None)
    assert prova.dados == {}
    assert "simulada" in prova.nome_acao
    cancelamentos = list(_da_trilha(e.CANCELAR_CASO))
    assert len(cancelamentos) == 2
    assert all(registro.sequencia > prova.sequencia for registro in cancelamentos)
    assert verificar().problemas == []


def test_o_motivo_nao_entra_na_trilha(duarte):
    cancelar_com_prova_de_vida(duarte.caso, duarte.p["helena"], MOTIVO_DA_HELENA)
    for registro in RegistroAuditoria.objects.all():
        assert MOTIVO_DA_HELENA not in str(registro.dados)


def test_titular_nao_cancela_sem_a_prova_de_vida(duarte):
    # Chamada direta ao núcleo, sem passar pela tela: a recusa vem do servidor.
    # Direct call to the core, bypassing the screen: the refusal comes from the server.
    with pytest.raises(CondicaoNaoAtendida, match="prova de vida"):
        cancelar_caso(duarte.caso, duarte.p["helena"], MOTIVO_DA_HELENA)
    assert _caso(duarte).cancelado_em is None
    assert _estado(duarte.marina) == e.EVENTO_COMUNICADO
    assert Mensagem.objects.filter(tipo=Mensagem.Tipo.CASO_CANCELADO).count() == 0


def test_prova_de_vida_de_outra_pessoa_nao_serve(duarte):
    # Registro gravado por fora, em nome de outro titular: a condição confere de quem é a prova.
    # Record written from outside, in another holder's name: the condition checks whose proof it is.
    ProvaDeVida.objects.create(caso=duarte.caso, titular=duarte.p["alvaro"])
    with pytest.raises(CondicaoNaoAtendida, match="prova de vida"):
        cancelar_caso(duarte.caso, duarte.p["helena"], MOTIVO_DA_HELENA)
    assert _caso(duarte).cancelado_em is None


@pytest.mark.parametrize("motivo", ["", "   ", "x" * (TAMANHO_MAXIMO_DO_MOTIVO + 1)])
def test_cancelamento_recusado_nao_deixa_a_prova_de_vida_gravada(duarte, motivo):
    antes = RegistroAuditoria.objects.count()
    with pytest.raises(CondicaoNaoAtendida):
        cancelar_com_prova_de_vida(duarte.caso, duarte.p["helena"], motivo)
    assert ProvaDeVida.objects.count() == 0
    assert RegistroAuditoria.objects.count() == antes
    assert _caso(duarte).cancelado_em is None
    assert _estado(duarte.marina) == e.EVENTO_COMUNICADO


@pytest.mark.parametrize("quem", ["marina", "bruno", "otavio", "renato", "julia", "marcos", "alvaro"])
def test_so_o_titular_do_caso_faz_a_prova_de_vida(duarte, quem):
    antes = RegistroAuditoria.objects.count()
    with pytest.raises(PermissionDenied):
        cancelar_com_prova_de_vida(duarte.caso, duarte.p[quem], "Tentativa indevida")
    assert ProvaDeVida.objects.count() == 0
    assert RegistroAuditoria.objects.count() == antes
    assert _caso(duarte).cancelado_em is None


# --- A analista / The analyst -------------------------------------------------

def test_analista_cancela_com_motivo_e_sem_prova_de_vida(duarte):
    julia = duarte.p["julia"]
    caso = cancelar_caso(duarte.caso, julia, MOTIVO_DA_JULIA)

    assert caso.cancelado_por == julia
    assert caso.motivo_cancelamento == MOTIVO_DA_JULIA
    assert _estado(duarte.marina) == e.ENCERRADO
    assert _estado(duarte.caio) == e.ENCERRADO
    assert ProvaDeVida.objects.count() == 0
    assert _da_trilha(trilha.PROVA_DE_VIDA).count() == 0
    assert {registro.papel for registro in _da_trilha(e.CANCELAR_CASO)} == {"analista"}
    assert verificar().problemas == []


@pytest.mark.parametrize("motivo", ["", "   ", "x" * (TAMANHO_MAXIMO_DO_MOTIVO + 1)])
def test_analista_precisa_de_um_motivo_valido(duarte, motivo):
    with pytest.raises(CondicaoNaoAtendida, match="motivo"):
        cancelar_caso(duarte.caso, duarte.p["julia"], motivo)
    assert _caso(duarte).cancelado_em is None


@pytest.mark.parametrize("quem", ["marina", "bruno", "otavio", "renato", "marcos", "alvaro"])
def test_outro_papel_nao_cancela_o_caso(duarte, quem):
    # Beneficiário, representante, pessoa de confiança, assessor, auditor e o titular de outro caso.
    # Beneficiary, representative, trusted person, advisor, auditor and the holder of another case.
    antes = RegistroAuditoria.objects.count()
    with pytest.raises(PermissionDenied):
        cancelar_caso(duarte.caso, duarte.p[quem], "Tentativa indevida")
    assert _caso(duarte).cancelado_em is None
    assert _estado(duarte.marina) == e.EVENTO_COMUNICADO
    assert _estado(duarte.caio) == e.EVENTO_COMUNICADO
    assert RegistroAuditoria.objects.count() == antes
    assert Mensagem.objects.filter(tipo=Mensagem.Tipo.CASO_CANCELADO).count() == 0


# --- O que o cancelamento faz com os pedidos / What the cancellation does to the requests ---

@pytest.mark.parametrize("quem", ["helena", "julia"])
def test_cancelamento_encerra_o_que_esta_em_andamento_e_nao_muda_o_executado(duarte, quem):
    _executar_a_marina(duarte)
    saida = Saida.objects.get()
    transicoes = duarte.marina.transicoes.count()

    if quem == "helena":
        cancelar_com_prova_de_vida(duarte.caso, duarte.p["helena"], MOTIVO_DA_HELENA)
    else:
        cancelar_caso(duarte.caso, duarte.p["julia"], MOTIVO_DA_JULIA)

    assert _estado(duarte.marina) == e.EXECUTADO
    assert duarte.marina.transicoes.count() == transicoes
    assert Saida.objects.get().pk == saida.pk
    assert _estado(duarte.caio) == e.ENCERRADO
    assert _da_trilha(e.CANCELAR_CASO).count() == 1
    assert verificar().problemas == []


@pytest.mark.parametrize("quem", ["helena", "julia"])
def test_nada_e_executado_depois_do_cancelamento(duarte, quem):
    # O pedido da Marina já estava liberado, só faltava escolher a saída.
    # Marina's request was already released; only the choice of exit was missing.
    pedido = _liberar_a_marina(duarte)
    if quem == "helena":
        cancelar_com_prova_de_vida(duarte.caso, duarte.p["helena"], MOTIVO_DA_HELENA)
    else:
        cancelar_caso(duarte.caso, duarte.p["julia"], MOTIVO_DA_JULIA)

    for saida in ("portabilidade", "resgate"):
        with pytest.raises(e.TransicaoInvalida):
            escolher_saida(pedido, duarte.p["marina"], saida)
    assert Saida.objects.count() == 0
    assert _da_trilha(trilha.LIQUIDAR_SAIDA).count() == 0
    assert _da_trilha(e.ESCOLHER_SAIDA).count() == 0
    assert _estado(duarte.marina) == e.ENCERRADO


def test_nenhuma_acao_anda_depois_do_cancelamento(duarte):
    cancelar_caso(duarte.caso, duarte.p["julia"], MOTIVO_DA_JULIA)
    depois = RegistroAuditoria.objects.count()

    for acao, _ in e.ACOES:
        if acao in (e.COMUNICAR_EVENTO, e.CANCELAR_CASO):
            continue
        with pytest.raises(e.TransicaoInvalida):
            executar(duarte.caio, acao)
    with pytest.raises(CondicaoNaoAtendida):
        enviar_documento(duarte.marina, "atestado_obito", duarte.p["marina"])
    with pytest.raises(CondicaoNaoAtendida):
        responder(duarte.caso, duarte.p["otavio"], confirma=True)
    with pytest.raises(e.TransicaoInvalida):
        contestar(duarte.marina, duarte.p["bruno"], "Tentativa depois do cancelamento")
    with pytest.raises(CondicaoNaoAtendida):
        adiantar_relogio(duarte.caso, 31, duarte.p["renato"])
    assert vencer_prazos(duarte.caso) == []

    assert RegistroAuditoria.objects.count() == depois
    assert _estado(duarte.marina) == e.ENCERRADO
    assert _estado(duarte.caio) == e.ENCERRADO


def test_caso_cancelado_nao_e_cancelado_de_novo(duarte):
    cancelar_com_prova_de_vida(duarte.caso, duarte.p["helena"], MOTIVO_DA_HELENA)
    with pytest.raises(CondicaoNaoAtendida, match="já foi cancelado"):
        cancelar_com_prova_de_vida(duarte.caso, duarte.p["helena"], "De novo")
    with pytest.raises(CondicaoNaoAtendida, match="já foi cancelado"):
        cancelar_caso(duarte.caso, duarte.p["julia"], "De novo")

    assert ProvaDeVida.objects.count() == 1
    assert _da_trilha(trilha.PROVA_DE_VIDA).count() == 1
    assert _da_trilha(e.CANCELAR_CASO).count() == 2
    assert _caso(duarte).motivo_cancelamento == MOTIVO_DA_HELENA


def test_caso_sem_pedido_em_andamento_nao_tem_o_que_cancelar(duarte):
    Pedido.objects.filter(caso=duarte.caso).update(estado=e.EXECUTADO)
    with pytest.raises(CondicaoNaoAtendida, match="andamento"):
        cancelar_com_prova_de_vida(duarte.caso, duarte.p["helena"], MOTIVO_DA_HELENA)
    with pytest.raises(CondicaoNaoAtendida, match="andamento"):
        cancelar_caso(duarte.caso, duarte.p["julia"], MOTIVO_DA_JULIA)
    assert ProvaDeVida.objects.count() == 0
    assert _caso(duarte).cancelado_em is None


def test_cada_caso_tem_a_propria_prova_de_vida(duarte):
    helena = duarte.p["helena"]
    cancelar_com_prova_de_vida(duarte.caso, helena, MOTIVO_DA_HELENA)
    novo = abrir_caso(helena, comunicado_por=duarte.p["renato"])
    # A prova do caso antigo não vale para o novo.
    # The proof from the old case does not count for the new one.
    with pytest.raises(CondicaoNaoAtendida, match="prova de vida"):
        cancelar_caso(novo, helena, "Outra comunicação errada")
    cancelar_com_prova_de_vida(novo, helena, "Outra comunicação errada")

    assert ProvaDeVida.objects.count() == 2
    assert Caso.objects.filter(cancelado_em__isnull=False).count() == 2


def test_o_que_a_tela_usa_para_mostrar_o_cancelamento(duarte):
    p = duarte.p
    assert caso_aberto_do_titular(p["helena"]).pk == duarte.caso.pk
    assert caso_aberto_do_titular(p["alvaro"]) is None
    assert [pedido.pk for pedido in situacao_dos_pedidos(duarte.caso)["em_andamento"]] == [
        duarte.marina.pk, duarte.caio.pk]
    assert pode_cancelar(duarte.caso, p["helena"]) and pode_cancelar(duarte.caso, p["julia"])
    for quem in ("alvaro", "marina", "bruno", "otavio", "renato", "marcos"):
        assert not pode_cancelar(duarte.caso, p[quem])

    cancelar_caso(duarte.caso, p["julia"], MOTIVO_DA_JULIA)
    cancelado = _caso(duarte)
    assert caso_aberto_do_titular(p["helena"]) is None
    assert not pode_cancelar(cancelado, p["helena"]) and not pode_cancelar(cancelado, p["julia"])
    situacao = situacao_dos_pedidos(cancelado)
    assert (len(situacao["em_andamento"]), len(situacao["encerrados"])) == (0, 2)


# --- Aviso de cancelamento / Cancellation notice -------------------------------

def test_cancelamento_avisa_quem_tinha_pedido_em_andamento(duarte):
    cancelar_com_prova_de_vida(duarte.caso, duarte.p["helena"], MOTIVO_DA_HELENA)

    avisos = Mensagem.objects.filter(caso=duarte.caso, tipo=Mensagem.Tipo.CASO_CANCELADO)
    assert avisos.count() == 2
    da_marina = avisos.get(pedido=duarte.marina)
    assert da_marina.destinatario == duarte.p["marina"]
    assert da_marina.corpo.startswith("Olá, Marina.")
    assert duarte.caso.codigo in da_marina.corpo
    # O aviso do Caio vai para o representante dele.
    # Caio's notice goes to his representative.
    do_caio = avisos.get(pedido=duarte.caio)
    assert do_caio.destinatario == duarte.p["bruno"]
    assert do_caio.corpo.startswith("Olá, Bruno.")
    assert "Caio Duarte, de quem você é representante legal" in do_caio.corpo


@pytest.mark.parametrize("quem", ["helena", "julia"])
def test_aviso_de_cancelamento_nao_expoe_o_motivo_nem_quem_cancelou(duarte, quem):
    if quem == "helena":
        cancelar_com_prova_de_vida(duarte.caso, duarte.p["helena"], MOTIVO_DA_HELENA)
    else:
        cancelar_caso(duarte.caso, duarte.p["julia"], MOTIVO_DA_JULIA)

    for aviso in Mensagem.objects.filter(tipo=Mensagem.Tipo.CASO_CANCELADO):
        texto = (aviso.assunto + " " + aviso.corpo).lower()
        assert MOTIVO_DA_HELENA.lower() not in texto
        assert MOTIVO_DA_JULIA.lower() not in texto
        for palavra in ("prova de vida", "viva", "engano", "analista", "júlia", "%", "cotas"):
            assert palavra not in texto, palavra
        assert "não informa o motivo" in texto


def test_pedido_executado_nao_recebe_aviso_de_cancelamento(duarte):
    _executar_a_marina(duarte)
    cancelar_caso(duarte.caso, duarte.p["julia"], MOTIVO_DA_JULIA)

    avisos = Mensagem.objects.filter(tipo=Mensagem.Tipo.CASO_CANCELADO)
    assert [aviso.pedido_id for aviso in avisos] == [duarte.caio.pk]


def test_cancelamento_recusado_nao_gera_aviso(duarte):
    with pytest.raises(CondicaoNaoAtendida):
        cancelar_caso(duarte.caso, duarte.p["julia"], "")
    assert Mensagem.objects.filter(tipo=Mensagem.Tipo.CASO_CANCELADO).count() == 0


# --- Revogação de indicações / Revocation of nominations -----------------------

def test_revogar_uma_indicacao_exige_o_motivo(perfis):
    for motivo in ("", "   "):
        with pytest.raises(CadastroInvalido) as erro:
            _so_a_marina(perfis, motivo=motivo)
        assert erro.value.erros == ["Informe o motivo da revogação da indicação de Caio Duarte."]
    assert versao_vigente(perfis["helena"]).numero == 2


def test_revogar_com_motivo_cria_versao_nova_e_guarda_a_anterior(perfis):
    versao = _so_a_marina(perfis, motivo="Caio passa a receber por outro instrumento")

    assert versao.numero == 3
    assert versao.motivo == "Caio passa a receber por outro instrumento"
    assert [b.nome for b in versao.beneficiarios.all()] == ["Marina Duarte"]
    anterior = VersaoCadastro.objects.get(titular=perfis["helena"], numero=2)
    assert sorted(b.nome for b in anterior.beneficiarios.all()) == ["Caio Duarte", "Marina Duarte"]
    assert _da_trilha(trilha.ALTERAR_CADASTRO).last().dados == {"versao_cadastro": 3}


def test_mudar_so_o_percentual_nao_e_revogacao_e_dispensa_o_motivo(perfis):
    helena = perfis["helena"]
    versao = criar_versao(
        titular=helena, criada_por=helena,
        beneficiarios=[
            {"nome": "Marina Duarte", "pais": "ALV", "data_nascimento": date(1992, 5, 10),
             "percentual": Decimal("70"), "usuario": perfis["marina"]},
            {"nome": "Caio Duarte", "pais": "ALV", "data_nascimento": date(2011, 8, 20),
             "percentual": Decimal("30"), "representante": perfis["bruno"]},
        ],
        pessoas_confianca=[perfis["otavio"], perfis["livia"], perfis["sergio"]],
    )
    assert (versao.numero, versao.motivo) == (3, "")


def test_motivo_do_cadastro_tem_tamanho_maximo(perfis):
    with pytest.raises(CadastroInvalido) as erro:
        _so_a_marina(perfis, motivo="x" * 201)
    assert erro.value.erros == ["O motivo pode ter até 200 caracteres."]
    assert versao_vigente(perfis["helena"]).numero == 2


def test_historico_diz_quem_teve_a_indicacao_revogada_em_cada_versao(perfis):
    _so_a_marina(perfis, motivo="Revogação da indicação do Caio")
    historico = historico_com_revogacoes(perfis["helena"])
    assert [(linha["versao"].numero, linha["revogadas"]) for linha in historico] == [
        (3, ["Caio Duarte"]), (2, ["Paulo Antunes"]), (1, [])]
    # Cada titular tem o próprio histórico.
    # Each holder has their own history.
    assert [linha["revogadas"] for linha in historico_com_revogacoes(perfis["alvaro"])] == [[]]


# --- Cadastro e caso em andamento / Registration and ongoing case ---------------

def test_alterar_o_cadastro_depois_da_comunicacao_nao_muda_o_caso_em_andamento(duarte):
    beneficiarios = sorted(pedido.beneficiario_id for pedido in duarte.caso.pedidos.all())
    _so_a_marina(duarte.p, motivo="Revogação da indicação do Caio")

    caso = _caso(duarte)
    assert caso.versao.numero == 2
    assert versao_vigente(duarte.p["helena"]).numero == 3
    assert sorted(pedido.beneficiario_id for pedido in caso.pedidos.all()) == beneficiarios
    assert _estado(duarte.caio) == e.EVENTO_COMUNICADO
    # O pedido do Caio segue andando com a versão do caso, mesmo com a indicação revogada depois.
    # Caio's request keeps moving with the case's version, even with the nomination revoked afterwards.
    assert executar(duarte.caio, e.INICIAR_VERIFICACAO, duarte.p["bruno"]).estado == e.EM_VERIFICACAO


def test_caso_aberto_depois_do_cancelamento_usa_o_cadastro_novo(duarte):
    _so_a_marina(duarte.p, motivo="Revogação da indicação do Caio")
    cancelar_com_prova_de_vida(duarte.caso, duarte.p["helena"], MOTIVO_DA_HELENA)

    novo = abrir_caso(duarte.p["helena"], comunicado_por=duarte.p["renato"])
    assert novo.versao.numero == 3
    assert [pedido.beneficiario.nome for pedido in novo.pedidos.all()] == ["Marina Duarte"]
    assert _caso(duarte).versao.numero == 2


# --- Reinício da demonstração / Demo reset --------------------------------------

def test_reiniciar_a_demonstracao_apaga_a_prova_de_vida(duarte):
    cancelar_com_prova_de_vida(duarte.caso, duarte.p["helena"], MOTIVO_DA_HELENA)
    reiniciar()
    assert ProvaDeVida.objects.count() == 0
    assert Mensagem.objects.count() == 0
    assert verificar().problemas == []


# --- Telas do titular / Holder screens -------------------------------------------

def test_painel_do_titular_mostra_o_caso_aberto_em_seu_nome(client, duarte):
    client.force_login(duarte.p["helena"])
    pagina = _pagina(client.get(reverse("painel")))
    assert "Um caso foi aberto em seu nome" in pagina
    assert reverse("prova_de_vida", args=[duarte.caso.codigo]) in pagina

    # Titular sem caso e beneficiária do caso não veem o alerta.
    # A holder with no case and the case's beneficiary do not see the alert.
    for quem in ("alvaro", "marina"):
        client.force_login(duarte.p[quem])
        assert "Um caso foi aberto em seu nome" not in _pagina(client.get(reverse("painel")))


def test_painel_do_titular_deixa_de_mostrar_o_alerta_depois_do_cancelamento(client, duarte):
    cancelar_com_prova_de_vida(duarte.caso, duarte.p["helena"], MOTIVO_DA_HELENA)
    client.force_login(duarte.p["helena"])
    assert "Um caso foi aberto em seu nome" not in _pagina(client.get(reverse("painel")))


def test_pagina_da_prova_de_vida_mostra_o_caso_e_o_que_o_cancelamento_faz(client, duarte):
    client.force_login(duarte.p["helena"])
    resposta = client.get(reverse("prova_de_vida", args=[duarte.caso.codigo]))
    assert resposta.status_code == 200
    pagina = _pagina(resposta)
    assert duarte.caso.codigo in pagina
    assert "Renato" in pagina
    assert "Marina Duarte" in pagina and "Caio Duarte" in pagina
    assert "Prova de vida e cancelamento" in pagina
    assert "Simulado" in pagina
    assert "O aviso não traz o motivo" in pagina


@pytest.mark.parametrize("quem", ["alvaro", "marina", "bruno", "otavio", "renato", "julia", "marcos"])
def test_pagina_da_prova_de_vida_e_so_do_titular_do_caso(client, duarte, quem):
    client.force_login(duarte.p[quem])
    endereco = reverse("prova_de_vida", args=[duarte.caso.codigo])
    assert client.get(endereco).status_code == 404
    assert client.post(endereco, {"prova": "sim", "motivo": "Tentativa"}).status_code == 404

    assert _caso(duarte).cancelado_em is None
    assert ProvaDeVida.objects.count() == 0
    negados = _da_trilha(trilha.ACESSO_NEGADO)
    assert negados.count() == 2
    assert {(registro.ator, registro.caso_id, registro.dados["rota"]) for registro in negados} == {
        (duarte.p[quem], duarte.caso.pk, "prova_de_vida")}


def test_pagina_da_prova_de_vida_exige_login(client, duarte):
    assert client.get(reverse("prova_de_vida", args=[duarte.caso.codigo])).status_code == 302


def test_titular_precisa_marcar_a_prova_de_vida(client, duarte):
    client.force_login(duarte.p["helena"])
    resposta = client.post(reverse("prova_de_vida", args=[duarte.caso.codigo]), {"motivo": MOTIVO_DA_HELENA})
    assert resposta.status_code == 200
    pagina = _pagina(resposta)
    assert "Marque a prova de vida para continuar." in pagina
    # O motivo digitado volta no formulário.
    # The typed reason comes back in the form.
    assert "Alguém avisou o assessor por engano." in pagina
    assert _caso(duarte).cancelado_em is None
    assert ProvaDeVida.objects.count() == 0


def test_titular_precisa_informar_o_motivo_na_tela(client, duarte):
    client.force_login(duarte.p["helena"])
    resposta = client.post(reverse("prova_de_vida", args=[duarte.caso.codigo]), {"prova": "sim", "motivo": "  "})
    assert resposta.status_code == 200
    assert "Informe o motivo do cancelamento." in _pagina(resposta)
    assert _caso(duarte).cancelado_em is None
    assert ProvaDeVida.objects.count() == 0


def test_titular_cancela_pela_tela_e_ve_o_caso_cancelado(client, duarte):
    client.force_login(duarte.p["helena"])
    endereco = reverse("prova_de_vida", args=[duarte.caso.codigo])
    resposta = client.post(endereco, {"prova": "sim", "motivo": MOTIVO_DA_HELENA})
    assert resposta.status_code == 302
    assert resposta.url == endereco

    caso = _caso(duarte)
    assert caso.cancelado_por == duarte.p["helena"]
    assert ProvaDeVida.objects.filter(caso=caso).count() == 1
    pagina = _pagina(client.get(endereco))
    assert "O caso foi cancelado" in pagina
    assert "por você" in pagina
    assert "Alguém avisou o assessor por engano." in pagina
    assert "Simulada" in pagina
    assert "Prova de vida e cancelamento" not in pagina


def test_dois_cliques_no_cancelamento_nao_repetem_nada(client, duarte):
    client.force_login(duarte.p["helena"])
    endereco = reverse("prova_de_vida", args=[duarte.caso.codigo])
    dados = {"prova": "sim", "motivo": MOTIVO_DA_HELENA}
    assert client.post(endereco, dados).status_code == 302
    registros = RegistroAuditoria.objects.count()

    resposta = client.post(endereco, {"prova": "sim", "motivo": "Segundo clique"})
    assert resposta.status_code == 200
    assert "O caso foi cancelado" in _pagina(resposta)
    assert RegistroAuditoria.objects.count() == registros
    assert _caso(duarte).motivo_cancelamento == MOTIVO_DA_HELENA
    assert Mensagem.objects.filter(tipo=Mensagem.Tipo.CASO_CANCELADO).count() == 2


def test_titular_ve_que_a_equipe_cancelou_mas_nao_le_o_motivo_da_analista(client, duarte):
    cancelar_caso(duarte.caso, duarte.p["julia"], MOTIVO_DA_JULIA)
    client.force_login(duarte.p["helena"])
    pagina = _pagina(client.get(reverse("prova_de_vida", args=[duarte.caso.codigo])))
    assert "pela equipe da estrutura" in pagina
    assert "A família ligou" not in pagina
    assert "Prova de vida e cancelamento" not in pagina


def test_titular_com_tudo_executado_nao_ve_o_formulario(client, duarte):
    Pedido.objects.filter(caso=duarte.caso).update(estado=e.EXECUTADO)
    client.force_login(duarte.p["helena"])
    pagina = _pagina(client.get(reverse("prova_de_vida", args=[duarte.caso.codigo])))
    assert "Não há pedido em andamento neste caso" in pagina
    assert "Prova de vida e cancelamento" not in pagina
    assert "Ver o caso" in _pagina(client.get(reverse("painel")))


# --- Telas da analista / Analyst screens -------------------------------------------

def test_so_a_analista_ve_o_botao_de_cancelar_na_pagina_do_caso(client, duarte):
    endereco = reverse("caso_cancelar", args=[duarte.caso.codigo])
    client.force_login(duarte.p["julia"])
    assert endereco in _pagina(client.get(reverse("caso", args=[duarte.caso.codigo])))
    for quem in ("renato", "marcos", "marina"):
        client.force_login(duarte.p[quem])
        assert endereco not in _pagina(client.get(reverse("caso", args=[duarte.caso.codigo])))


def test_caso_cancelado_nao_mostra_mais_o_botao_de_cancelar(client, duarte):
    cancelar_caso(duarte.caso, duarte.p["julia"], MOTIVO_DA_JULIA)
    client.force_login(duarte.p["julia"])
    pagina = _pagina(client.get(reverse("caso", args=[duarte.caso.codigo])))
    assert reverse("caso_cancelar", args=[duarte.caso.codigo]) not in pagina
    # Abrir a tela direto leva de volta ao caso.
    # Opening the screen directly leads back to the case.
    resposta = client.get(reverse("caso_cancelar", args=[duarte.caso.codigo]))
    assert resposta.status_code == 302
    assert resposta.url == reverse("caso", args=[duarte.caso.codigo])


def test_tela_de_cancelar_mostra_o_que_acontece_com_cada_pedido(client, duarte):
    _executar_a_marina(duarte)
    client.force_login(duarte.p["julia"])
    resposta = client.get(reverse("caso_cancelar", args=[duarte.caso.codigo]))
    assert resposta.status_code == 200
    pagina = _pagina(resposta)
    assert "O que acontece ao cancelar" in pagina
    assert "já foi executado e não muda com o cancelamento" in pagina
    assert "Caio Duarte" in pagina


@pytest.mark.parametrize("quem, esperado", [
    ("marina", 403), ("bruno", 403), ("otavio", 403), ("renato", 403), ("marcos", 403), ("alvaro", 404),
])
def test_tela_de_cancelar_recusa_os_outros_papeis(client, duarte, quem, esperado):
    client.force_login(duarte.p[quem])
    endereco = reverse("caso_cancelar", args=[duarte.caso.codigo])
    assert client.get(endereco).status_code == esperado
    assert client.post(endereco, {"ciente": "sim", "motivo": "Tentativa"}).status_code == esperado

    assert _caso(duarte).cancelado_em is None
    assert _estado(duarte.marina) == e.EVENTO_COMUNICADO
    assert _da_trilha(trilha.ACESSO_NEGADO).count() == 2
    assert {registro.dados["rota"] for registro in _da_trilha(trilha.ACESSO_NEGADO)} == {"caso_cancelar"}


def test_titular_que_abre_a_tela_da_analista_vai_para_a_prova_de_vida(client, duarte):
    client.force_login(duarte.p["helena"])
    endereco = reverse("caso_cancelar", args=[duarte.caso.codigo])
    for resposta in (client.get(endereco), client.post(endereco, {"ciente": "sim", "motivo": "Sem prova"})):
        assert resposta.status_code == 302
        assert resposta.url == reverse("prova_de_vida", args=[duarte.caso.codigo])
    assert _caso(duarte).cancelado_em is None


def test_analista_precisa_marcar_a_declaracao_e_informar_o_motivo(client, duarte):
    client.force_login(duarte.p["julia"])
    endereco = reverse("caso_cancelar", args=[duarte.caso.codigo])

    sem_declaracao = client.post(endereco, {"motivo": MOTIVO_DA_JULIA})
    assert sem_declaracao.status_code == 200
    assert "Marque a declaração para continuar." in _pagina(sem_declaracao)
    sem_motivo = client.post(endereco, {"ciente": "sim", "motivo": " "})
    assert sem_motivo.status_code == 200
    assert "Informe o motivo do cancelamento." in _pagina(sem_motivo)
    assert _caso(duarte).cancelado_em is None


def test_analista_cancela_pela_tela(client, duarte):
    client.force_login(duarte.p["julia"])
    resposta = client.post(reverse("caso_cancelar", args=[duarte.caso.codigo]),
                           {"ciente": "sim", "motivo": MOTIVO_DA_JULIA})
    assert resposta.status_code == 302
    assert resposta.url == reverse("caso", args=[duarte.caso.codigo])

    caso = _caso(duarte)
    assert (caso.cancelado_por, caso.motivo_cancelamento) == (duarte.p["julia"], MOTIVO_DA_JULIA)
    assert _estado(duarte.marina) == e.ENCERRADO
    assert _estado(duarte.caio) == e.ENCERRADO


# --- O que cada um lê depois do cancelamento / What each one reads after the cancellation ---

def test_equipe_ve_quem_cancelou_o_motivo_e_a_prova_de_vida(client, duarte):
    cancelar_com_prova_de_vida(duarte.caso, duarte.p["helena"], MOTIVO_DA_HELENA)
    for quem in ("renato", "julia", "marcos"):
        client.force_login(duarte.p[quem])
        pagina = _pagina(client.get(reverse("caso", args=[duarte.caso.codigo])))
        assert "Alguém avisou o assessor por engano." in pagina
        assert "por Helena Duarte (Titular)" in pagina
        assert "Prova de vida" in pagina
        assert "Simulada" in pagina


@pytest.mark.parametrize("quem", ["helena", "julia"])
def test_beneficiario_ve_o_caso_cancelado_sem_o_motivo_e_sem_quem_cancelou(client, duarte, quem):
    if quem == "helena":
        cancelar_com_prova_de_vida(duarte.caso, duarte.p["helena"], MOTIVO_DA_HELENA)
    else:
        cancelar_caso(duarte.caso, duarte.p["julia"], MOTIVO_DA_JULIA)

    for responsavel in ("marina", "bruno"):
        client.force_login(duarte.p[responsavel])
        pagina = _pagina(client.get(reverse("caso", args=[duarte.caso.codigo])))
        assert "foi cancelado em" in pagina
        assert "Esta página não informa o motivo do cancelamento" in pagina
        assert "Nada foi liberado por ele" in pagina
        assert "Não informado" in pagina
        for escondido in ("Alguém avisou o assessor", "A família ligou", "Prova de vida", "Simulada",
                          "(Titular)", "Júlia", "Sentimos muito"):
            assert escondido not in pagina, escondido
        assert "Começar a prova de identidade" not in pagina


def test_beneficiario_ve_o_aviso_de_cancelamento_no_painel(client, duarte):
    cancelar_com_prova_de_vida(duarte.caso, duarte.p["helena"], MOTIVO_DA_HELENA)
    client.force_login(duarte.p["marina"])
    pagina = _pagina(client.get(reverse("painel")))
    assert "O caso foi cancelado e o pedido foi encerrado" in pagina
    assert "Alguém avisou o assessor" not in pagina


def test_equipe_ve_o_aviso_de_cancelamento_na_caixa_de_saida(client, duarte):
    cancelar_caso(duarte.caso, duarte.p["julia"], MOTIVO_DA_JULIA)
    client.force_login(duarte.p["renato"])
    pagina = _pagina(client.get(reverse("caixa_saida")))
    assert pagina.count("O caso foi cancelado e o pedido foi encerrado") == 2
    assert "A família ligou" not in pagina


def test_auditor_ve_a_prova_de_vida_e_o_cancelamento_na_trilha(client, duarte):
    cancelar_com_prova_de_vida(duarte.caso, duarte.p["helena"], MOTIVO_DA_HELENA)
    client.force_login(duarte.p["marcos"])
    pagina = _pagina(client.get(reverse("trilha_auditoria")))
    assert "Fazer a prova de vida (simulada)" in pagina
    assert "Cancelar o caso" in pagina
    assert "Trilha íntegra" in pagina
    assert "Alguém avisou o assessor" not in pagina


# --- Telas do cadastro / Registration screens ----------------------------------------

def test_cadastro_mostra_o_link_de_revogar_e_as_revogacoes_do_historico(client, perfis):
    client.force_login(perfis["helena"])
    pagina = _pagina(client.get(reverse("cadastro")))
    caio = versao_vigente(perfis["helena"]).beneficiarios.get(nome="Caio Duarte")
    assert f"{reverse('cadastro_editar')}?revogar={caio.pk}" in pagina
    assert "Revogar a indicação de Caio Duarte" in pagina
    assert "Indicação revogada: Paulo Antunes" in pagina


def test_versao_antiga_nao_tem_link_de_revogar_e_diz_o_que_foi_revogado(client, perfis):
    client.force_login(perfis["helena"])
    antiga = _pagina(client.get(reverse("cadastro_versao", args=[1])))
    assert "Revogar a indicação" not in antiga
    assert "Indicação revogada nesta versão" not in antiga
    vigente = _pagina(client.get(reverse("cadastro_versao", args=[2])))
    assert "Indicação revogada nesta versão:</strong> Paulo Antunes" in vigente


def test_link_de_revogar_abre_o_formulario_sem_a_linha_da_pessoa(client, perfis):
    client.force_login(perfis["helena"])
    caio = versao_vigente(perfis["helena"]).beneficiarios.get(nome="Caio Duarte")
    pagina = _pagina(client.get(reverse("cadastro_editar"), {"revogar": caio.pk}))
    assert "Você está revogando a indicação de Caio Duarte." in pagina
    assert 'value="Marina Duarte"' in pagina
    assert 'value="Caio Duarte"' not in pagina
    # Sem o link, o formulário abre com todos.
    # Without the link, the form opens with everyone.
    assert 'value="Caio Duarte"' in _pagina(client.get(reverse("cadastro_editar")))


def test_link_de_revogar_ignora_beneficiario_de_outro_titular(client, perfis):
    client.force_login(perfis["helena"])
    clara = versao_vigente(perfis["alvaro"]).beneficiarios.get(nome="Clara Mendes")
    for valor in (clara.pk, "abc", "999999"):
        pagina = _pagina(client.get(reverse("cadastro_editar"), {"revogar": valor}))
        assert "Você está revogando" not in pagina
        assert 'value="Caio Duarte"' in pagina
        # O nome da Clara aparece na lista de perfis de acesso, como o de todo beneficiário.
        # O que não pode acontecer é ela entrar como linha do formulário da Helena.
        # Clara's name shows in the list of access profiles, like every beneficiary's.
        # What must not happen is her becoming a row in Helena's form.
        assert 'value="Clara Mendes"' not in pagina


def _formulario_so_com_a_marina(perfis, motivo):
    return {
        "nome_0": "Marina Duarte", "pais_0": "ALV", "nascimento_0": "1992-05-10",
        "percentual_0": "100", "usuario_0": str(perfis["marina"].pk),
        "confianca_0": str(perfis["otavio"].pk),
        "confianca_1": str(perfis["livia"].pk),
        "confianca_2": str(perfis["sergio"].pk),
        "motivo": motivo,
    }


def test_formulario_que_retira_um_beneficiario_sem_motivo_nao_grava(client, perfis):
    client.force_login(perfis["helena"])
    resposta = client.post(reverse("cadastro_editar"), _formulario_so_com_a_marina(perfis, ""))
    assert resposta.status_code == 200
    assert "Informe o motivo da revogação da indicação de Caio Duarte." in _pagina(resposta)
    assert versao_vigente(perfis["helena"]).numero == 2


def test_formulario_que_retira_um_beneficiario_com_motivo_grava_a_revogacao(client, perfis):
    client.force_login(perfis["helena"])
    resposta = client.post(reverse("cadastro_editar"),
                           _formulario_so_com_a_marina(perfis, "Caio recebe por outro instrumento"))
    assert resposta.status_code == 302
    assert versao_vigente(perfis["helena"]).numero == 3
    pagina = _pagina(client.get(reverse("cadastro")))
    assert "Versão vigente: 3" in pagina
    assert "Indicação revogada: Caio Duarte" in pagina
    assert "Caio recebe por outro instrumento" in pagina


def test_cadastro_avisa_que_a_alteracao_nao_muda_o_caso_aberto(client, duarte):
    client.force_login(duarte.p["helena"])
    for rota in ("cadastro", "cadastro_editar"):
        pagina = _pagina(client.get(reverse(rota)))
        assert "Há um caso aberto em seu nome." in pagina
        assert "Alterar o cadastro não muda esse caso" in pagina
        assert reverse("prova_de_vida", args=[duarte.caso.codigo]) in pagina
    client.force_login(duarte.p["alvaro"])
    assert "Há um caso aberto em seu nome." not in _pagina(client.get(reverse("cadastro")))


def test_equipe_ve_que_o_cadastro_mudou_depois_da_comunicacao(client, duarte):
    client.force_login(duarte.p["julia"])
    endereco = reverse("caso", args=[duarte.caso.codigo])
    assert "O titular alterou o cadastro depois" not in _pagina(client.get(endereco))

    _so_a_marina(duarte.p, motivo="Revogação da indicação do Caio")
    pagina = _pagina(client.get(endereco))
    assert "O titular alterou o cadastro depois" in pagina
    assert "O caso continua com a versão 2" in pagina
    # Os dois pedidos continuam na página do caso.
    # Both requests remain on the case page.
    assert "Marina Duarte" in pagina and "Caio Duarte" in pagina

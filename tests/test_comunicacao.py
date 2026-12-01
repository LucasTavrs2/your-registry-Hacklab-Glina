"""Testes da comunicação do evento e da caixa de saída simulada (RF2).

Tests of the event report and the simulated outbox (RF2).
"""
import re
from datetime import date
from decimal import Decimal

import pytest
from django.core.management import call_command
from django.urls import reverse

from cartorio import estados as e
from cartorio.cadastro import criar_versao
from cartorio.models import Caso, Mensagem, Pedido, Usuario
from cartorio.pedidos import abrir_caso, localizar_titular, titulares_sem_caso_aberto


@pytest.fixture
def perfis(db):
    call_command("criar_demo")
    return {usuario.username: usuario for usuario in Usuario.objects.filter(demo=True)}


@pytest.fixture
def caso(perfis):
    """Caso da Helena aberto pelo assessor.

    Helena's case opened by the advisor.
    """
    return abrir_caso(perfis["helena"], comunicado_por=perfis["renato"], relato="Aviso da família por telefone")


def _pedido_de(caso, nome):
    return caso.pedidos.get(beneficiario__nome=nome)


def _pagina(resposta):
    return resposta.content.decode()


# --- Caso e código / Case and code -------------------------------------------

def test_codigo_do_caso_e_sorteado_e_sem_letras_ambiguas(caso):
    assert re.fullmatch(r"CASO-[A-HJ-NP-Z2-9]{6}", caso.codigo)


def test_dois_casos_tem_codigos_diferentes(perfis, caso):
    outro = abrir_caso(perfis["alvaro"], comunicado_por=perfis["renato"])
    assert outro.codigo != caso.codigo


def test_caso_guarda_o_relato_de_quem_comunicou(caso):
    assert Caso.objects.get(pk=caso.pk).relato == "Aviso da família por telefone"


# --- Caixa de saída / Outbox -------------------------------------------------

def test_comunicar_grava_um_aviso_por_pedido(perfis, caso):
    assert Mensagem.objects.filter(caso=caso, tipo=Mensagem.Tipo.AVISO_BENEFICIARIO).count() == 2

    da_marina = Mensagem.objects.get(pedido=_pedido_de(caso, "Marina Duarte"))
    assert da_marina.destinatario == perfis["marina"]
    assert da_marina.nome_destinatario == "Marina Duarte"
    assert da_marina.corpo.startswith("Olá, Marina.")
    assert caso.codigo in da_marina.corpo
    assert "Helena Duarte" in da_marina.corpo


def test_aviso_do_menor_vai_para_o_representante(perfis, caso):
    do_caio = Mensagem.objects.get(pedido=_pedido_de(caso, "Caio Duarte"))
    assert do_caio.destinatario == perfis["bruno"]
    assert do_caio.corpo.startswith("Olá, Bruno.")
    assert "Caio Duarte, de quem você é representante legal" in do_caio.corpo


def test_aviso_nao_revela_valores_nem_percentuais(caso):
    for mensagem in Mensagem.objects.filter(caso=caso):
        assert "%" not in mensagem.corpo
        assert "cota" not in mensagem.corpo.lower()
        assert "1000" not in mensagem.corpo


def test_beneficiario_sem_perfil_fica_sem_destinatario(perfis):
    # Volta a valer um beneficiário que não tem perfil de acesso nem representante.
    # A beneficiary with no access profile and no representative is in force again.
    criar_versao(
        titular=perfis["helena"],
        criada_por=perfis["helena"],
        beneficiarios=[
            {"nome": "Paulo Antunes", "pais": "ALV", "data_nascimento": date(1976, 1, 12),
             "percentual": Decimal("100")},
        ],
        pessoas_confianca=[perfis["otavio"], perfis["livia"], perfis["sergio"]],
        motivo="Revogação das indicações dos filhos",
    )
    caso = abrir_caso(perfis["helena"], comunicado_por=perfis["renato"])
    mensagem = Mensagem.objects.get(caso=caso, tipo=Mensagem.Tipo.AVISO_BENEFICIARIO)
    assert mensagem.destinatario is None
    assert mensagem.nome_destinatario == "Paulo Antunes"
    assert mensagem.corpo.startswith("Olá, Paulo.")


def test_mensagem_nao_pode_ser_editada_nem_apagada(caso):
    mensagem = Mensagem.objects.filter(caso=caso).first()
    mensagem.corpo = "Outro texto"
    with pytest.raises(RuntimeError):
        mensagem.save()
    with pytest.raises(RuntimeError):
        mensagem.delete()


def test_se_a_abertura_falha_nenhuma_mensagem_e_gravada(perfis, caso):
    total = Mensagem.objects.count()
    with pytest.raises(Exception):
        abrir_caso(perfis["helena"], comunicado_por=perfis["renato"])
    assert Mensagem.objects.count() == total


# --- Quem pode comunicar / Who can report ------------------------------------

def test_lista_do_assessor_tira_quem_ja_tem_caso_aberto(perfis, caso):
    assert list(titulares_sem_caso_aberto()) == [perfis["alvaro"]]


def test_localizar_titular_ignora_acentos_e_maiusculas(perfis):
    assert localizar_titular("  alvaro   MENDES ", perfis["clara"]) == perfis["alvaro"]
    assert localizar_titular("Helena Duarte", perfis["bruno"]) == perfis["helena"]


def test_localizar_titular_so_acha_quem_indicou_a_pessoa(perfis):
    # Marina não foi indicada pelo Álvaro: o resultado é o mesmo de um nome que não existe.
    # Marina was not named by Álvaro: the result is the same as for a name that does not exist.
    assert localizar_titular("Álvaro Mendes", perfis["marina"]) is None
    assert localizar_titular("Fulano de Tal", perfis["marina"]) is None
    assert localizar_titular("", perfis["marina"]) is None


# --- Tela de comunicação / Report screen -------------------------------------

def test_assessor_escolhe_o_titular_em_uma_lista(client, perfis):
    client.force_login(perfis["renato"])
    pagina = _pagina(client.get(reverse("comunicar_evento")))
    assert "Helena Duarte" in pagina
    assert "Álvaro Mendes" in pagina


def test_assessor_comunica_e_vai_para_a_pagina_do_caso(client, perfis):
    client.force_login(perfis["renato"])
    resposta = client.post(reverse("comunicar_evento"), {
        "titular": str(perfis["helena"].pk), "relato": "Ligação da família", "ciente": "sim"})

    caso = Caso.objects.get(titular=perfis["helena"])
    assert resposta.status_code == 302
    assert resposta.url == reverse("caso", args=[caso.codigo])
    assert caso.comunicado_por == perfis["renato"]
    assert caso.relato == "Ligação da família"
    assert caso.pedidos.count() == 2


def test_sem_marcar_a_declaracao_nao_abre_o_caso(client, perfis):
    client.force_login(perfis["renato"])
    resposta = client.post(reverse("comunicar_evento"), {"titular": str(perfis["helena"].pk)})
    assert resposta.status_code == 200
    assert "Marque a declaração" in _pagina(resposta)
    assert Caso.objects.count() == 0


def test_beneficiario_nao_ve_lista_de_titulares(client, perfis):
    client.force_login(perfis["marina"])
    pagina = _pagina(client.get(reverse("comunicar_evento")))
    assert "Nome completo de quem faleceu" in pagina
    assert "Helena" not in pagina
    assert "Álvaro" not in pagina


def test_beneficiario_comunica_digitando_o_nome(client, perfis):
    client.force_login(perfis["marina"])
    resposta = client.post(reverse("comunicar_evento"), {"nome": "helena duarte", "ciente": "sim"})
    caso = Caso.objects.get(titular=perfis["helena"])
    assert resposta.status_code == 302
    assert caso.comunicado_por == perfis["marina"]


def test_nome_de_outro_titular_recebe_a_mesma_recusa_de_nome_inexistente(client, perfis):
    client.force_login(perfis["marina"])
    de_outro = _pagina(client.post(reverse("comunicar_evento"), {"nome": "Álvaro Mendes", "ciente": "sim"}))
    inexistente = _pagina(client.post(reverse("comunicar_evento"), {"nome": "Fulano de Tal", "ciente": "sim"}))
    assert "Não encontramos um cadastro" in de_outro
    assert "Não encontramos um cadastro" in inexistente
    assert Caso.objects.count() == 0


@pytest.mark.parametrize("quem", ["helena", "otavio", "julia", "marcos"])
def test_tela_de_comunicacao_e_so_para_assessor_beneficiario_e_representante(client, perfis, quem):
    client.force_login(perfis[quem])
    assert client.get(reverse("comunicar_evento")).status_code == 403


# --- Painel e "Recebi um aviso" / Dashboard and notice page ------------------

def test_painel_nao_mostra_aviso_antes_do_evento(client, perfis):
    client.force_login(perfis["marina"])
    pagina = _pagina(client.get(reverse("painel")))
    assert "Avisos que você recebeu" not in pagina
    assert "Helena" not in pagina


def test_painel_mostra_o_aviso_depois_do_evento(client, perfis, caso):
    client.force_login(perfis["marina"])
    pagina = _pagina(client.get(reverse("painel")))
    assert "Avisos que você recebeu" in pagina
    assert "SIMULADO" in pagina
    assert caso.codigo in pagina
    # O aviso do Caio foi para o Bruno, e não aparece para a Marina.
    # Caio's notice went to Bruno, and is not shown to Marina.
    assert "representante legal" not in pagina


def test_pagina_recebi_um_aviso_abre_sem_login(client, perfis):
    resposta = client.get(reverse("recebi_aviso"))
    assert resposta.status_code == 200
    assert "O que nunca pedimos" in _pagina(resposta)


def test_codigo_sem_login_pede_para_escolher_um_perfil(client, perfis, caso):
    resposta = client.post(reverse("recebi_aviso"), {"codigo": caso.codigo})
    assert resposta.status_code == 200
    assert "entre com o seu perfil" in _pagina(resposta)


def test_codigo_certo_leva_ao_caso_mesmo_em_minusculas(client, perfis, caso):
    client.force_login(perfis["marina"])
    resposta = client.post(reverse("recebi_aviso"), {"codigo": f"  {caso.codigo.lower()} "})
    assert resposta.status_code == 302
    assert resposta.url == reverse("caso", args=[caso.codigo])


def test_link_do_aviso_leva_ao_caso(client, perfis, caso):
    client.force_login(perfis["bruno"])
    resposta = client.get(reverse("recebi_aviso"), {"codigo": caso.codigo})
    assert resposta.status_code == 302
    assert resposta.url == reverse("caso", args=[caso.codigo])


def test_codigo_de_outro_caso_recebe_a_mesma_recusa_de_codigo_errado(client, perfis, caso):
    # Tiago não é beneficiário da Helena: saber o código não dá acesso.
    # Tiago is not Helena's beneficiary: knowing the code grants no access.
    client.force_login(perfis["tiago"])
    de_outro = _pagina(client.post(reverse("recebi_aviso"), {"codigo": caso.codigo}))
    errado = _pagina(client.post(reverse("recebi_aviso"), {"codigo": "CASO-AAAAAA"}))
    assert "Não encontramos um aviso com este código" in de_outro
    assert "Não encontramos um aviso com este código" in errado


# --- Página do caso / Case page ----------------------------------------------

def test_beneficiario_ve_so_o_proprio_pedido(client, perfis, caso):
    client.force_login(perfis["marina"])
    pagina = _pagina(client.get(reverse("caso", args=[caso.codigo])))
    assert "Seu pedido" in pagina
    assert "Marina Duarte" in pagina
    assert "Caio" not in pagina
    assert "Começar a prova de identidade" in pagina
    # Antes da prova de identidade, a página não mostra percentual nem instruções do titular.
    # Before the identity check, the page shows no percentage or holder instructions.
    assert "60%" not in pagina
    assert "Avisar com cuidado" not in pagina


def test_representante_ve_o_pedido_do_menor(client, perfis, caso):
    client.force_login(perfis["bruno"])
    pagina = _pagina(client.get(reverse("caso", args=[caso.codigo])))
    assert "Caio Duarte" in pagina
    assert "Marina" not in pagina


def test_equipe_ve_o_caso_inteiro(client, perfis, caso):
    for perfil in ("renato", "julia", "marcos"):
        client.force_login(perfis[perfil])
        pagina = _pagina(client.get(reverse("caso", args=[caso.codigo])))
        assert "Marina Duarte" in pagina
        assert "Caio Duarte" in pagina
        assert "Avisar com cuidado" in pagina
        assert "Aviso da família por telefone" in pagina
        assert "Começar a prova de identidade" not in pagina


@pytest.mark.parametrize("quem", ["tiago", "otavio", "alvaro"])
def test_quem_nao_tem_vinculo_recebe_nao_encontrado(client, perfis, caso, quem):
    client.force_login(perfis[quem])
    assert client.get(reverse("caso", args=[caso.codigo])).status_code == 404


def test_titular_do_caso_e_levado_para_a_prova_de_vida(client, perfis, caso):
    # A titular não vê os pedidos: a página dela no caso é a da prova de vida.
    # The holder does not see the requests: her page in the case is the proof-of-life one.
    client.force_login(perfis["helena"])
    resposta = client.get(reverse("caso", args=[caso.codigo]))
    assert resposta.status_code == 302
    assert resposta.url == reverse("prova_de_vida", args=[caso.codigo])


def test_pagina_do_caso_exige_login(client, perfis, caso):
    resposta = client.get(reverse("caso", args=[caso.codigo]))
    assert resposta.status_code == 302
    assert resposta.url.startswith(reverse("inicio"))


def test_beneficiario_comeca_a_prova_de_identidade_pela_tela(client, perfis, caso):
    pedido = _pedido_de(caso, "Marina Duarte")
    client.force_login(perfis["marina"])
    endereco = reverse("pedido_iniciar", args=[caso.codigo, pedido.pk])

    resposta = client.post(endereco)
    assert resposta.status_code == 302
    assert Pedido.objects.get(pk=pedido.pk).estado == e.EM_VERIFICACAO

    # Um segundo clique não quebra nem registra a transição de novo.
    # A second click neither breaks nor records the transition again.
    assert client.post(endereco).status_code == 302
    assert list(pedido.transicoes.values_list("numero", flat=True)) == [1, 2]

    # O botão some da página; a ação continua aparecendo só no histórico.
    # The button leaves the page; the action still shows only in the history.
    pagina = _pagina(client.get(reverse("caso", args=[caso.codigo])))
    assert "Em verificação" in pagina
    assert endereco not in pagina


def test_ninguem_comeca_a_prova_no_pedido_de_outro(client, perfis, caso):
    pedido = _pedido_de(caso, "Caio Duarte")
    endereco = reverse("pedido_iniciar", args=[caso.codigo, pedido.pk])
    for perfil in ("marina", "renato", "tiago"):
        client.force_login(perfis[perfil])
        assert client.post(endereco).status_code == 404
    assert Pedido.objects.get(pk=pedido.pk).estado == e.EVENTO_COMUNICADO


def test_comecar_a_prova_exige_post(client, perfis, caso):
    pedido = _pedido_de(caso, "Marina Duarte")
    client.force_login(perfis["marina"])
    assert client.get(reverse("pedido_iniciar", args=[caso.codigo, pedido.pk])).status_code == 405


# --- Telas da equipe / Staff screens -----------------------------------------

def test_equipe_ve_a_lista_de_casos_e_a_caixa_de_saida(client, perfis, caso):
    client.force_login(perfis["renato"])
    lista = _pagina(client.get(reverse("casos")))
    assert caso.codigo in lista
    assert "Helena Duarte" in lista

    # Dois avisos aos beneficiários e três pedidos de confirmação.
    # Two notices to the beneficiaries and three confirmation requests.
    caixa = _pagina(client.get(reverse("caixa_saida")))
    assert caixa.count("SIMULADO") == 5
    assert "Para Marina Duarte" in caixa
    assert "Para Bruno Duarte" in caixa


@pytest.mark.parametrize("quem", ["marina", "bruno", "helena", "otavio"])
def test_lista_de_casos_e_caixa_de_saida_sao_so_da_equipe(client, perfis, caso, quem):
    client.force_login(perfis[quem])
    assert client.get(reverse("casos")).status_code == 403
    assert client.get(reverse("caixa_saida")).status_code == 403

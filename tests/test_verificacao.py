"""Testes da verificação do beneficiário, com documentos simulados (RF3).

Tests of the beneficiary verification, with simulated documents (RF3).
"""
from types import SimpleNamespace

import pytest
from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.urls import reverse

from cartorio import estados as e
from cartorio.confirmacoes import responder
from cartorio.models import Beneficiario, DocumentoEnviado, Pedido, Usuario
from cartorio.pedidos import CondicaoNaoAtendida, abrir_caso, executar
from cartorio.verificacao import concluir_envio, documentos_exigidos, enviar_documento, identidade_provada

DOCUMENTOS_DE_ALVOR = ["atestado_obito", "documento_identidade", "prova_facial"]


@pytest.fixture
def cenario(db):
    """Caso da Helena aberto, com o pedido da Marina já em verificação.

    Helena's case opened, with Marina's request already in verification.
    """
    call_command("criar_demo")
    perfis = {usuario.username: usuario for usuario in Usuario.objects.filter(demo=True)}
    caso = abrir_caso(perfis["helena"], comunicado_por=perfis["renato"])
    pedidos = {pedido.beneficiario.nome: pedido for pedido in caso.pedidos.all()}
    marina = executar(pedidos["Marina Duarte"], e.INICIAR_VERIFICACAO, perfis["marina"])
    return SimpleNamespace(p=perfis, caso=caso, marina=marina, caio=pedidos["Caio Duarte"])


def _tipos(pedido):
    return [item["tipo"] for item in documentos_exigidos(pedido)]


def _enviados(pedido):
    return list(DocumentoEnviado.objects.filter(pedido=pedido).values_list("tipo", flat=True))


def _estado(pedido):
    return Pedido.objects.get(pk=pedido.pk).estado


def _pagina(resposta):
    return resposta.content.decode()


def _enderecos(cenario, pedido):
    argumentos = [cenario.caso.codigo, pedido.pk]
    return SimpleNamespace(
        tela=reverse("verificacao", args=argumentos),
        enviar=reverse("documento_enviar", args=argumentos),
        concluir=reverse("verificacao_concluir", args=argumentos),
        caso=reverse("caso", args=[cenario.caso.codigo]),
    )


# --- Lista de documentos vem das regras / Document list comes from the rules --

def test_beneficiaria_de_alvor_precisa_dos_tres_documentos_de_alvor(cenario):
    lista = documentos_exigidos(cenario.marina)
    assert [item["tipo"] for item in lista] == DOCUMENTOS_DE_ALVOR
    assert {item["regra"] for item in lista} == {"ALV v1.0 item 1"}
    assert all(item["enviado"] is None for item in lista)


def test_beneficiaria_de_brisa_precisa_tambem_do_comprovante_de_vinculo(cenario):
    # A estrutura do Álvaro fica em Alvor e a Clara mora em Brisa: vale a união das exigências.
    # Álvaro's structure is in Alvor and Clara lives in Brisa: the union of requirements applies.
    caso = abrir_caso(cenario.p["alvaro"], comunicado_por=cenario.p["renato"])
    clara = caso.pedidos.get(beneficiario__nome="Clara Mendes")
    lista = {item["tipo"]: item["regra"] for item in documentos_exigidos(clara)}
    assert list(lista) == DOCUMENTOS_DE_ALVOR + ["comprovante_vinculo"]
    assert lista["atestado_obito"] == "ALV v1.0 item 1"
    assert lista["comprovante_vinculo"] == "BRI v1.0 item 1"


def test_pais_sem_regra_usa_a_lista_do_pais_da_estrutura(cenario):
    # País fictício que nunca tem arquivo de regra, para o teste não depender de Costa Nova.
    # Fictional country that never has a rule file, so the test does not depend on Costa Nova.
    Beneficiario.objects.filter(nome="Sofia Mendes").update(pais="NRT")
    caso = abrir_caso(cenario.p["alvaro"], comunicado_por=cenario.p["renato"])
    sofia = caso.pedidos.get(beneficiario__nome="Sofia Mendes")
    assert _tipos(sofia) == DOCUMENTOS_DE_ALVOR


# --- Envio / Submission ------------------------------------------------------

def test_responsavel_envia_documento_durante_a_verificacao(cenario):
    documento = enviar_documento(cenario.marina, "documento_identidade", cenario.p["marina"])
    assert documento.enviado_por == cenario.p["marina"]
    assert documento.nome == "Documento de identidade"
    assert _enviados(cenario.marina) == ["documento_identidade"]

    lista = {item["tipo"]: item["enviado"] for item in documentos_exigidos(cenario.marina)}
    assert lista["documento_identidade"] == documento
    assert lista["atestado_obito"] is None


def test_enviar_o_mesmo_documento_duas_vezes_guarda_um_so(cenario):
    primeiro = enviar_documento(cenario.marina, "atestado_obito", cenario.p["marina"])
    segundo = enviar_documento(cenario.marina, "atestado_obito", cenario.p["marina"])
    assert primeiro.pk == segundo.pk
    assert _enviados(cenario.marina) == ["atestado_obito"]


def test_representante_envia_pelo_beneficiario_menor(cenario):
    caio = executar(cenario.caio, e.INICIAR_VERIFICACAO, cenario.p["bruno"])
    documento = enviar_documento(caio, "prova_facial", cenario.p["bruno"])
    assert documento.enviado_por == cenario.p["bruno"]


@pytest.mark.parametrize("quem", ["bruno", "renato", "julia", "tiago", "helena"])
def test_so_o_responsavel_envia_documento(cenario, quem):
    with pytest.raises(PermissionDenied):
        enviar_documento(cenario.marina, "atestado_obito", cenario.p[quem])
    assert _enviados(cenario.marina) == []


def test_nao_envia_documento_fora_da_verificacao(cenario):
    # O pedido do Caio ainda está em "Evento comunicado".
    # Caio's request is still in "Evento comunicado".
    with pytest.raises(CondicaoNaoAtendida):
        enviar_documento(cenario.caio, "atestado_obito", cenario.p["bruno"])
    assert _enviados(cenario.caio) == []


@pytest.mark.parametrize("tipo", ["comprovante_vinculo", "passaporte", ""])
def test_nao_envia_documento_que_a_regra_nao_pede(cenario, tipo):
    with pytest.raises(CondicaoNaoAtendida):
        enviar_documento(cenario.marina, tipo, cenario.p["marina"])
    assert _enviados(cenario.marina) == []


def test_documento_enviado_nao_pode_ser_editado_nem_apagado(cenario):
    documento = enviar_documento(cenario.marina, "atestado_obito", cenario.p["marina"])
    documento.tipo = "prova_facial"
    with pytest.raises(RuntimeError):
        documento.save()
    with pytest.raises(RuntimeError):
        documento.delete()


def test_identidade_fica_provada_com_documento_e_prova_facial(cenario):
    assert not identidade_provada(cenario.marina)
    enviar_documento(cenario.marina, "documento_identidade", cenario.p["marina"])
    assert not identidade_provada(cenario.marina)
    enviar_documento(cenario.marina, "prova_facial", cenario.p["marina"])
    assert identidade_provada(cenario.marina)


# --- Conclusão / Finishing ---------------------------------------------------

def test_concluir_leva_o_pedido_para_aguardando_confirmacoes(cenario):
    for tipo in DOCUMENTOS_DE_ALVOR:
        enviar_documento(cenario.marina, tipo, cenario.p["marina"])
    pedido = concluir_envio(cenario.marina, cenario.p["marina"])
    assert pedido.estado == e.AGUARDANDO_CONFIRMACOES
    assert list(pedido.transicoes.values_list("numero", flat=True)) == [1, 2, 3]


def test_nao_conclui_sem_nenhum_documento(cenario):
    with pytest.raises(CondicaoNaoAtendida):
        concluir_envio(cenario.marina, cenario.p["marina"])
    assert _estado(cenario.marina) == e.EM_VERIFICACAO


def test_pode_concluir_faltando_documento(cenario):
    # O que faltou é cobrado depois, pelo parecer, com a regra citada.
    # What is missing is requested later, by the opinion, with the rule cited.
    enviar_documento(cenario.marina, "documento_identidade", cenario.p["marina"])
    pedido = concluir_envio(cenario.marina, cenario.p["marina"])
    assert pedido.estado == e.AGUARDANDO_CONFIRMACOES


@pytest.mark.parametrize("quem", ["bruno", "renato", "julia"])
def test_so_o_responsavel_conclui(cenario, quem):
    enviar_documento(cenario.marina, "documento_identidade", cenario.p["marina"])
    with pytest.raises(PermissionDenied):
        concluir_envio(cenario.marina, cenario.p[quem])
    assert _estado(cenario.marina) == e.EM_VERIFICACAO


def test_pedido_devolvido_pelo_parecer_mantem_os_documentos_e_aceita_os_que_faltam(cenario):
    marina = cenario.p["marina"]
    enviar_documento(cenario.marina, "atestado_obito", marina)
    enviar_documento(cenario.marina, "documento_identidade", marina)
    pedido = concluir_envio(cenario.marina, marina)

    # Com as duas confirmações, o motor emite o parecer: falta a prova facial, e o pedido volta.
    # With both confirmations, the engine issues the opinion: the face check is missing, and the request comes back.
    responder(cenario.caso, cenario.p["otavio"], confirma=True)
    responder(cenario.caso, cenario.p["livia"], confirma=True)
    pedido = Pedido.objects.get(pk=pedido.pk)
    assert pedido.estado == e.EM_VERIFICACAO
    assert _enviados(pedido) == ["atestado_obito", "documento_identidade"]

    # As confirmações continuam valendo: ao concluir de novo, o motor avalia outra vez e aprova.
    # The confirmations still stand: on finishing again, the engine evaluates once more and approves.
    enviar_documento(pedido, "prova_facial", marina)
    pedido = concluir_envio(pedido, marina)
    assert pedido.estado == e.PRAZO_CONTESTACAO
    assert _enviados(pedido) == DOCUMENTOS_DE_ALVOR
    assert list(pedido.transicoes.values_list("numero", flat=True)) == [1, 2, 3, 4, 5, 3, 4, 7]


def test_depois_de_concluir_nao_envia_mais_documento(cenario):
    enviar_documento(cenario.marina, "documento_identidade", cenario.p["marina"])
    pedido = concluir_envio(cenario.marina, cenario.p["marina"])
    with pytest.raises(CondicaoNaoAtendida):
        enviar_documento(pedido, "prova_facial", cenario.p["marina"])


# --- Telas / Screens ---------------------------------------------------------

def test_tela_lista_os_documentos_com_a_regra_e_a_etiqueta_de_simulado(client, cenario):
    client.force_login(cenario.p["marina"])
    pagina = _pagina(client.get(_enderecos(cenario, cenario.marina).tela))
    assert "SIMULADO" in pagina
    assert "Atestado de óbito" in pagina
    assert "Documento de identidade" in pagina
    assert "Prova facial" in pagina
    assert "Comprovante de vínculo" not in pagina
    assert "ALV v1.0 item 1" in pagina
    assert "Envie pelo menos um documento" in pagina


def test_enviar_pela_tela_registra_o_documento(client, cenario):
    enderecos = _enderecos(cenario, cenario.marina)
    client.force_login(cenario.p["marina"])

    resposta = client.post(enderecos.enviar, {"tipo": "atestado_obito"})
    assert resposta.status_code == 302
    assert resposta.url == enderecos.tela
    assert _enviados(cenario.marina) == ["atestado_obito"]

    pagina = _pagina(client.get(enderecos.tela))
    assert "Recebido em" in pagina
    assert "Concluir mesmo assim" in pagina


def test_tipo_invalido_pela_tela_nao_grava_nada(client, cenario):
    enderecos = _enderecos(cenario, cenario.marina)
    client.force_login(cenario.p["marina"])
    assert client.post(enderecos.enviar, {"tipo": "comprovante_vinculo"}).status_code == 302
    assert client.post(enderecos.enviar, {}).status_code == 302
    assert _enviados(cenario.marina) == []


def test_concluir_pela_tela_com_tudo_enviado(client, cenario):
    enderecos = _enderecos(cenario, cenario.marina)
    client.force_login(cenario.p["marina"])
    for tipo in DOCUMENTOS_DE_ALVOR:
        client.post(enderecos.enviar, {"tipo": tipo})
    assert "Concluir o envio" in _pagina(client.get(enderecos.tela))

    resposta = client.post(enderecos.concluir)
    assert resposta.status_code == 302
    assert resposta.url == enderecos.caso
    assert _estado(cenario.marina) == e.AGUARDANDO_CONFIRMACOES

    pagina = _pagina(client.get(enderecos.caso))
    assert "Aguardando confirmações" in pagina
    assert "Documentos apresentados" in pagina


def test_concluir_pela_tela_sem_documento_volta_para_a_verificacao(client, cenario):
    enderecos = _enderecos(cenario, cenario.marina)
    client.force_login(cenario.p["marina"])
    resposta = client.post(enderecos.concluir)
    assert resposta.status_code == 302
    assert resposta.url == enderecos.tela
    assert _estado(cenario.marina) == e.EM_VERIFICACAO


@pytest.mark.parametrize("quem", ["bruno", "renato", "julia", "tiago", "helena"])
def test_telas_da_verificacao_sao_so_do_responsavel(client, cenario, quem):
    enderecos = _enderecos(cenario, cenario.marina)
    client.force_login(cenario.p[quem])
    assert client.get(enderecos.tela).status_code == 404
    assert client.post(enderecos.enviar, {"tipo": "atestado_obito"}).status_code == 404
    assert client.post(enderecos.concluir).status_code == 404
    assert _enviados(cenario.marina) == []


def test_verificacao_exige_login_e_as_acoes_exigem_post(client, cenario):
    enderecos = _enderecos(cenario, cenario.marina)
    resposta = client.get(enderecos.tela)
    assert resposta.status_code == 302
    assert resposta.url.startswith(reverse("inicio"))

    client.force_login(cenario.p["marina"])
    assert client.get(enderecos.enviar).status_code == 405
    assert client.get(enderecos.concluir).status_code == 405


def test_pagina_do_caso_leva_para_a_verificacao(client, cenario):
    enderecos = _enderecos(cenario, cenario.marina)
    client.force_login(cenario.p["marina"])
    pagina = _pagina(client.get(enderecos.caso))
    assert enderecos.tela in pagina
    assert "Enviar documentos" in pagina


def test_percentual_aparece_para_o_beneficiario_so_depois_da_prova_de_identidade(client, cenario):
    enderecos = _enderecos(cenario, cenario.marina)
    client.force_login(cenario.p["marina"])

    client.post(enderecos.enviar, {"tipo": "documento_identidade"})
    assert "60%" not in _pagina(client.get(enderecos.caso))

    client.post(enderecos.enviar, {"tipo": "prova_facial"})
    assert "60%" in _pagina(client.get(enderecos.caso))


def test_equipe_ve_os_documentos_apresentados(client, cenario):
    enviar_documento(cenario.marina, "atestado_obito", cenario.p["marina"])
    client.force_login(cenario.p["renato"])
    pagina = _pagina(client.get(reverse("caso", args=[cenario.caso.codigo])))
    assert "Documentos apresentados" in pagina
    assert "Atestado de óbito" in pagina
    assert "Enviar documentos" not in pagina


def test_tela_fora_da_verificacao_fica_so_para_leitura(client, cenario):
    enviar_documento(cenario.marina, "documento_identidade", cenario.p["marina"])
    concluir_envio(cenario.marina, cenario.p["marina"])
    enderecos = _enderecos(cenario, cenario.marina)
    client.force_login(cenario.p["marina"])
    pagina = _pagina(client.get(enderecos.tela))
    assert "Esta etapa não está aberta agora" in pagina
    assert "Não apresentado" in pagina
    assert enderecos.enviar not in pagina

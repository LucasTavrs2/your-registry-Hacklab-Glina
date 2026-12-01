"""Testes da confirmação do evento por duas de três pessoas de confiança (RF4).

Tests of the event confirmation by two out of three trusted people (RF4).
"""
from types import SimpleNamespace

import pytest
from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.urls import reverse

from cartorio import estados as e
from cartorio.cancelamento import cancelar_com_prova_de_vida
from cartorio.confirmacoes import casos_aguardando_resposta, responder
from cartorio.exigencias import minimo_de_confirmacoes
from cartorio.models import Confirmacao, Mensagem, Pedido, Usuario
from cartorio.pedidos import CondicaoNaoAtendida, abrir_caso, executar
from cartorio.verificacao import concluir_envio, enviar_documento

DOCUMENTOS_DE_ALVOR = ["atestado_obito", "documento_identidade", "prova_facial"]

# Depois da transição 4 o motor emite o parecer na mesma operação. Com tudo
# em ordem ele aprova, e o pedido chega ao prazo de contestação.
# After transition 4 the engine issues the opinion in the same operation. With
# everything in order it approves, and the request reaches the contestation period.
DEPOIS_DO_PARECER = e.PRAZO_CONTESTACAO


@pytest.fixture
def cenario(db):
    """Caso da Helena com o pedido da Marina aguardando confirmações e o do Caio ainda parado.

    Helena's case with Marina's request waiting for confirmations and Caio's still untouched.
    """
    call_command("criar_demo")
    perfis = {usuario.username: usuario for usuario in Usuario.objects.filter(demo=True)}
    caso = abrir_caso(perfis["helena"], comunicado_por=perfis["renato"])
    pedidos = {pedido.beneficiario.nome: pedido for pedido in caso.pedidos.all()}

    # Com os três documentos de Alvor, o motor aprova assim que as confirmações chegam.
    # With the three Alvor documents, the engine approves as soon as the confirmations arrive.
    marina = executar(pedidos["Marina Duarte"], e.INICIAR_VERIFICACAO, perfis["marina"])
    for tipo in DOCUMENTOS_DE_ALVOR:
        enviar_documento(marina, tipo, perfis["marina"])
    marina = concluir_envio(marina, perfis["marina"])
    return SimpleNamespace(p=perfis, caso=caso, marina=marina, caio=pedidos["Caio Duarte"])


def _estado(pedido):
    return Pedido.objects.get(pk=pedido.pk).estado


def _pagina(resposta):
    return resposta.content.decode()


def _tela(cenario):
    return reverse("confirmacao", args=[cenario.caso.codigo])


# --- Pedido de confirmação / Confirmation request ----------------------------

def test_comunicar_grava_um_pedido_de_confirmacao_para_cada_pessoa_de_confianca(cenario):
    pedidos = Mensagem.objects.filter(caso=cenario.caso, tipo=Mensagem.Tipo.PEDIDO_CONFIRMACAO)
    assert {mensagem.destinatario.username for mensagem in pedidos} == {"otavio", "livia", "sergio"}

    do_otavio = pedidos.get(destinatario=cenario.p["otavio"])
    assert do_otavio.corpo.startswith("Olá, Otávio.")
    assert "Helena Duarte" in do_otavio.corpo
    # A pessoa de confiança não fica sabendo quem são os beneficiários.
    # The trusted person is not told who the beneficiaries are.
    assert "Marina" not in do_otavio.corpo
    assert "Caio" not in do_otavio.corpo


def test_numero_de_confirmacoes_vem_da_regra(cenario):
    assert minimo_de_confirmacoes(cenario.marina) == (2, "ALV v1.0 item 2")


# --- Duas de três / Two out of three -----------------------------------------

def test_uma_confirmacao_nao_basta(cenario):
    responder(cenario.caso, cenario.p["otavio"], confirma=True)
    assert _estado(cenario.marina) == e.AGUARDANDO_CONFIRMACOES


def test_segunda_confirmacao_leva_o_pedido_ao_parecer(cenario):
    responder(cenario.caso, cenario.p["otavio"], confirma=True)
    responder(cenario.caso, cenario.p["sergio"], confirma=True)

    assert _estado(cenario.marina) == DEPOIS_DO_PARECER
    registro = cenario.marina.transicoes.get(numero=4)
    assert registro.para == e.EM_PARECER
    assert registro.autor == cenario.p["sergio"]
    assert "Otávio Reis, Sérgio Pires" in registro.detalhe
    assert "ALV v1.0 item 2" in registro.detalhe


def test_nao_confirmo_nao_conta_como_confirmacao(cenario):
    responder(cenario.caso, cenario.p["otavio"], confirma=True)
    responder(cenario.caso, cenario.p["livia"], confirma=False, observacao="Falei com ela ontem")
    assert _estado(cenario.marina) == e.AGUARDANDO_CONFIRMACOES

    responder(cenario.caso, cenario.p["sergio"], confirma=True)
    assert _estado(cenario.marina) == DEPOIS_DO_PARECER


def test_duas_recusas_deixam_o_pedido_parado(cenario):
    responder(cenario.caso, cenario.p["otavio"], confirma=False)
    responder(cenario.caso, cenario.p["livia"], confirma=False)
    responder(cenario.caso, cenario.p["sergio"], confirma=True)
    assert _estado(cenario.marina) == e.AGUARDANDO_CONFIRMACOES


def test_pedido_que_ainda_nao_enviou_documentos_nao_e_adiantado(cenario):
    responder(cenario.caso, cenario.p["otavio"], confirma=True)
    responder(cenario.caso, cenario.p["livia"], confirma=True)
    assert _estado(cenario.caio) == e.EVENTO_COMUNICADO


def test_pedido_que_chega_depois_das_confirmacoes_segue_direto_ao_parecer(cenario):
    responder(cenario.caso, cenario.p["otavio"], confirma=True)
    responder(cenario.caso, cenario.p["livia"], confirma=True)

    bruno = cenario.p["bruno"]
    caio = executar(cenario.caio, e.INICIAR_VERIFICACAO, bruno)
    for tipo in DOCUMENTOS_DE_ALVOR:
        enviar_documento(caio, tipo, bruno)
    caio = concluir_envio(caio, bruno)

    assert caio.estado == DEPOIS_DO_PARECER
    assert list(caio.transicoes.values_list("numero", flat=True)) == [1, 2, 3, 4, 7]
    assert caio.transicoes.get(numero=4).autor == cenario.p["livia"]


# --- Quem responde e quantas vezes / Who answers and how many times ----------

def test_cada_pessoa_responde_uma_vez_so(cenario):
    responder(cenario.caso, cenario.p["otavio"], confirma=False)
    with pytest.raises(CondicaoNaoAtendida):
        responder(cenario.caso, cenario.p["otavio"], confirma=True)
    resposta = Confirmacao.objects.get(caso=cenario.caso, pessoa=cenario.p["otavio"])
    assert resposta.confirma is False


def test_a_mesma_pessoa_nao_vale_por_duas(cenario):
    # A segunda tentativa é recusada, então uma pessoa nunca completa as duas confirmações sozinha.
    # The second attempt is refused, so one person can never complete both confirmations alone.
    responder(cenario.caso, cenario.p["otavio"], confirma=True)
    with pytest.raises(CondicaoNaoAtendida):
        responder(cenario.caso, cenario.p["otavio"], confirma=True)
    assert Confirmacao.objects.filter(caso=cenario.caso, confirma=True).count() == 1
    assert _estado(cenario.marina) == e.AGUARDANDO_CONFIRMACOES


@pytest.mark.parametrize("quem", ["ivo", "marina", "bruno", "renato", "julia", "helena"])
def test_so_pessoa_de_confianca_do_caso_responde(cenario, quem):
    # Ivo é pessoa de confiança, mas de outro titular.
    # Ivo is a trusted person, but of another holder.
    with pytest.raises(PermissionDenied):
        responder(cenario.caso, cenario.p[quem], confirma=True)
    assert Confirmacao.objects.count() == 0


def test_caso_cancelado_nao_aceita_resposta(cenario):
    cancelar_com_prova_de_vida(cenario.caso, cenario.p["helena"], "Titular viva")
    with pytest.raises(CondicaoNaoAtendida):
        responder(cenario.caso, cenario.p["otavio"], confirma=True)
    assert Confirmacao.objects.count() == 0


def test_resposta_nao_pode_ser_editada_nem_apagada(cenario):
    resposta = responder(cenario.caso, cenario.p["otavio"], confirma=False)
    resposta.confirma = True
    with pytest.raises(RuntimeError):
        resposta.save()
    with pytest.raises(RuntimeError):
        resposta.delete()
    assert Confirmacao.objects.get(pk=resposta.pk).confirma is False


def test_lista_de_casos_aguardando_resposta(cenario):
    otavio = cenario.p["otavio"]
    assert list(casos_aguardando_resposta(otavio)) == [cenario.caso]
    assert list(casos_aguardando_resposta(cenario.p["ivo"])) == []

    responder(cenario.caso, otavio, confirma=True)
    assert list(casos_aguardando_resposta(otavio)) == []
    assert list(casos_aguardando_resposta(cenario.p["livia"])) == [cenario.caso]


# --- Telas / Screens ---------------------------------------------------------

def test_painel_da_pessoa_de_confianca_mostra_o_pedido_e_o_link(client, cenario):
    client.force_login(cenario.p["otavio"])
    pagina = _pagina(client.get(reverse("painel")))
    assert "Aguardando a sua resposta" in pagina
    assert "Pedido de confirmação" in pagina
    assert _tela(cenario) in pagina


def test_tela_de_confirmacao_mostra_as_duas_respostas(client, cenario):
    client.force_login(cenario.p["otavio"])
    pagina = _pagina(client.get(_tela(cenario)))
    assert "Confirmo o falecimento" in pagina
    assert "Não confirmo" in pagina
    assert "Helena Duarte" in pagina
    assert "Marina" not in pagina


def test_confirmar_pela_tela_registra_e_mostra_a_resposta(client, cenario):
    client.force_login(cenario.p["otavio"])
    resposta = client.post(_tela(cenario), {"resposta": "sim", "observacao": "Estive no velório"})
    assert resposta.status_code == 302
    assert resposta.url == _tela(cenario)

    registro = Confirmacao.objects.get(caso=cenario.caso, pessoa=cenario.p["otavio"])
    assert registro.confirma is True
    assert registro.observacao == "Estive no velório"

    pagina = _pagina(client.get(_tela(cenario)))
    assert "Você respondeu em" in pagina
    assert "Estive no velório" in pagina
    assert 'name="resposta"' not in pagina


def test_recusar_pela_tela_registra_nao_confirmo(client, cenario):
    client.force_login(cenario.p["livia"])
    client.post(_tela(cenario), {"resposta": "nao"})
    assert Confirmacao.objects.get(pessoa=cenario.p["livia"]).confirma is False


def test_segunda_resposta_pela_tela_e_recusada(client, cenario):
    client.force_login(cenario.p["otavio"])
    client.post(_tela(cenario), {"resposta": "nao"})
    resposta = client.post(_tela(cenario), {"resposta": "sim"})
    assert resposta.status_code == 200
    assert "já respondeu" in _pagina(resposta)
    assert Confirmacao.objects.get(pessoa=cenario.p["otavio"]).confirma is False


def test_resposta_invalida_pela_tela_nao_grava_nada(client, cenario):
    client.force_login(cenario.p["otavio"])
    resposta = client.post(_tela(cenario), {"resposta": "talvez"})
    assert resposta.status_code == 200
    assert "Escolha uma das duas respostas" in _pagina(resposta)
    assert Confirmacao.objects.count() == 0


def test_duas_confirmacoes_pela_tela_levam_o_pedido_ao_parecer(client, cenario):
    for nome in ("otavio", "livia"):
        client.force_login(cenario.p[nome])
        client.post(_tela(cenario), {"resposta": "sim"})
    assert _estado(cenario.marina) == DEPOIS_DO_PARECER


@pytest.mark.parametrize("quem", ["ivo", "marina", "renato", "helena"])
def test_tela_de_confirmacao_e_so_das_pessoas_de_confianca_do_caso(client, cenario, quem):
    client.force_login(cenario.p[quem])
    assert client.get(_tela(cenario)).status_code == 404
    assert client.post(_tela(cenario), {"resposta": "sim"}).status_code == 404
    assert Confirmacao.objects.count() == 0


def test_tela_de_confirmacao_exige_login(client, cenario):
    resposta = client.get(_tela(cenario))
    assert resposta.status_code == 302
    assert resposta.url.startswith(reverse("inicio"))


def test_codigo_digitado_pela_pessoa_de_confianca_leva_a_confirmacao(client, cenario):
    client.force_login(cenario.p["sergio"])
    resposta = client.post(reverse("recebi_aviso"), {"codigo": cenario.caso.codigo})
    assert resposta.status_code == 302
    assert resposta.url == _tela(cenario)


def test_beneficiario_ve_a_contagem_mas_nao_ve_quem_confirmou(client, cenario):
    responder(cenario.caso, cenario.p["otavio"], confirma=True)
    endereco = reverse("caso", args=[cenario.caso.codigo])
    client.force_login(cenario.p["marina"])

    pagina = _pagina(client.get(endereco))
    assert "1 de 2" in pagina
    assert "Otávio" not in pagina

    # Depois da segunda confirmação, o histórico mostra o papel de quem agiu, e não o nome.
    # After the second confirmation, the history shows the role of who acted, not the name.
    responder(cenario.caso, cenario.p["livia"], confirma=True)
    pagina = _pagina(client.get(endereco))
    assert "Prazo de contestação" in pagina
    assert "Pessoa de confiança" in pagina
    assert "Otávio" not in pagina
    assert "Lívia" not in pagina
    assert "Renato" not in pagina


def test_texto_do_topo_do_caso_acompanha_as_confirmacoes(client, cenario):
    endereco = reverse("caso", args=[cenario.caso.codigo])

    # Antes das confirmações, a equipe e a beneficiária leem que a informação ainda depende disso.
    # Before the confirmations, staff and the beneficiary read that the information still depends on them.
    client.force_login(cenario.p["renato"])
    assert "ainda depende de confirmação" in _pagina(client.get(endereco))
    client.force_login(cenario.p["marina"])
    assert "ainda vai ser confirmada" in _pagina(client.get(endereco))

    # Uma confirmação ainda não basta: a regra de Alvor pede duas.
    # One confirmation is not enough yet: the Alvor rule asks for two.
    responder(cenario.caso, cenario.p["otavio"], confirma=True)
    assert "ainda vai ser confirmada" in _pagina(client.get(endereco))

    # Com a segunda, o texto deixa de dizer que falta confirmar.
    # With the second one, the text stops saying confirmation is still missing.
    responder(cenario.caso, cenario.p["livia"], confirma=True)
    pagina = _pagina(client.get(endereco))
    assert "ainda vai ser confirmada" not in pagina
    assert "confirmaram a informação" in pagina
    client.force_login(cenario.p["renato"])
    pagina = _pagina(client.get(endereco))
    assert "ainda depende de confirmação" not in pagina
    assert "já confirmaram o falecimento" in pagina


def test_equipe_ve_quem_respondeu_e_o_que_esta_pendente(client, cenario):
    responder(cenario.caso, cenario.p["otavio"], confirma=True)
    responder(cenario.caso, cenario.p["livia"], confirma=False, observacao="Falei com ela ontem")
    client.force_login(cenario.p["julia"])
    pagina = _pagina(client.get(reverse("caso", args=[cenario.caso.codigo])))
    assert "Confirmações das pessoas de confiança" in pagina
    assert "Otávio Reis" in pagina
    assert "Não confirmou" in pagina
    assert "Falei com ela ontem" in pagina
    assert "Pendente" in pagina
    assert "não são suficientes" not in pagina


def test_equipe_e_alertada_quando_as_confirmacoes_ficam_impossiveis(client, cenario):
    responder(cenario.caso, cenario.p["otavio"], confirma=False)
    responder(cenario.caso, cenario.p["livia"], confirma=False)
    client.force_login(cenario.p["julia"])
    pagina = _pagina(client.get(reverse("caso", args=[cenario.caso.codigo])))
    assert "não são suficientes" in pagina

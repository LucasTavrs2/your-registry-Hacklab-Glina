"""Testes do reinício da demonstração, com banco.

O link público é um banco só. O reinício apaga os casos e os cadastros e
recria as duas famílias fictícias, para o próximo visitante seguir o roteiro
desde o primeiro passo. Só existe em modo de demonstração.

Tests of the demo reset, with database.

The public link is a single database. The reset erases the cases and
registrations and recreates the two fictional families, so the next visitor
can follow the script from the first step. It only exists in demo mode.
"""
from datetime import date
from decimal import Decimal

import pytest
from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.test import Client
from django.urls import reverse

from cartorio import estados as e
from cartorio import trilha
from cartorio.auditoria import verificar
from cartorio.cadastro import criar_versao, versao_vigente
from cartorio.confirmacoes import responder
from cartorio.contestacao import contestar
from cartorio.demonstracao import MODELOS_APAGADOS, reiniciar
from cartorio.models import Caso, Contestacao, Pedido, Posicao, RegistroAuditoria, Usuario, VersaoCadastro
from cartorio.pedidos import abrir_caso, executar
from cartorio.verificacao import concluir_envio, enviar_documento

DOCUMENTOS_DE_ALVOR = ["atestado_obito", "documento_identidade", "prova_facial"]


@pytest.fixture
def perfis(db):
    call_command("criar_demo")
    return {usuario.username: usuario for usuario in Usuario.objects.filter(demo=True)}


@pytest.fixture
def usado(perfis):
    """Demonstração já usada por um visitante: caso aberto, pedido contestado e cadastro alterado.

    Demo already used by a visitor: open case, contested request and changed registration.
    """
    caso = abrir_caso(perfis["helena"], comunicado_por=perfis["renato"])
    responder(caso, perfis["otavio"], confirma=True)
    responder(caso, perfis["livia"], confirma=True)
    marina = executar(caso.pedidos.get(beneficiario__nome="Marina Duarte"), e.INICIAR_VERIFICACAO, perfis["marina"])
    for tipo in DOCUMENTOS_DE_ALVOR:
        enviar_documento(marina, tipo, perfis["marina"])
    marina = concluir_envio(marina, perfis["marina"])
    contestar(marina, perfis["bruno"], "Percentual em disputa")

    alvaro = perfis["alvaro"]
    criar_versao(
        titular=alvaro, criada_por=alvaro,
        beneficiarios=[{"nome": "Tiago Mendes", "pais": "ALV", "data_nascimento": date(1997, 7, 15),
                        "percentual": Decimal("100"), "usuario": perfis["tiago"]}],
        pessoas_confianca=[perfis["ivo"], perfis["nadia"], perfis["raul"]],
        motivo="Alteração feita por um visitante",
    )
    return perfis


def _pagina(resposta):
    return resposta.content.decode()


# --- O que o reinício faz / What the reset does -------------------------------

def test_reiniciar_apaga_tudo_o_que_o_visitante_criou(usado):
    assert Caso.objects.count() == 1
    assert Contestacao.objects.count() == 1

    assert reiniciar() == Usuario.objects.filter(demo=True).count()

    assert Caso.objects.count() == 0
    assert Pedido.objects.count() == 0
    assert Contestacao.objects.count() == 0
    # Só ficam o que a carga de demonstração recria: posições, cadastros e a trilha nova.
    # Only what the demo data recreates is left: positions, registrations and the new trail.
    com_dados = {modelo.__name__ for modelo in MODELOS_APAGADOS if modelo.objects.exists()}
    assert com_dados == {"RegistroAuditoria", "PessoaConfianca", "Beneficiario", "VersaoCadastro", "Posicao"}


def test_reiniciar_devolve_os_cadastros_ao_estado_inicial(usado):
    assert versao_vigente(usado["alvaro"]).numero == 2
    reiniciar()

    alvaro = versao_vigente(usado["alvaro"])
    assert alvaro.numero == 1
    assert sorted(alvaro.beneficiarios.values_list("nome", flat=True)) == [
        "Clara Mendes", "Sofia Mendes", "Tiago Mendes"]
    helena = versao_vigente(usado["helena"])
    assert helena.numero == 2
    assert VersaoCadastro.objects.filter(titular=usado["helena"]).count() == 2
    assert Posicao.objects.count() == 2


def test_reiniciar_mantem_os_perfis_ficticios(usado):
    antes = dict(Usuario.objects.values_list("username", "pk"))
    reiniciar()
    assert dict(Usuario.objects.values_list("username", "pk")) == antes


def test_trilha_nova_comeca_pelo_registro_do_reinicio_e_fica_integra(usado):
    reiniciar(ator=usado["renato"])

    primeiro = RegistroAuditoria.objects.order_by("sequencia").first()
    assert (primeiro.sequencia, primeiro.acao, primeiro.ator) == (1, trilha.REINICIAR_DEMONSTRACAO, usado["renato"])
    assert primeiro.hash_anterior == trilha.GENESE
    assert primeiro.nome_acao == "Reiniciar a demonstração"
    # Depois dele vêm as versões de cadastro recriadas pela carga.
    # After it come the registration versions recreated by the demo data.
    acoes = set(RegistroAuditoria.objects.exclude(pk=primeiro.pk).values_list("acao", flat=True))
    assert acoes == {trilha.ALTERAR_CADASTRO}
    assert verificar().problemas == []


def test_reinicio_feito_por_visitante_sem_perfil_fica_como_sistema(usado):
    reiniciar()
    primeiro = RegistroAuditoria.objects.order_by("sequencia").first()
    assert (primeiro.ator, primeiro.papel) == (None, trilha.SISTEMA)


def test_depois_de_reiniciar_o_roteiro_recomeca_do_primeiro_passo(usado):
    reiniciar()
    caso = abrir_caso(usado["helena"], comunicado_por=usado["renato"])
    assert caso.pedidos.count() == 2
    assert verificar().problemas == []


def test_reiniciar_duas_vezes_seguidas_funciona(usado):
    reiniciar()
    reiniciar()
    assert Caso.objects.count() == 0
    assert RegistroAuditoria.objects.filter(acao=trilha.REINICIAR_DEMONSTRACAO).count() == 1
    assert verificar().problemas == []


def test_fora_do_modo_de_demonstracao_nada_e_apagado(usado, settings):
    settings.MODO_DEMONSTRACAO = False
    with pytest.raises(PermissionDenied):
        reiniciar()
    assert Caso.objects.count() == 1
    assert Contestacao.objects.count() == 1


# --- Telas / Screens ----------------------------------------------------------

def test_tela_de_entrada_oferece_o_reinicio(client, perfis):
    pagina = _pagina(client.get(reverse("inicio")))
    assert reverse("reiniciar_demonstracao") in pagina
    assert "Demonstração reiniciada" not in pagina


def test_tela_de_reinicio_explica_o_que_sera_apagado(client, usado):
    pagina = _pagina(client.get(reverse("reiniciar_demonstracao")))
    assert "Reiniciar a demonstração" in pagina
    assert "trilha de auditoria recomeça" in pagina
    # Abrir a tela não apaga nada.
    # Opening the screen erases nothing.
    assert Caso.objects.count() == 1


def test_reinicio_pela_tela_exige_a_declaracao(client, usado):
    pagina = _pagina(client.post(reverse("reiniciar_demonstracao"), {}))
    assert "Marque a declaração para continuar." in pagina
    assert Caso.objects.count() == 1


def test_visitante_reinicia_pela_tela_e_volta_para_a_entrada_com_aviso(client, usado):
    resposta = client.post(reverse("reiniciar_demonstracao"), {"ciente": "sim"})
    assert resposta.status_code == 302
    assert resposta.url == reverse("inicio") + "?reiniciada=1"
    assert Caso.objects.count() == 0

    pagina = _pagina(client.get(resposta.url))
    assert "Demonstração reiniciada" in pagina
    assert "Quem você quer ser?" in pagina


def test_quem_esta_com_um_perfil_continua_com_ele_depois_do_reinicio(client, usado):
    client.force_login(usado["renato"])
    assert client.post(reverse("reiniciar_demonstracao"), {"ciente": "sim"}).status_code == 302
    assert "Renato Lima" in _pagina(client.get(reverse("painel")))
    primeiro = RegistroAuditoria.objects.order_by("sequencia").first()
    assert primeiro.ator == usado["renato"]


def test_reinicio_confere_o_codigo_de_seguranca_do_formulario(usado):
    navegador = Client(enforce_csrf_checks=True)
    resposta = navegador.post(reverse("reiniciar_demonstracao"), {"ciente": "sim"})
    assert resposta.status_code == 302
    assert resposta.url == reverse("inicio") + "?desatualizada=1"
    assert Caso.objects.count() == 1


def test_fora_do_modo_de_demonstracao_a_tela_de_reinicio_nao_existe(client, usado, settings):
    settings.MODO_DEMONSTRACAO = False
    assert client.get(reverse("reiniciar_demonstracao")).status_code == 404
    assert client.post(reverse("reiniciar_demonstracao"), {"ciente": "sim"}).status_code == 404
    assert reverse("reiniciar_demonstracao") not in _pagina(client.get(reverse("inicio")))
    assert Caso.objects.count() == 1

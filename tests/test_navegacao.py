"""Testes da troca de perfil com página antiga aberta e do cabeçalho que evita cópias das páginas.

Dependem de duas linhas em config/settings.py: o SemCacheMiddleware na lista
MIDDLEWARE e CSRF_FAILURE_VIEW apontando para cartorio.views.pagina_desatualizada.

Tests of switching profile with an old page open, and of the header that
prevents copies of the pages.

They depend on two lines in config/settings.py: SemCacheMiddleware in the
MIDDLEWARE list and CSRF_FAILURE_VIEW pointing to cartorio.views.pagina_desatualizada.
"""
import re

import pytest
from django.core.management import call_command
from django.test import Client
from django.urls import reverse

from cartorio.models import Caso, Usuario


@pytest.fixture
def perfis(db):
    call_command("criar_demo")
    return {usuario.username: usuario for usuario in Usuario.objects.filter(demo=True)}


@pytest.fixture
def navegador():
    """Um cliente que confere o código de segurança dos formulários, como o navegador de verdade.

    A client that checks the form security token, like a real browser.
    """
    return Client(enforce_csrf_checks=True)


# --- Entrar e sair nunca dão erro / Signing in and out never fail ------------

def test_entrar_funciona_mesmo_de_uma_pagina_antiga(navegador, perfis):
    # Sem código nenhum, como o botão de uma página aberta antes da última troca de perfil.
    # With no token at all, like the button on a page opened before the last profile switch.
    resposta = navegador.post(reverse("entrar_como", args=["nadia"]))
    assert resposta.status_code == 302
    assert resposta.url == reverse("painel")
    assert "Nádia Sales" in navegador.get(reverse("painel")).content.decode()


def test_trocar_de_um_perfil_para_outro_varias_vezes_nao_da_erro(navegador, perfis):
    for nome in ("renato", "clara", "ivo", "nadia", "julia", "clara"):
        resposta = navegador.post(reverse("entrar_como", args=[nome]))
        assert resposta.status_code == 302
        assert navegador.get(reverse("painel")).status_code == 200


def test_sair_funciona_mesmo_de_uma_pagina_antiga(navegador, perfis):
    navegador.post(reverse("entrar_como", args=["nadia"]))
    resposta = navegador.post(reverse("sair"))
    assert resposta.status_code == 302
    assert resposta.url == reverse("inicio")
    assert "_auth_user_id" not in navegador.session


# --- Ações que alteram dados continuam protegidas ----------------------------
# --- Actions that change data are still protected ----------------------------

def test_formulario_de_pagina_antiga_nao_e_executado_e_volta_com_aviso(navegador, perfis):
    navegador.post(reverse("entrar_como", args=["renato"]))
    resposta = navegador.post(
        reverse("comunicar_evento"), {"titular": str(perfis["helena"].pk), "ciente": "sim"})

    assert resposta.status_code == 302
    assert resposta.url == reverse("inicio") + "?desatualizada=1"
    # Nada foi executado: nenhum caso foi aberto.
    # Nothing was executed: no case was opened.
    assert Caso.objects.count() == 0

    pagina = navegador.get(resposta.url).content.decode()
    assert "estava desatualizada" in pagina
    assert "Quem você quer ser?" in pagina


def test_formulario_com_codigo_valido_continua_funcionando(navegador, perfis):
    navegador.post(reverse("entrar_como", args=["renato"]))
    pagina = navegador.get(reverse("comunicar_evento")).content.decode()
    codigo = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', pagina).group(1)

    resposta = navegador.post(reverse("comunicar_evento"), {
        "csrfmiddlewaretoken": codigo, "titular": str(perfis["helena"].pk), "ciente": "sim"})
    assert resposta.status_code == 302
    assert Caso.objects.count() == 1


def test_pagina_inicial_normal_nao_mostra_o_aviso(client, perfis):
    assert "estava desatualizada" not in client.get(reverse("inicio")).content.decode()


# --- Sem cópia das páginas no navegador / No copies of the pages in the browser

@pytest.mark.parametrize("pagina", ["inicio", "painel", "recebi_aviso"])
def test_paginas_pedem_ao_navegador_que_nao_guarde_copia(client, perfis, pagina):
    client.force_login(perfis["marina"])
    resposta = client.get(reverse(pagina))
    assert "no-store" in resposta["Cache-Control"]

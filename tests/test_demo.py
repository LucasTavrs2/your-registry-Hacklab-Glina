"""Testes dos perfis de demonstração e do acesso sem senha.

Tests of the demo profiles and the password-free access.
"""
import pytest
from django.core.management import call_command
from django.urls import reverse

from cartorio.demo import PERFIS_DEMO
from cartorio.models import Usuario


@pytest.fixture
def perfis(db):
    call_command("criar_demo")


def test_comando_cria_todos_os_perfis(perfis):
    assert Usuario.objects.filter(demo=True).count() == len(PERFIS_DEMO)


def test_comando_pode_rodar_duas_vezes(perfis):
    call_command("criar_demo")
    assert Usuario.objects.filter(demo=True).count() == len(PERFIS_DEMO)


def test_perfis_de_demonstracao_nao_tem_senha(perfis):
    assert not any(usuario.has_usable_password() for usuario in Usuario.objects.filter(demo=True))


def test_pagina_inicial_mostra_os_perfis(client, perfis):
    resposta = client.get(reverse("inicio"))
    assert resposta.status_code == 200
    pagina = resposta.content.decode()
    assert "Entrar como Helena" in pagina
    assert "Entrar como Júlia" in pagina


def test_entrar_como_perfil_de_demonstracao(client, perfis):
    resposta = client.post(reverse("entrar_como", args=["helena"]))
    assert resposta.status_code == 302
    assert resposta.url == reverse("painel")

    painel = client.get(reverse("painel"))
    assert painel.status_code == 200
    assert "Helena Duarte" in painel.content.decode()


def test_entrar_como_exige_post(client, perfis):
    # Um simples link (GET) não pode trocar o usuário da sessão.
    # A plain link (GET) must not switch the session user.
    resposta = client.get(reverse("entrar_como", args=["helena"]))
    assert resposta.status_code == 405


@pytest.mark.django_db
def test_nao_entra_como_usuario_que_nao_e_demonstracao(client):
    # Contas reais nunca entram pelo botão, mesmo que alguém adivinhe o nome.
    # Real accounts never sign in through the button, even if someone guesses the name.
    Usuario.objects.create_user(username="conta-real", password="uma-senha-qualquer-123")
    resposta = client.post(reverse("entrar_como", args=["conta-real"]))
    assert resposta.status_code == 404


@pytest.mark.django_db
def test_nao_entra_como_administrador_marcado_como_demonstracao(client):
    Usuario.objects.create_user(username="admin-demo", demo=True, is_staff=True, is_superuser=True)
    resposta = client.post(reverse("entrar_como", args=["admin-demo"]))
    assert resposta.status_code == 404


@pytest.mark.django_db
def test_painel_exige_login(client):
    resposta = client.get(reverse("painel"))
    assert resposta.status_code == 302
    assert resposta.url.startswith(reverse("inicio"))

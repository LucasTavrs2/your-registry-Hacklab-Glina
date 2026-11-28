"""Telas do núcleo do Cartório Digital.

Views of the Digital Registry core.
"""
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from cartorio.demo import GRUPOS, PERFIS_DEMO
from cartorio.models import Usuario


def inicio(request):
    """Página inicial: lista os perfis de demonstração, agrupados por família.

    Home page: lists the demo profiles, grouped by family.
    """
    existentes = {usuario.username: usuario for usuario in Usuario.objects.filter(demo=True)}
    grupos = []
    for nome in GRUPOS:
        perfis = [
            {"usuario": existentes[perfil["username"]], "descricao": perfil["descricao"]}
            for perfil in PERFIS_DEMO
            if perfil["grupo"] == nome and perfil["username"] in existentes
        ]
        if perfis:
            grupos.append({"nome": nome, "perfis": perfis})
    return render(request, "cartorio/inicio.html", {"grupos": grupos})


@require_POST
def entrar_como(request, username):
    """Entra como um perfil de demonstração, sem senha.

    Só vale para perfis fictícios (demo=True) que não são administradores.
    É o acesso de teste pronto exigido pelo edital (item 9.2-A, letra d).

    Signs in as a demo profile, with no password.

    Only works for fictional profiles (demo=True) that are not administrators.
    This is the ready-made test access required by the rules (item 9.2-A, d).
    """
    try:
        usuario = Usuario.objects.get(
            username=username,
            demo=True,
            is_active=True,
            is_staff=False,
            is_superuser=False,
        )
    except Usuario.DoesNotExist:
        raise Http404("Perfil de demonstração não encontrado.")
    login(request, usuario, backend="django.contrib.auth.backends.ModelBackend")
    return redirect("painel")


@require_POST
def sair(request):
    """Sai do perfil atual e volta para a escolha de perfis.

    Signs out of the current profile and goes back to the profile picker.
    """
    logout(request)
    return redirect("inicio")


@login_required
def painel(request):
    """Painel do perfil que entrou. As ações de cada papel entram aqui.

    Dashboard of the signed-in profile. Each role's actions will live here.
    """
    return render(request, "cartorio/painel.html")

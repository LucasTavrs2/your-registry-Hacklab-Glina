"""Controle de acesso por papel, conferido no servidor.

Role-based access control, checked on the server.
"""
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def papel_exigido(*papeis):
    """Só deixa a tela abrir para quem entrou com um dos papéis informados.

    Quem não entrou vai para a escolha de perfis. Quem entrou com outro papel
    recebe erro 403.

    Only lets the view open for users signed in with one of the given roles.

    Users not signed in go to the profile picker. Users with another role get
    a 403 error.
    """

    def decorador(view):
        @wraps(view)
        def protegida(request, *args, **kwargs):
            if request.user.papel not in papeis:
                raise PermissionDenied("Este perfil não tem acesso a esta tela.")
            return view(request, *args, **kwargs)

        return login_required(protegida)

    return decorador

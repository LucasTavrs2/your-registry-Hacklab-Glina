"""Controle de acesso das telas, conferido no servidor (RF8).

Cada tela protegida declara a ação que ela representa, e a matriz de
cartorio/papeis.py diz quais papéis podem fazê-la. Esconder um botão não
protege nada: quem digita o endereço direto recebe a recusa daqui.

Toda recusa a quem já entrou com um perfil fica na trilha de auditoria.

Access control for the screens, checked on the server (RF8).

Each protected screen declares the action it stands for, and the matrix in
cartorio/papeis.py tells which roles may perform it. Hiding a button protects
nothing: whoever types the address directly gets the refusal from here.

Every refusal to someone already signed in goes into the audit trail.
"""
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied

from cartorio import papeis, trilha
from cartorio.auditoria import registrar


def registrar_negado(request, caso=None, pedido=None):
    """Grava na trilha de auditoria uma tentativa recusada por falta de permissão.

    Só registra quem entrou com um perfil: sem isso não há a quem atribuir a
    tentativa. O registro guarda o nome da tela ou ação tentada e, quando
    houver, o caso e o pedido. Devolve o registro, ou None se nada foi gravado.

    Writes to the audit trail an attempt refused for lack of permission.

    It only records signed-in users: otherwise there is nobody to attribute
    the attempt to. The record keeps the name of the screen or action
    attempted and, when there is one, the case and the request. Returns the
    record, or None when nothing was written.
    """
    usuario = getattr(request, "user", None)
    if usuario is None or not usuario.is_authenticated:
        return None
    rota = request.resolver_match.url_name if request.resolver_match else None
    estado = pedido.estado if pedido is not None else ""
    return registrar(
        trilha.ACESSO_NEGADO, ator=usuario, caso=caso, pedido=pedido,
        estado_anterior=estado, estado_novo=estado, dados={"rota": rota or "desconhecida"})


def acao_exigida(acao):
    """Só deixa a tela abrir para quem entrou com um papel que pode fazer a ação.

    Quem não entrou vai para a escolha de perfis. Quem entrou com outro papel
    recebe erro 403, e a tentativa fica na trilha de auditoria.

    Only lets the view open for users signed in with a role that may perform the action.

    Users not signed in go to the profile picker. Users with another role get
    a 403 error, and the attempt goes into the audit trail.
    """

    def decorador(view):
        @wraps(view)
        def protegida(request, *args, **kwargs):
            if not papeis.pode(request.user.papel, acao):
                registrar_negado(request)
                raise PermissionDenied("Este perfil não tem acesso a esta tela.")
            return view(request, *args, **kwargs)

        return login_required(protegida)

    return decorador

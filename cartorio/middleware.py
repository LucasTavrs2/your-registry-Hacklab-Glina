"""Middleware do núcleo do Cartório Digital.

Middleware of the Digital Registry core.
"""
from django.utils.cache import add_never_cache_headers


class SemCacheMiddleware:
    """Pede ao navegador que não guarde cópia das páginas.

    As páginas mostram dados do perfil que entrou. Sem isso, o botão "voltar"
    reabriria a tela de outro perfil depois da troca, e os formulários dessa
    cópia antiga seriam recusados.

    Asks the browser not to keep a copy of the pages.

    Pages show data of the signed-in profile. Without this, the "back" button
    would reopen another profile's screen after a switch, and the forms in
    that old copy would be refused.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        resposta = self.get_response(request)
        add_never_cache_headers(resposta)
        return resposta

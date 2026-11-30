from django.urls import include, path

urlpatterns = [
    # O painel administrativo do Django não é publicado: a demonstração não usa,
    # e ele abriria uma tela de login na internet.
    # Django's admin panel is not published: the demo does not use it,
    # and it would open a login screen on the internet.
    # Telas do cartório, na raiz do site.
    # Registry screens, at the site root.
    path('', include('cartorio.urls')),
]

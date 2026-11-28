"""Rotas do núcleo do Cartório Digital.

URL routes of the Digital Registry core.
"""
from django.urls import path

from cartorio import views

urlpatterns = [
    path("", views.inicio, name="inicio"),
    path("entrar/<str:username>/", views.entrar_como, name="entrar_como"),
    path("sair/", views.sair, name="sair"),
    path("painel/", views.painel, name="painel"),
    # RF1: cadastro de beneficiários do titular.
    # RF1: the holder's beneficiary registration.
    path("cadastro/", views.cadastro, name="cadastro"),
    path("cadastro/alterar/", views.cadastro_editar, name="cadastro_editar"),
    path("cadastro/versao/<int:numero>/", views.cadastro_versao, name="cadastro_versao"),
]

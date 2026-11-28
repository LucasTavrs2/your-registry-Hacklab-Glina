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
]

"""Tela de administração do Django para o núcleo.

Django admin screens for the core.
"""
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from cartorio.models import Usuario


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    # Acrescenta o papel e a marca de demonstração às telas padrão de usuário.
    # Adds the role and the demo flag to the standard user screens.
    list_display = ("username", "first_name", "last_name", "papel", "demo", "is_staff")
    list_filter = ("papel", "demo", "is_staff")
    fieldsets = UserAdmin.fieldsets + (("Cartório", {"fields": ("papel", "demo")}),)
    add_fieldsets = UserAdmin.add_fieldsets + (("Cartório", {"fields": ("papel", "demo")}),)

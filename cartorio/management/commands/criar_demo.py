"""Comando: python manage.py criar_demo

Cria ou atualiza os perfis fictícios de demonstração. Pode rodar várias vezes.

Command: python manage.py criar_demo

Creates or updates the fictional demo profiles. Safe to run many times.
"""
from django.core.management.base import BaseCommand

from cartorio.demo import PERFIS_DEMO
from cartorio.models import Usuario


class Command(BaseCommand):
    help = "Cria ou atualiza os perfis fictícios de demonstração."

    def handle(self, *args, **options):
        for perfil in PERFIS_DEMO:
            usuario, _ = Usuario.objects.update_or_create(
                username=perfil["username"],
                defaults={
                    "first_name": perfil["first_name"],
                    "last_name": perfil["last_name"],
                    "papel": perfil["papel"],
                    "demo": True,
                    "is_active": True,
                    "is_staff": False,
                    "is_superuser": False,
                },
            )
            # Perfil de demonstração não tem senha: só entra pelo botão da página inicial.
            # A demo profile has no password: it only signs in through the home page button.
            if usuario.has_usable_password():
                usuario.set_unusable_password()
                usuario.save(update_fields=["password"])

        self.stdout.write(self.style.SUCCESS(f"{len(PERFIS_DEMO)} perfis de demonstração prontos."))

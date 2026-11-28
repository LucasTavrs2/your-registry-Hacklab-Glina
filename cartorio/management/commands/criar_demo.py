"""Comando: python manage.py criar_demo

Cria ou atualiza os dados fictícios de demonstração: perfis, posições e
cadastros das duas famílias. Pode rodar várias vezes.

Command: python manage.py criar_demo

Creates or updates the fictional demo data: profiles, positions and the
registrations of the two families. Safe to run many times.
"""
from django.core.management.base import BaseCommand
from django.db import transaction

from cartorio.carga import criar_cadastros_demo, criar_perfis_demo


class Command(BaseCommand):
    help = "Cria ou atualiza os dados fictícios de demonstração."

    @transaction.atomic
    def handle(self, *args, **options):
        total = criar_perfis_demo()
        criar_cadastros_demo()
        self.stdout.write(self.style.SUCCESS(f"{total} perfis de demonstração prontos."))
        self.stdout.write(self.style.SUCCESS("Cadastros das duas famílias prontos."))

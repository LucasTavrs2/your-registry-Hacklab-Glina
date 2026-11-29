"""Comando: python manage.py importar_historico

Grava na trilha de auditoria as transições que já estavam no histórico dos
pedidos antes de a trilha existir. Roda uma vez, em um banco que já tinha
casos. Rodar de novo não repete nada.

Command: python manage.py importar_historico

Writes to the audit trail the transitions that were already in the request
history before the trail existed. Run it once, on a database that already
had cases. Running it again repeats nothing.
"""
from django.core.management.base import BaseCommand

from cartorio.auditoria import importar_historico


class Command(BaseCommand):
    help = "Grava na trilha de auditoria as transições antigas do histórico."

    def handle(self, *args, **options):
        total = importar_historico()
        self.stdout.write(self.style.SUCCESS(f"{total} transição(ões) gravada(s) na trilha."))

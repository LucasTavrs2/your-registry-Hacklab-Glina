"""Comando: python manage.py emitir_pareceres

Chama o motor de regras para todo pedido que está em parecer. Serve para
pedidos que chegaram a esse estado antes de uma mudança (um arquivo de regra
novo, por exemplo). Rodar de novo sem nada ter mudado não grava parecer repetido.

Command: python manage.py emitir_pareceres

Calls the rules engine for every request at the opinion stage. It is meant
for requests that reached that state before a change (a new rule file, for
example). Running it again with nothing changed stores no repeated opinion.
"""
from django.core.management.base import BaseCommand

from cartorio import estados
from cartorio.models import Pedido
from cartorio.parecer import emitir_parecer


class Command(BaseCommand):
    help = "Chama o motor de regras para os pedidos que estão em parecer."

    def handle(self, *args, **options):
        pedidos = list(Pedido.objects.filter(estado=estados.EM_PARECER).select_related("beneficiario"))
        for pedido in pedidos:
            atualizado = emitir_parecer(pedido)
            self.stdout.write(f"{pedido.beneficiario.nome}: {atualizado.get_estado_display()}")
        self.stdout.write(self.style.SUCCESS(f"{len(pedidos)} pedido(s) avaliado(s)."))

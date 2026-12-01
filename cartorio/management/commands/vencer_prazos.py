"""Comando: python manage.py vencer_prazos

Libera os pedidos cujo prazo de contestação passou sem contestação (transição
10). É o que um sistema real rodaria todo dia, por um agendador. Rodar de novo
sem nada ter vencido não muda nada.

Antes, grava a data-limite dos pedidos que entraram no prazo antes de o
relógio existir.

Command: python manage.py vencer_prazos

Releases the requests whose contestation deadline passed with no contestation
(transition 10). A real system would run this every day, from a scheduler.
Running it again with nothing expired changes nothing.

Before that, it stores the deadline of requests that entered the period
before the clock existed.
"""
from django.core.management.base import BaseCommand

from cartorio.contestacao import preencher_prazos_antigos, vencer_prazos


class Command(BaseCommand):
    help = "Libera os pedidos cujo prazo de contestação venceu."

    def handle(self, *args, **options):
        preenchidos = preencher_prazos_antigos()
        if preenchidos:
            self.stdout.write(f"{preenchidos} pedido(s) antigo(s) receberam a data-limite.")
        liberados = vencer_prazos()
        for pedido in liberados:
            self.stdout.write(f"{pedido.beneficiario.nome}: {pedido.get_estado_display()}")
        self.stdout.write(self.style.SUCCESS(f"{len(liberados)} pedido(s) liberado(s)."))

"""Comando: python manage.py verificar_trilha

Confere a trilha de auditoria inteira: recalcula o hash de cada registro,
confere o elo com o registro anterior e compara a trilha com o histórico e o
estado atual dos pedidos. Só lê. Termina com erro se achar algum problema.

Command: python manage.py verificar_trilha

Checks the whole audit trail: recomputes each record's hash, checks the link
to the previous record and compares the trail with the history and current
state of the requests. Read-only. It exits with an error if any problem is found.
"""
from django.core.management.base import BaseCommand, CommandError

from cartorio.auditoria import verificar


class Command(BaseCommand):
    help = "Verifica o hash encadeado da trilha de auditoria."

    def handle(self, *args, **options):
        resultado = verificar()
        self.stdout.write(f"Registros na trilha: {resultado.total}")
        self.stdout.write(f"Último hash: {resultado.ultimo_hash}")

        if not resultado.problemas:
            self.stdout.write(self.style.SUCCESS("Trilha íntegra: nenhum registro foi alterado ou apagado."))
            return

        for problema in resultado.problemas:
            onde = f"Registro {problema.sequencia}: " if problema.sequencia else ""
            self.stderr.write(self.style.ERROR(f"{onde}{problema.texto}"))
        raise CommandError(f"A trilha tem {len(resultado.problemas)} problema(s).")

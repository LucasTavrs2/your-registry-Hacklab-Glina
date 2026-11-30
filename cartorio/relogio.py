"""Relógio de cada caso e modo de demonstração (RF10).

Todo cálculo com data pergunta aqui que dia é hoje para o caso. Em um sistema
real a resposta é sempre a data de hoje. Em modo de demonstração, a equipe
pode adiantar o relógio de um caso para ver um prazo vencer sem esperar os
dias; os dias adiantados ficam gravados no caso e na trilha de auditoria, como
simulação (ver cartorio/contestacao.py).

Clock of each case and demo mode (RF10).

Every date calculation asks here what day today is for the case. In a real
system the answer is always today's date. In demo mode, the staff can move a
case's clock forward to watch a deadline expire without waiting; the days
moved are stored in the case and in the audit trail, as a simulation (see
cartorio/contestacao.py).
"""
from datetime import timedelta

from django.conf import settings
from django.utils import timezone


def modo_demonstracao():
    """Diz se o sistema está em modo de demonstração (ver MODO_DEMONSTRACAO em config/settings.py).

    Fora desse modo não existem o relógio de teste nem o reinício da demonstração.

    Tells whether the system is in demo mode (see MODO_DEMONSTRACAO in config/settings.py).

    Outside this mode there is no test clock and no demo reset.
    """
    return bool(getattr(settings, "MODO_DEMONSTRACAO", False))


def hoje(caso):
    """Data de hoje para o caso: a data real mais os dias adiantados no relógio de teste.

    Today's date for the case: the real date plus the days moved on the test clock.
    """
    return timezone.localdate() + timedelta(days=caso.dias_adiantados)

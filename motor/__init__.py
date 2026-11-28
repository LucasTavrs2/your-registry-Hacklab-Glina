"""Motor de regras do Cartório Digital.

Python puro: não usa Django, não acessa banco e não lê o relógio.
Recebe um caso (o JSON do contrato) e devolve um parecer.
"""
from motor.avaliacao import avaliar
from motor.regras import carregar_regras

__all__ = ["avaliar", "carregar_regras"]

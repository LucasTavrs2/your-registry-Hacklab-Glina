"""Motor de regras do Cartório Digital.

Python puro: não usa Django, não acessa banco e não lê o relógio.
Recebe um caso (o JSON do contrato) e devolve um parecer.

Rules engine of the Digital Registry.

Pure Python: no Django, no database access and no clock reads.
It receives a case (the contract JSON) and returns an opinion.
"""
from motor.avaliacao import avaliar
from motor.regras import carregar_regras
from motor.saida import calcular_saidas

__all__ = ["avaliar", "calcular_saidas", "carregar_regras"]

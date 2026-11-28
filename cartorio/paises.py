"""Países fictícios do cenário.

Costa Nova aparece na lista de propósito: ela ainda não tem arquivo de regra,
e é o exemplo de país novo que entra só com um arquivo em regras/.

Fictional countries of the scenario.

Costa Nova is listed on purpose: it has no rule file yet, and it is the
example of a new country that is added with just one file in regras/.
"""

PAISES = {
    "ALV": "Alvor",
    "BRI": "Brisa",
    "CNV": "Costa Nova",
}


def nome_do_pais(codigo):
    """Nome do país a partir do código; devolve o próprio código se não conhecer.

    Country name from its code; returns the code itself when unknown.
    """
    return PAISES.get(codigo, codigo)

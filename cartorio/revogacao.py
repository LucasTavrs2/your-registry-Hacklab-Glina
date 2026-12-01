"""Quem deixou de ser beneficiário entre duas versões do cadastro (RF12).

Este arquivo é só a comparação: não usa banco nem tela. Revogar uma indicação
é salvar uma versão nova sem aquela pessoa. A versão anterior continua
guardada, então a revogação fica no histórico.

A pessoa é reconhecida pelo nome e pela data de nascimento, como na regra que
impede o mesmo beneficiário duas vezes (ver cartorio/cadastro.py). Mudar o
nome ou a data conta como revogar uma pessoa e indicar outra. Mudar só o
percentual, o país ou o representante não é revogação.

Who stopped being a beneficiary between two registration versions (RF12).

This file is only the comparison: it uses no database and no screen. Revoking
a nomination means saving a new version without that person. The previous
version stays stored, so the revocation remains in the history.

A person is recognised by name and date of birth, as in the rule that forbids
the same beneficiary twice (see cartorio/cadastro.py). Changing the name or
the date counts as revoking one person and naming another. Changing only the
percentage, the country or the representative is not a revocation.
"""


def chave(nome, data_nascimento):
    """Identifica um beneficiário sem depender de maiúsculas nem de espaços nas pontas.

    Identifies a beneficiary regardless of letter case or surrounding spaces.
    """
    return (nome.strip().casefold(), data_nascimento)


def revogados(anteriores, novos):
    """Nomes de quem está na lista anterior e não está na nova, na ordem da anterior.

    As duas listas trazem pares (nome, data de nascimento).

    Names of those in the previous list and not in the new one, in the order of the previous list.

    Both lists carry (name, date of birth) pairs.
    """
    mantidos = {chave(nome, nascimento) for nome, nascimento in novos}
    return [nome for nome, nascimento in anteriores if chave(nome, nascimento) not in mantidos]


def em_texto(nomes):
    """Junta nomes em uma frase: "Ana", "Ana e Rui", "Ana, Rui e Leo".

    Joins names into a phrase: "Ana", "Ana e Rui", "Ana, Rui e Leo".
    """
    nomes = list(nomes)
    if len(nomes) <= 1:
        return "".join(nomes)
    return f"{', '.join(nomes[:-1])} e {nomes[-1]}"

"""Contas das pessoas de confiança que não precisam de banco (RF13).

Duas perguntas são respondidas aqui, sem banco nem tela:

- entre duas versões do cadastro, quem entrou e quem saiu;
- em um caso, as pessoas que ainda podem confirmar bastam para chegar ao
  número que a regra exige?

Calculations about the trusted people that need no database (RF13).

Two questions are answered here, with no database and no screen:

- between two registration versions, who came in and who left;
- in a case, are the people who can still confirm enough to reach the number
  the rule requires?
"""


def trocas(anteriores, novas):
    """Quem entrou e quem saiu entre duas listas de pessoas de confiança.

    As duas listas trazem pares (identificador, nome). Devolve um dicionário
    com os nomes em "entraram" e em "sairam", cada um na ordem da própria
    lista. Trocar só a ordem das mesmas pessoas não é troca.

    Who came in and who left between two lists of trusted people.

    Both lists carry (identifier, name) pairs. Returns a dict with the names
    under "entraram" (came in) and "sairam" (left), each in the order of its
    own list. Merely reordering the same people is not a change.
    """
    ids_anteriores = {identificador for identificador, _ in anteriores}
    ids_novos = {identificador for identificador, _ in novas}
    return {
        "entraram": [nome for identificador, nome in novas if identificador not in ids_anteriores],
        "sairam": [nome for identificador, nome in anteriores if identificador not in ids_novos],
    }


def houve_troca(mudanca):
    """Diz se o resultado de trocas() tem alguém entrando ou saindo.

    Tells whether the result of trocas() has anyone coming in or leaving.
    """
    return bool(mudanca["entraram"] or mudanca["sairam"])


def confirmacao_ainda_possivel(indicadas, negativas, exigidas):
    """Diz se o caso ainda pode reunir as confirmações que a regra exige.

    Cada pessoa indicada responde uma única vez. Quem respondeu "não confirmo"
    não confirma mais, então só contam as que confirmaram e as que ainda não
    responderam. Sem exigência, não há o que faltar.

    Tells whether the case can still gather the confirmations the rule requires.

    Each named person answers only once. Whoever answered "não confirmo" will
    not confirm any more, so only those who confirmed and those who have not
    answered yet count. With no requirement, nothing can be missing.
    """
    return indicadas - negativas >= exigidas

"""Combinação das regras de dois países.

Quando a estrutura e o beneficiário estão em países diferentes, vale a
exigência mais restritiva, item por item (docs/regras.md). Cada valor
devolvido vem junto com a regra de origem, para o parecer citar o país certo.

Combination of the rules of two countries.

When the structure and the beneficiary are in different countries, the
stricter requirement applies, item by item (docs/regras.md). Every returned
value comes with its source rule, so the opinion cites the right country.
"""


def combinar_regras(regra_estrutura, regra_beneficiario):
    """Devolve a regra efetiva do pedido.

    Os campos com um único valor vêm como um par (valor, regra de origem).
    "documentos" é uma lista de pares (documento, regra de origem).
    As listas de saídas trazem só o que é permitido em todos os países.

    Returns the effective rule for the request.

    Single-value fields come as a pair (value, source rule).
    "documentos" is a list of pairs (document, source rule).
    The exit lists hold only what every country allows.
    """
    # Mesmo país: só uma regra se aplica.
    # Same country: only one rule applies.
    if regra_estrutura["pais"] == regra_beneficiario["pais"]:
        aplicaveis = [regra_estrutura]
    else:
        aplicaveis = [regra_estrutura, regra_beneficiario]

    # Item 1: união das listas de documentos, sem repetir.
    # Cada documento guarda a primeira regra que o exige.
    # Item 1: union of the document lists, with no repeats.
    # Each document keeps the first rule that requires it.
    documentos = []
    vistos = set()
    for regra in aplicaveis:
        for documento in regra["documentos_exigidos"]:
            if documento not in vistos:
                vistos.add(documento)
                documentos.append((documento, regra))

    # Item 5: o recebimento é indireto se qualquer país exigir.
    # Item 5: receipt is indirect if any country requires it.
    indireto, origem_recebimento = _exige(aplicaveis, lambda r: r["recebimento"] == "indireto")

    return {
        "aplicaveis": aplicaveis,
        "documentos": documentos,
        "confirmacoes_minimas": _maior(aplicaveis, "confirmacoes_minimas"),
        "exige_revisao_analista": _exige(aplicaveis, lambda r: r["exige_revisao_analista"]),
        "prazo_contestacao_dias": _maior(aplicaveis, "prazo_contestacao_dias"),
        "recebimento": ("indireto" if indireto else "direto", origem_recebimento),
        "maioridade": _maior(aplicaveis, "maioridade"),
        "menor_exige_representante": _exige(aplicaveis, lambda r: r["menor"]["exige_representante"]),
        "menor_saidas": _em_todas(aplicaveis, lambda r: r["menor"]["saidas_permitidas"]),
        "saidas_adulto": _em_todas(aplicaveis, lambda r: r["saidas_adulto"]),
    }


def _maior(aplicaveis, campo):
    """Maior valor do campo e a regra de onde ele vem (no empate, a primeira).

    Highest value of the field and the rule it comes from (first one on a tie).
    """
    origem = max(aplicaveis, key=lambda regra: regra[campo])
    return origem[campo], origem


def _exige(aplicaveis, condicao):
    """(True, primeira regra que exige) ou (False, primeira regra da lista).

    (True, first rule that requires it) or (False, first rule in the list).
    """
    for regra in aplicaveis:
        if condicao(regra):
            return True, regra
    return False, aplicaveis[0]


def _em_todas(aplicaveis, obter):
    """Itens presentes em todas as regras, na ordem da primeira.

    Items present in every rule, in the order of the first one.
    """
    primeira = obter(aplicaveis[0])
    return [item for item in primeira if all(item in obter(regra) for regra in aplicaveis)]

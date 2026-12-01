"""Avaliação de um pedido: recebe o caso e devolve o parecer.

Função pura: não acessa banco, não lê o relógio e não altera o caso recebido.
Quem muda o estado do pedido é o núcleo, a partir da decisão devolvida aqui.

Evaluation of a request: receives the case and returns the opinion.

Pure function: no database access, no clock reads, and the case is never
changed. The core changes the request state, based on the decision returned here.
"""
from motor.conflito import combinar_regras
from motor.regras import citar, identificar

APROVA = "aprova"
NEGA = "nega"
PEDE_DOCUMENTOS = "pede_documentos"


def avaliar(caso, regras):
    """Aplica as regras das jurisdições ao caso e devolve o parecer.

    caso: dicionário no formato do contrato (ver casos/README.md).
    regras: dicionário devolvido por motor.carregar_regras().

    Applies the jurisdiction rules to the case and returns the opinion.

    caso: dict in the contract format (see casos/README.md).
    regras: dict returned by motor.carregar_regras().
    """
    beneficiario = caso["beneficiario"]
    pais_estrutura = caso["pais_estrutura"]
    pais_beneficiario = beneficiario["pais"]

    # País da estrutura sem regra é erro de configuração, não um caso de negócio.
    # A structure country with no rule is a configuration error, not a business case.
    if pais_estrutura not in regras:
        raise ValueError(f"País da estrutura sem regra cadastrada: {pais_estrutura}")
    regra_estrutura = regras[pais_estrutura]

    parecer = {
        "caso_id": caso["caso_id"],
        "beneficiario_id": beneficiario["id"],
        "decisao": None,
        "regras_aplicadas": [identificar(regra_estrutura)],
        "pendencias": [],
        "exigencias": None,
        "justificativa": [],
    }
    pendencias = parecer["pendencias"]
    justificativa = parecer["justificativa"]

    # País do beneficiário sem arquivo de regra: nega, sem tentar adivinhar.
    # Beneficiary country with no rule file: deny, with no guessing.
    if pais_beneficiario not in regras:
        parecer["decisao"] = NEGA
        justificativa.append({
            "regra": None,
            "texto": f"Não há regra cadastrada para o país {pais_beneficiario}.",
        })
        return parecer

    # Em países diferentes vale a exigência mais restritiva, item por item.
    # Across different countries the stricter requirement applies, item by item.
    efetiva = combinar_regras(regra_estrutura, regras[pais_beneficiario])
    parecer["regras_aplicadas"] = [identificar(regra) for regra in efetiva["aplicaveis"]]

    # Item 1: documentos exigidos.
    # Item 1: required documents.
    entregues = set(caso["documentos"])
    for documento, origem in efetiva["documentos"]:
        if documento not in entregues:
            ref = citar(origem, "documentos_exigidos")
            pendencias.append({"tipo": "documento", "item": documento, "regra": ref})
            justificativa.append({"regra": ref, "texto": f"Falta o documento exigido: {documento}."})

    # Item 2: confirmações de pessoas de confiança distintas.
    # Item 2: confirmations from distinct trusted people.
    minimo, origem = efetiva["confirmacoes_minimas"]
    distintas = len(set(caso["confirmacoes"]))
    if distintas < minimo:
        ref = citar(origem, "confirmacoes_minimas")
        pendencias.append({"tipo": "confirmacoes", "regra": ref})
        justificativa.append({
            "regra": ref,
            "texto": f"Há {distintas} confirmação(ões) de pessoas distintas; a regra exige {minimo}.",
        })

    # Item 3: revisão de analista.
    # Item 3: analyst review.
    negado = False
    exige_analista, origem = efetiva["exige_revisao_analista"]
    if exige_analista:
        ref = citar(origem, "exige_revisao_analista")
        revisao = caso["revisao_analista"]
        if revisao == "reprovada":
            negado = True
            justificativa.append({"regra": ref, "texto": "A revisão do analista foi reprovada."})
        elif revisao != "aprovada":
            pendencias.append({"tipo": "revisao_analista", "regra": ref})
            justificativa.append({"regra": ref, "texto": "Falta a revisão de um analista."})

    # Itens 5 a 8: quem recebe, e quais saídas são permitidas.
    # Items 5 to 8: who receives, and which exits are allowed.
    maioridade, origem_maioridade = efetiva["maioridade"]
    menor = beneficiario["idade"] < maioridade
    tem_representante = bool(beneficiario.get("representante_id"))
    if menor:
        recebimento = "representante_legal"
        saidas = list(efetiva["menor_saidas"])
        justificativa.append({
            "regra": citar(origem_maioridade, "maioridade"),
            "texto": f"A maioridade aplicável é de {maioridade} anos; o beneficiário é menor de idade.",
        })
        exige_representante, origem = efetiva["menor_exige_representante"]
        if exige_representante and not tem_representante:
            ref = citar(origem, "menor")
            pendencias.append({"tipo": "representante", "regra": ref})
            justificativa.append({
                "regra": ref,
                "texto": "Beneficiário menor de idade precisa de um representante legal cadastrado.",
            })
        elif tem_representante:
            justificativa.append({
                "regra": citar(origem, "menor"),
                "texto": "A posição fica com o representante legal, que age em nome do beneficiário menor de idade.",
            })
    else:
        recebimento, origem = efetiva["recebimento"]
        saidas = list(efetiva["saidas_adulto"])
        ref = citar(origem, "recebimento")
        if recebimento == "indireto" and not tem_representante:
            pendencias.append({"tipo": "representante", "regra": ref})
            justificativa.append({
                "regra": ref,
                "texto": "O recebimento é indireto e exige um representante local cadastrado.",
            })
        elif recebimento == "indireto":
            justificativa.append({
                "regra": ref,
                "texto": "O recebimento é indireto: a posição fica com o representante local cadastrado.",
            })
        else:
            justificativa.append({"regra": ref, "texto": "O recebimento é direto ao beneficiário."})

    prazo, origem_prazo = efetiva["prazo_contestacao_dias"]
    parecer["exigencias"] = {
        "prazo_contestacao_dias": prazo,
        "recebimento": recebimento,
        "saidas_permitidas": saidas,
    }

    # Prioridade da decisão: nega, depois pede documentos, depois aprova.
    # Decision priority: deny, then ask for documents, then approve.
    if negado:
        parecer["decisao"] = NEGA
    elif pendencias:
        parecer["decisao"] = PEDE_DOCUMENTOS
    else:
        parecer["decisao"] = APROVA
        justificativa.append({
            "regra": citar(regra_estrutura, "documentos_exigidos"),
            "texto": "Todos os documentos exigidos foram apresentados.",
        })
        justificativa.append({
            "regra": citar(origem_prazo, "prazo_contestacao_dias"),
            "texto": f"O prazo de contestação é de {prazo} dias.",
        })
    return parecer

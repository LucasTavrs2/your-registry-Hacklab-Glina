"""Avaliação de um pedido: recebe o caso e devolve o parecer.

Função pura: não acessa banco, não lê o relógio e não altera o caso recebido.
Quem muda o estado do pedido é o núcleo, a partir da decisão devolvida aqui.
"""
from motor.regras import citar, identificar

APROVA = "aprova"
NEGA = "nega"
PEDE_DOCUMENTOS = "pede_documentos"


def avaliar(caso, regras):
    """Aplica a regra da jurisdição ao caso e devolve o parecer.

    caso: dicionário no formato do contrato (ver casos/README.md).
    regras: dicionário devolvido por motor.carregar_regras().
    """
    beneficiario = caso["beneficiario"]
    pais_estrutura = caso["pais_estrutura"]
    pais_beneficiario = beneficiario["pais"]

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
    if pais_beneficiario not in regras:
        parecer["decisao"] = NEGA
        justificativa.append({
            "regra": None,
            "texto": f"Não há regra cadastrada para o país {pais_beneficiario}.",
        })
        return parecer

    regra = _regra_efetiva(regra_estrutura, regras[pais_beneficiario])

    # Item 1: documentos exigidos.
    entregues = set(caso["documentos"])
    for documento in regra["documentos_exigidos"]:
        if documento not in entregues:
            ref = citar(regra, "documentos_exigidos")
            pendencias.append({"tipo": "documento", "item": documento, "regra": ref})
            justificativa.append({"regra": ref, "texto": f"Falta o documento exigido: {documento}."})

    # Item 2: confirmações de pessoas de confiança distintas.
    distintas = len(set(caso["confirmacoes"]))
    minimo = regra["confirmacoes_minimas"]
    if distintas < minimo:
        ref = citar(regra, "confirmacoes_minimas")
        pendencias.append({"tipo": "confirmacoes", "regra": ref})
        justificativa.append({
            "regra": ref,
            "texto": f"Há {distintas} confirmação(ões) de pessoas distintas; a regra exige {minimo}.",
        })

    # Item 3: revisão de analista.
    negado = False
    if regra["exige_revisao_analista"]:
        ref = citar(regra, "exige_revisao_analista")
        revisao = caso["revisao_analista"]
        if revisao == "reprovada":
            negado = True
            justificativa.append({"regra": ref, "texto": "A revisão do analista foi reprovada."})
        elif revisao != "aprovada":
            pendencias.append({"tipo": "revisao_analista", "regra": ref})
            justificativa.append({"regra": ref, "texto": "Falta a revisão de um analista."})

    # Itens 5 a 8: quem recebe, e quais saídas são permitidas.
    menor = beneficiario["idade"] < regra["maioridade"]
    tem_representante = bool(beneficiario.get("representante_id"))
    if menor:
        recebimento = "representante_legal"
        saidas = list(regra["menor"]["saidas_permitidas"])
        if regra["menor"]["exige_representante"] and not tem_representante:
            ref = citar(regra, "menor")
            pendencias.append({"tipo": "representante", "regra": ref})
            justificativa.append({
                "regra": ref,
                "texto": "Beneficiário menor de idade precisa de um representante legal cadastrado.",
            })
    else:
        recebimento = regra["recebimento"]
        saidas = list(regra["saidas_adulto"])
        if recebimento == "indireto" and not tem_representante:
            ref = citar(regra, "recebimento")
            pendencias.append({"tipo": "representante", "regra": ref})
            justificativa.append({
                "regra": ref,
                "texto": "O recebimento é indireto e exige um representante local cadastrado.",
            })

    parecer["exigencias"] = {
        "prazo_contestacao_dias": regra["prazo_contestacao_dias"],
        "recebimento": recebimento,
        "saidas_permitidas": saidas,
    }

    if negado:
        parecer["decisao"] = NEGA
    elif pendencias:
        parecer["decisao"] = PEDE_DOCUMENTOS
    else:
        parecer["decisao"] = APROVA
        justificativa.append({
            "regra": citar(regra, "documentos_exigidos"),
            "texto": "Todos os documentos exigidos foram apresentados.",
        })
        justificativa.append({
            "regra": citar(regra, "prazo_contestacao_dias"),
            "texto": f"O prazo de contestação é de {regra['prazo_contestacao_dias']} dias.",
        })
    return parecer


def _regra_efetiva(regra_estrutura, regra_beneficiario):
    """Regra que vale para o pedido.

    Quando a estrutura e o beneficiário estão no mesmo país, é a regra desse país.
    Em países diferentes, vale a exigência mais restritiva, item por item
    (docs/regras.md). Essa combinação é a próxima tarefa do motor.
    """
    if regra_estrutura["pais"] == regra_beneficiario["pais"]:
        return regra_estrutura
    raise NotImplementedError("Conflito entre países ainda não implementado.")

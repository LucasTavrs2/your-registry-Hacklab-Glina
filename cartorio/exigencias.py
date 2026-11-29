"""Exigências de um pedido, lidas dos arquivos de regra.

É a ponte entre o núcleo e as regras: junta a regra do país da estrutura com a
do país do beneficiário, pela mesma função de conflito que o motor usa. As
telas e as condições das transições perguntam aqui o que o pedido precisa.

Requirements of a request, read from the rule files.

This is the bridge between the core and the rules: it combines the rule of
the structure's country with the rule of the beneficiary's country, through
the same conflict function the engine uses. Screens and transition conditions
ask here what the request needs.
"""
from motor import carregar_regras
from motor.conflito import combinar_regras
from motor.regras import citar


def exigencias_do_pedido(pedido):
    """Regra efetiva do pedido (ver motor/conflito.py), ou None se nenhum país tem regra.

    Se só um dos dois países tem regra cadastrada, vale a regra desse país.
    Quem decide o que fazer com um país sem regra é o motor, no parecer.

    Effective rule of the request (see motor/conflito.py), or None when
    neither country has a rule.

    If only one of the two countries has a rule on file, that country's rule
    applies. The engine decides what to do with a country that has no rule,
    in the opinion.
    """
    regras = carregar_regras()
    posicao = getattr(pedido.caso.titular, "posicao", None)
    regra_estrutura = regras.get(posicao.pais_estrutura) if posicao else None
    regra_beneficiario = regras.get(pedido.beneficiario.pais)

    if regra_estrutura and regra_beneficiario:
        return combinar_regras(regra_estrutura, regra_beneficiario)
    unica = regra_estrutura or regra_beneficiario
    return combinar_regras(unica, unica) if unica else None


def documentos_e_regras(pedido):
    """Lista de pares (tipo do documento, citação da regra que o exige).

    List of pairs (document type, citation of the rule that requires it).
    """
    exigencias = exigencias_do_pedido(pedido)
    if exigencias is None:
        return []
    return [(tipo, citar(regra, "documentos_exigidos")) for tipo, regra in exigencias["documentos"]]


def minimo_de_confirmacoes(pedido):
    """Par (quantas confirmações o pedido exige, citação da regra), ou None sem regra.

    Pair (how many confirmations the request requires, rule citation), or None
    when there is no rule.
    """
    exigencias = exigencias_do_pedido(pedido)
    if exigencias is None:
        return None
    quantidade, regra = exigencias["confirmacoes_minimas"]
    return quantidade, citar(regra, "confirmacoes_minimas")


def versao_das_regras(pedido):
    """Regras que valem para o pedido, com a versão, como "ALV v1.0, BRI v1.0".

    Primeiro o país da estrutura, depois o do beneficiário. País sem arquivo
    de regra fica de fora, e o texto sai vazio se nenhum dos dois tem regra.
    É o que a trilha de auditoria grava em cada registro do pedido.

    Rules that apply to the request, with their version, such as "ALV v1.0, BRI v1.0".

    The structure's country first, then the beneficiary's. A country with no
    rule file is left out, and the text is empty when neither has a rule.
    This is what the audit trail stores in each record of the request.
    """
    regras = carregar_regras()
    posicao = getattr(pedido.caso.titular, "posicao", None)
    paises = [posicao.pais_estrutura] if posicao else []
    if pedido.beneficiario.pais not in paises:
        paises.append(pedido.beneficiario.pais)
    return ", ".join(
        f"{regras[pais]['pais']} v{regras[pais]['versao']}" for pais in paises if pais in regras)

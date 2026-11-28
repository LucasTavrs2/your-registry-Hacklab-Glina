"""Leitura dos arquivos de regra por jurisdição (pasta regras/).

Loading of the rule files, one per jurisdiction (regras/ folder).
"""
from pathlib import Path

import yaml

PASTA_PADRAO = Path(__file__).resolve().parent.parent / "regras"

# Número do item de cada campo do arquivo de regra.
# É o que permite ao parecer citar "ALV v1.0 item 1".
# Item number of each field in the rule file.
# This is what lets the opinion cite "ALV v1.0 item 1".
ITENS = {
    "documentos_exigidos": 1,
    "confirmacoes_minimas": 2,
    "exige_revisao_analista": 3,
    "prazo_contestacao_dias": 4,
    "recebimento": 5,
    "maioridade": 6,
    "menor": 7,
    "saidas_adulto": 8,
    "penalidade_resgate": 9,
}

CAMPOS_OBRIGATORIOS = ["pais", "versao", *ITENS]


def carregar_regras(pasta=PASTA_PADRAO):
    """Lê todos os .yaml da pasta e devolve um dicionário {código do país: regra}.

    Um país novo entra só com um arquivo novo nesta pasta, sem mudar código.

    Reads every .yaml in the folder and returns a dict {country code: rule}.

    A new country is added with a new file in this folder, with no code change.
    """
    regras = {}
    for arquivo in sorted(Path(pasta).glob("*.yaml")):
        with open(arquivo, encoding="utf-8") as f:
            regra = yaml.safe_load(f)
        faltando = [campo for campo in CAMPOS_OBRIGATORIOS if campo not in regra]
        if faltando:
            raise ValueError(f"{arquivo.name}: faltam os campos {faltando}")
        regras[regra["pais"]] = regra
    return regras


def identificar(regra):
    """País e versão da regra, como aparecem em regras_aplicadas.

    Country and version of the rule, as shown in regras_aplicadas.
    """
    return {"pais": regra["pais"], "versao": regra["versao"]}


def citar(regra, campo):
    """Texto da citação de um item da regra, por exemplo 'ALV v1.0 item 1'.

    Citation text for one item of the rule, for example 'ALV v1.0 item 1'.
    """
    return f"{regra['pais']} v{regra['versao']} item {ITENS[campo]}"

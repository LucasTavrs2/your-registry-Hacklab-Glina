"""Leitura dos arquivos de regra por jurisdição (pasta regras/)."""
from pathlib import Path

import yaml

PASTA_PADRAO = Path(__file__).resolve().parent.parent / "regras"

# Número do item de cada campo do arquivo de regra.
# É o que permite ao parecer citar "ALV v1.0 item 1".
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
    """País e versão da regra, como aparecem em regras_aplicadas."""
    return {"pais": regra["pais"], "versao": regra["versao"]}


def citar(regra, campo):
    """Texto da citação de um item da regra, por exemplo 'ALV v1.0 item 1'."""
    return f"{regra['pais']} v{regra['versao']} item {ITENS[campo]}"

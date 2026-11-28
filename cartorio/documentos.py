"""Catálogo dos documentos simulados que as regras podem exigir.

Os códigos são os mesmos usados nos arquivos de regras/ e no contrato com o
motor. Nenhum arquivo de verdade é recebido: o sistema só registra que o
documento foi apresentado.

Catalog of the simulated documents the rules may require.

The codes are the same ones used in the regras/ files and in the contract with
the engine. No real file is received: the system only records that the
document was presented.
"""

DOCUMENTOS = {
    "atestado_obito": {
        "nome": "Atestado de óbito",
        "descricao": "Documento que registra o falecimento do titular.",
        "acao": "Enviar o atestado (simulado)",
    },
    "documento_identidade": {
        "nome": "Documento de identidade",
        "descricao": "Documento com foto de quem responde pelo pedido.",
        "acao": "Enviar o documento (simulado)",
    },
    "prova_facial": {
        "nome": "Prova facial",
        "descricao": "Conferência do rosto com a foto do documento de identidade.",
        "acao": "Fazer a prova facial (simulada)",
    },
    "comprovante_vinculo": {
        "nome": "Comprovante de vínculo",
        "descricao": "Documento que mostra a relação do beneficiário com o titular.",
        "acao": "Enviar o comprovante (simulado)",
    },
}

# Os dois itens que, juntos, valem como prova de identidade.
# The two items that, together, count as proof of identity.
PROVA_DE_IDENTIDADE = ("documento_identidade", "prova_facial")


def dados_do_documento(tipo):
    """Nome, descrição e texto do botão de um documento.

    Um tipo que ainda não está no catálogo (país novo, por exemplo) aparece
    com o próprio código, sem quebrar a tela.

    Name, description and button text of a document.

    A type not yet in the catalog (a new country, for example) is shown with
    its own code, without breaking the screen.
    """
    padrao = {
        "nome": tipo.replace("_", " ").capitalize(),
        "descricao": "Documento exigido pela regra do país.",
        "acao": "Enviar o documento (simulado)",
    }
    return DOCUMENTOS.get(tipo, padrao)


def nome_do_documento(tipo):
    return dados_do_documento(tipo)["nome"]

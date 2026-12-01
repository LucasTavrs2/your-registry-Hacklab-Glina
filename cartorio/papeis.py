"""Matriz de papel e ação (RF8).

Diz, para cada ação do sistema, quais papéis podem fazê-la. As 14 transições
saem da coluna "quem dispara" de cartorio/estados.py, para a matriz nunca
divergir da tabela de estados. As outras ações (telas e acontecimentos que não
são transição) estão listadas aqui.

Este arquivo não usa banco nem tela. O papel é só a primeira conferência: a
ação ainda exige o vínculo com o caso (ver cartorio/pedidos.py). Um
beneficiário pode começar a prova de identidade, mas só no próprio pedido.

Role and action matrix (RF8).

For each action in the system, it tells which roles may perform it. The 14
transitions come from the "who triggers" column in cartorio/estados.py, so the
matrix never drifts from the state table. The other actions (screens and
events that are not transitions) are listed here.

This file uses no database and no screen. The role is only the first check:
the action still requires the link to the case (see cartorio/pedidos.py). A
beneficiary may start the identity check, but only on their own request.
"""
from cartorio import estados, trilha

# Os sete papéis de pessoa, com os mesmos códigos de Usuario.Papel.
# The seven person roles, with the same codes as Usuario.Papel.
TITULAR = "titular"
BENEFICIARIO = "beneficiario"
REPRESENTANTE = "representante"
PESSOA_CONFIANCA = "pessoa_confianca"
ASSESSOR = "assessor"
ANALISTA = "analista"
AUDITOR = "auditor"

PAPEIS = (TITULAR, BENEFICIARIO, REPRESENTANTE, PESSOA_CONFIANCA, ASSESSOR, ANALISTA, AUDITOR)

# Quando quem age é o sistema, e não uma pessoa.
# When the system is acting, not a person.
SISTEMA = trilha.SISTEMA

# Equipe da estrutura de investimento, que acompanha todos os casos.
# Staff of the investment structure, who follow every case.
EQUIPE = (ASSESSOR, ANALISTA, AUDITOR)

# Papéis que cada vínculo da tabela de transições admite.
# Roles each link in the transition table admits.
PAPEIS_DO_VINCULO = {
    estados.SISTEMA: (SISTEMA,),
    estados.ASSESSOR: (ASSESSOR,),
    estados.ANALISTA: (ANALISTA,),
    estados.TITULAR: (TITULAR,),
    estados.PESSOA_CONFIANCA: (PESSOA_CONFIANCA,),
    estados.BENEFICIARIO: (BENEFICIARIO, REPRESENTANTE),
    estados.RESPONSAVEL: (BENEFICIARIO, REPRESENTANTE),
    estados.OUTRO_BENEFICIARIO: (BENEFICIARIO, REPRESENTANTE),
}

# --- Ações que não são transição / Actions that are not transitions ----------

VER_CASOS = "ver_casos"
VER_CAIXA_DE_SAIDA = "ver_caixa_de_saida"
VER_TRILHA = "ver_trilha"

OUTRAS_ACOES = {
    trilha.ALTERAR_CADASTRO: (TITULAR,),
    trilha.ENVIAR_DOCUMENTO: (BENEFICIARIO, REPRESENTANTE),
    trilha.RESPONDER_CONFIRMACAO: (PESSOA_CONFIANCA,),
    trilha.EMITIR_PARECER: (SISTEMA,),
    trilha.LIQUIDAR_SAIDA: (SISTEMA,),
    # Só o titular prova que está vivo, e só no caso aberto em nome dele.
    # Only the holder proves they are alive, and only in the case opened in their name.
    trilha.PROVA_DE_VIDA: (TITULAR,),
    # Quem recebe não se indica sozinho: o assessor cadastra o representante, e o motor avalia de novo.
    # Whoever receives does not name themselves: the advisor registers the representative, and the engine evaluates again.
    trilha.CADASTRAR_REPRESENTANTE: (ASSESSOR,),
    # Só existe em modo de demonstração. O auditor só lê, então não adianta o relógio.
    # It only exists in demo mode. The auditor only reads, so they do not move the clock.
    trilha.ADIANTAR_RELOGIO: (ASSESSOR, ANALISTA),
    VER_CASOS: EQUIPE,
    VER_CAIXA_DE_SAIDA: EQUIPE,
    VER_TRILHA: (AUDITOR,),
}

# Ações que só mostram dados. Todas as outras gravam alguma coisa.
# Actions that only show data. Every other action writes something.
SO_LEITURA = frozenset({VER_CASOS, VER_CAIXA_DE_SAIDA, VER_TRILHA})

NOMES_DAS_ACOES = {
    **dict(estados.ACOES),
    **dict(trilha.EVENTOS),
    VER_CASOS: "Ver todos os casos",
    VER_CAIXA_DE_SAIDA: "Ver a caixa de saída simulada",
    VER_TRILHA: "Ver a trilha de auditoria",
}


def _montar_matriz():
    matriz = {}
    for linha in estados.TRANSICOES:
        papeis = set()
        for vinculo in linha.quem:
            papeis.update(PAPEIS_DO_VINCULO[vinculo])
        matriz[linha.acao] = frozenset(papeis)
    for acao, papeis in OUTRAS_ACOES.items():
        matriz[acao] = frozenset(papeis)
    return matriz


# Ação -> papéis que podem fazê-la. O que não está aqui, ninguém faz.
# Action -> roles that may perform it. What is not listed here, nobody does.
MATRIZ = _montar_matriz()


def pode(papel, acao):
    """Diz se o papel pode fazer a ação. Papel ou ação desconhecidos: não pode.

    Tells whether the role may perform the action. Unknown role or action: it may not.
    """
    return papel in MATRIZ.get(acao, ())


def papeis_da_acao(acao):
    """Papéis que podem fazer a ação, na ordem de PAPEIS (com o sistema no fim).

    Roles that may perform the action, in the order of PAPEIS (with the system last).
    """
    permitidos = MATRIZ.get(acao, ())
    return [papel for papel in (*PAPEIS, SISTEMA) if papel in permitidos]


def acoes_do_papel(papel):
    """Ações que o papel pode fazer, na ordem em que aparecem na matriz.

    Actions the role may perform, in the order they appear in the matrix.
    """
    return [acao for acao, papeis in MATRIZ.items() if papel in papeis]

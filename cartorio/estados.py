"""Máquina de estados do pedido de cada beneficiário (RF7).

Este arquivo é a tabela de transições, e nada mais: não usa banco, tela nem
relógio. Qualquer combinação de estado e ação que não esteja aqui é rejeitada.
Quem aplica a tabela e grava o resultado é cartorio/pedidos.py.

State machine of each beneficiary's request (RF7).

This file is the transition table, and nothing else: it uses no database,
screen or clock. Any combination of state and action that is not listed here
is rejected. cartorio/pedidos.py applies the table and stores the result.
"""
from collections import namedtuple

# --- Estados / States --------------------------------------------------------

# "Nada" é o ponto de partida: o pedido ainda não existe.
# "Nothing" is the starting point: the request does not exist yet.
NADA = ""

EVENTO_COMUNICADO = "evento_comunicado"
EM_VERIFICACAO = "em_verificacao"
AGUARDANDO_CONFIRMACOES = "aguardando_confirmacoes"
EM_PARECER = "em_parecer"
PRAZO_CONTESTACAO = "prazo_contestacao"
REVISAO_HUMANA = "revisao_humana"
AGUARDANDO_ESCOLHA = "aguardando_escolha"
EXECUTADO = "executado"
ENCERRADO = "encerrado"

# Código e nome de cada estado, na ordem em que o pedido costuma andar.
# Code and name of each state, in the order a request usually moves.
ESTADOS = [
    (EVENTO_COMUNICADO, "Evento comunicado"),
    (EM_VERIFICACAO, "Em verificação"),
    (AGUARDANDO_CONFIRMACOES, "Aguardando confirmações"),
    (EM_PARECER, "Em parecer"),
    (PRAZO_CONTESTACAO, "Prazo de contestação"),
    (REVISAO_HUMANA, "Revisão humana"),
    (AGUARDANDO_ESCOLHA, "Aguardando escolha"),
    (EXECUTADO, "Executado"),
    (ENCERRADO, "Encerrado"),
]

# Estados finais: daqui o pedido não sai mais.
# Final states: the request never leaves them.
ESTADOS_FINAIS = (EXECUTADO, ENCERRADO)

# Estados em andamento: todos os que ainda podem ser cancelados.
# Ongoing states: every state that can still be cancelled.
ESTADOS_EM_ANDAMENTO = tuple(codigo for codigo, _ in ESTADOS if codigo not in ESTADOS_FINAIS)

# --- Ações / Actions ---------------------------------------------------------

COMUNICAR_EVENTO = "comunicar_evento"
INICIAR_VERIFICACAO = "iniciar_verificacao"
CONCLUIR_DOCUMENTOS = "concluir_documentos"
CONFIRMAR_EVENTO = "confirmar_evento"
PARECER_PEDE_DOCUMENTOS = "parecer_pede_documentos"
REGISTRAR_REVISAO = "registrar_revisao"
PARECER_APROVA = "parecer_aprova"
PARECER_NEGA = "parecer_nega"
CONTESTAR = "contestar"
PRAZO_VENCE = "prazo_vence"
REJEITAR_CONTESTACAO = "rejeitar_contestacao"
ACEITAR_CONTESTACAO = "aceitar_contestacao"
ESCOLHER_SAIDA = "escolher_saida"
CANCELAR_CASO = "cancelar_caso"

ACOES = [
    (COMUNICAR_EVENTO, "Comunicar o evento"),
    (INICIAR_VERIFICACAO, "Começar a prova de identidade"),
    (CONCLUIR_DOCUMENTOS, "Concluir envio de documentos"),
    (CONFIRMAR_EVENTO, "Confirmar o evento"),
    (PARECER_PEDE_DOCUMENTOS, "Parecer pede documentos"),
    (REGISTRAR_REVISAO, "Registrar revisão"),
    (PARECER_APROVA, "Parecer aprova"),
    (PARECER_NEGA, "Parecer nega"),
    (CONTESTAR, "Contestar"),
    (PRAZO_VENCE, "Prazo vence"),
    (REJEITAR_CONTESTACAO, "Rejeitar a contestação"),
    (ACEITAR_CONTESTACAO, "Aceitar a contestação"),
    (ESCOLHER_SAIDA, "Escolher portabilidade ou resgate"),
    (CANCELAR_CASO, "Cancelar o caso"),
]

# --- Quem dispara / Who triggers ---------------------------------------------

# O vínculo é sempre em relação ao caso, e não só o papel do perfil: a Marina
# responde pelo pedido dela, mas é "outro beneficiário" no pedido do Caio.
# The link is always relative to the case, not just the profile role: Marina
# answers for her own request, but is "another beneficiary" on Caio's request.
SISTEMA = "sistema"
ASSESSOR = "assessor"
ANALISTA = "analista"
TITULAR = "titular"
PESSOA_CONFIANCA = "pessoa_confianca"
# Qualquer beneficiário do caso, ou o representante legal de um deles.
# Any beneficiary of the case, or the legal representative of one of them.
BENEFICIARIO = "beneficiario"
# O beneficiário deste pedido, ou o representante legal dele.
# The beneficiary of this request, or their legal representative.
RESPONSAVEL = "responsavel"
# Beneficiário de outro pedido do mesmo caso, ou o representante dele.
# Beneficiary of another request in the same case, or their representative.
OUTRO_BENEFICIARIO = "outro_beneficiario"

# --- Tabela / Table ----------------------------------------------------------

Transicao = namedtuple("Transicao", "numero de para acao quem")

# As 14 linhas combinadas pelo time em 27/11 (ver docs/estados.md).
# The 14 rows agreed by the team on 2026-11-27 (see docs/estados.md).
TRANSICOES = (
    Transicao(1, NADA, EVENTO_COMUNICADO, COMUNICAR_EVENTO, (ASSESSOR, BENEFICIARIO)),
    Transicao(2, EVENTO_COMUNICADO, EM_VERIFICACAO, INICIAR_VERIFICACAO, (RESPONSAVEL,)),
    Transicao(3, EM_VERIFICACAO, AGUARDANDO_CONFIRMACOES, CONCLUIR_DOCUMENTOS, (RESPONSAVEL,)),
    Transicao(4, AGUARDANDO_CONFIRMACOES, EM_PARECER, CONFIRMAR_EVENTO, (PESSOA_CONFIANCA,)),
    Transicao(5, EM_PARECER, EM_VERIFICACAO, PARECER_PEDE_DOCUMENTOS, (SISTEMA,)),
    Transicao(6, EM_PARECER, EM_PARECER, REGISTRAR_REVISAO, (ANALISTA,)),
    Transicao(7, EM_PARECER, PRAZO_CONTESTACAO, PARECER_APROVA, (SISTEMA,)),
    Transicao(8, EM_PARECER, ENCERRADO, PARECER_NEGA, (SISTEMA,)),
    Transicao(9, PRAZO_CONTESTACAO, REVISAO_HUMANA, CONTESTAR, (OUTRO_BENEFICIARIO, ASSESSOR)),
    Transicao(10, PRAZO_CONTESTACAO, AGUARDANDO_ESCOLHA, PRAZO_VENCE, (SISTEMA,)),
    Transicao(11, REVISAO_HUMANA, AGUARDANDO_ESCOLHA, REJEITAR_CONTESTACAO, (ANALISTA,)),
    Transicao(12, REVISAO_HUMANA, ENCERRADO, ACEITAR_CONTESTACAO, (ANALISTA,)),
    Transicao(13, AGUARDANDO_ESCOLHA, EXECUTADO, ESCOLHER_SAIDA, (RESPONSAVEL,)),
    # A linha 14 vale para qualquer estado em andamento (ver ESTADOS_EM_ANDAMENTO).
    # Row 14 applies to any ongoing state (see ESTADOS_EM_ANDAMENTO).
    Transicao(14, None, ENCERRADO, CANCELAR_CASO, (TITULAR, ANALISTA)),
)

# Índice (estado atual, ação) -> linha da tabela, com a linha 14 aberta por estado.
# Index (current state, action) -> table row, with row 14 expanded per state.
_INDICE = {}
for _linha in TRANSICOES:
    _origens = ESTADOS_EM_ANDAMENTO if _linha.de is None else (_linha.de,)
    for _origem in _origens:
        _INDICE[(_origem, _linha.acao)] = _linha._replace(de=_origem)


class TransicaoInvalida(Exception):
    """A ação não existe na tabela para o estado atual do pedido.

    The action is not in the table for the request's current state.
    """

    def __init__(self, estado, acao):
        super().__init__(f"A ação '{acao}' não é permitida no estado '{estado or 'nada'}'.")
        self.estado = estado
        self.acao = acao


def transicao(estado, acao):
    """Devolve a linha da tabela para o estado e a ação, ou levanta TransicaoInvalida.

    Returns the table row for the state and action, or raises TransicaoInvalida.
    """
    try:
        return _INDICE[(estado, acao)]
    except KeyError:
        raise TransicaoInvalida(estado, acao) from None


def acoes_possiveis(estado):
    """Ações que a tabela aceita a partir de um estado.

    Actions the table accepts from a given state.
    """
    return [acao for acao, _ in ACOES if (estado, acao) in _INDICE]


def nome_do_estado(codigo):
    """Nome do estado para mostrar na tela.

    State name to show on screen.
    """
    return dict(ESTADOS).get(codigo, "Nada")

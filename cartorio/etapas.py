"""Etapas do pedido, para a tela mostrar em que ponto ele está (ver docs/estados.md).

A tabela de transições continua em cartorio/estados.py. Aqui fica só a
tradução dos estados para o trilho de etapas e para o tom do selo. É Python
puro: não usa banco, tela nem relógio.

Request steps, so the screen can show where the request stands (see docs/estados.md).

The transition table stays in cartorio/estados.py. This file only translates
the states into the step track and into the badge tone. It is plain Python:
it uses no database, screen or clock.
"""
from cartorio import estados

# Nome de cada etapa e os estados que pertencem a ela, na ordem do caminho feliz.
# A revisão humana faz parte da contestação: é o que acontece quando alguém contesta.
# Name of each step and the states that belong to it, in happy-path order.
# Human review is part of the contestation: it is what happens when someone contests.
ETAPAS = (
    ("Aviso", (estados.EVENTO_COMUNICADO,)),
    ("Verificação", (estados.EM_VERIFICACAO,)),
    ("Confirmações", (estados.AGUARDANDO_CONFIRMACOES,)),
    ("Parecer", (estados.EM_PARECER,)),
    ("Contestação", (estados.PRAZO_CONTESTACAO, estados.REVISAO_HUMANA)),
    ("Escolha", (estados.AGUARDANDO_ESCOLHA,)),
)

# Situação de uma etapa em relação ao estado atual do pedido.
# Situation of a step relative to the request's current state.
FEITA = "feita"
ATUAL = "atual"
DEPOIS = "depois"

# Tom do selo do estado: em andamento, concluído ou encerrado sem conclusão.
# Tone of the state badge: ongoing, completed or closed without completion.
TOM_ANDAMENTO = "andamento"
TOM_OK = "ok"
TOM_NEUTRO = "neutro"


def _posicao(estado):
    """Índice da etapa em que o estado está, ou None se ele não pertence a nenhuma.

    Index of the step the state is in, or None if it belongs to no step.
    """
    for indice, (_, codigos) in enumerate(ETAPAS):
        if estado in codigos:
            return indice
    return None


def etapas_do_pedido(estado):
    """Lista das etapas com a situação de cada uma, para o trilho da tela.

    Pedido executado: todas feitas. Pedido encerrado (negado ou cancelado): lista
    vazia, porque o trilho não sabe em que etapa ele parou; a tela mostra só o selo.

    List of the steps with the situation of each one, for the on-screen track.

    Executed request: every step done. Closed request (denied or cancelled):
    empty list, because the track cannot tell where it stopped; the screen
    shows only the badge.
    """
    if estado == estados.EXECUTADO:
        atual = len(ETAPAS)
    else:
        atual = _posicao(estado)
        if atual is None:
            return []
    return [
        {
            "numero": indice + 1,
            "nome": nome,
            "situacao": FEITA if indice < atual else ATUAL if indice == atual else DEPOIS,
        }
        for indice, (nome, _) in enumerate(ETAPAS)
    ]


def resumo_das_etapas(estado):
    """Frase curta com a posição no trilho, como "Etapa 2 de 6: Verificação".

    Short sentence with the position on the track, such as "Etapa 2 de 6: Verificação".
    """
    if estado == estados.EXECUTADO:
        return f"As {len(ETAPAS)} etapas foram concluídas"
    atual = _posicao(estado)
    if atual is None:
        return ""
    return f"Etapa {atual + 1} de {len(ETAPAS)}: {ETAPAS[atual][0]}"


def tom_do_estado(estado):
    """Tom do selo que mostra o estado: andamento, ok ou neutro.

    Tone of the badge that shows the state: andamento (ongoing), ok or neutro (neutral).
    """
    if estado == estados.EXECUTADO:
        return TOM_OK
    if estado in estados.ESTADOS_EM_ANDAMENTO:
        return TOM_ANDAMENTO
    return TOM_NEUTRO

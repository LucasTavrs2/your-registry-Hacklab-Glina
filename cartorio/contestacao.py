"""Prazo de contestação, contestação e revisão humana (RF10).

Depois que o parecer aprova, o pedido espera o prazo da regra efetiva antes
de seguir. Dentro do prazo, outro beneficiário do caso ou o assessor pode
contestar, com motivo, e o pedido vai para a revisão de um analista. Sem
contestação, o sistema libera o pedido quando o prazo vence.

Toda mudança de estado passa por cartorio/pedidos.py, que confere a tabela, o
papel, o vínculo e o prazo, e grava a transição na trilha de auditoria.

Contestation deadline, contestation and human review (RF10).

After the opinion approves, the request waits for the effective rule's
deadline before moving on. Within the deadline, another beneficiary of the
case or the advisor may contest, giving a reason, and the request goes to an
analyst's review. With no contestation, the system releases the request once
the deadline expires.

Every state change goes through cartorio/pedidos.py, which checks the table,
the role, the link and the deadline, and writes the transition to the audit trail.
"""
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils import timezone

from cartorio import estados, papeis, prazos, relogio, trilha
from cartorio.auditoria import registrar
from cartorio.models import Caso, Contestacao, DecisaoContestacao, Parecer, Pedido
from cartorio.pedidos import CondicaoNaoAtendida, conferir, executar

# Limite do motivo e da justificativa, para ninguém gravar um texto sem fim.
# Limit for the reason and the justification, so nobody stores an endless text.
TAMANHO_MAXIMO_DO_TEXTO = 2000

# Limites do relógio de teste: quanto adianta de cada vez e no total do caso.
# Limits of the test clock: how far it moves each time and in total for the case.
MAXIMO_DE_DIAS_POR_VEZ = 365
MAXIMO_DE_DIAS_NO_CASO = 3650


def _texto(valor, nome):
    """Texto digitado, sem espaços nas pontas, ou CondicaoNaoAtendida se estiver vazio ou longo demais.

    Typed text, trimmed, or CondicaoNaoAtendida when empty or too long.
    """
    valor = (valor or "").strip()
    if not valor:
        raise CondicaoNaoAtendida(f"Escreva {nome}.")
    if len(valor) > TAMANHO_MAXIMO_DO_TEXTO:
        raise CondicaoNaoAtendida(f"O texto passa de {TAMANHO_MAXIMO_DO_TEXTO} caracteres. Resuma {nome}.")
    return valor


# --- O prazo na tela / The deadline on screen ---------------------------------

def prazo_do_pedido(pedido, hoje=None):
    """Dados do prazo de contestação de um pedido, para a tela. None se o pedido não tem prazo gravado.

    Os dias e a citação da regra vêm do parecer que aprovou o pedido.

    Contestation deadline data of a request, for the screen. None when the
    request has no stored deadline.

    The number of days and the rule citation come from the opinion that approved the request.
    """
    limite = pedido.contestacao_ate
    if limite is None:
        return None
    hoje = hoje or relogio.hoje(pedido.caso)

    dias, regra = None, ""
    parecer = Parecer.objects.filter(pedido_id=pedido.pk, decisao="aprova").order_by("-numero").first()
    if parecer is not None:
        dias = (parecer.resultado.get("exigencias") or {}).get("prazo_contestacao_dias")
        for item in parecer.resultado.get("justificativa", []):
            if "prazo de contestação" in item.get("texto", "").lower():
                regra = item.get("regra") or ""
    return {
        "limite": limite,
        "dias": dias,
        "regra": regra,
        "restantes": prazos.dias_restantes(hoje, limite),
        "vencido": prazos.vencido(hoje, limite),
        "texto": prazos.texto_do_prazo(hoje, limite),
    }


def pode_contestar(pedido, usuario):
    """Diz se a pessoa pode contestar este pedido agora: papel, vínculo, estado e prazo.

    Tells whether the person may contest this request now: role, link, state and deadline.
    """
    try:
        conferir(pedido, estados.CONTESTAR, usuario)
    except (PermissionDenied, CondicaoNaoAtendida, estados.TransicaoInvalida):
        return False
    return True


# --- Transições 9, 11 e 12 / Transitions 9, 11 and 12 --------------------------

@transaction.atomic
def contestar(pedido, autor, motivo):
    """Transição 9: registra a contestação, com o motivo, e leva o pedido à revisão humana.

    Só dentro do prazo, e só por outro beneficiário do caso (ou o
    representante dele) ou pelo assessor. Se alguma conferência falhar, nada
    é gravado.

    Transition 9: stores the contestation, with its reason, and takes the
    request to human review.

    Only within the deadline, and only by another beneficiary of the case (or
    their representative) or by the advisor. If any check fails, nothing is stored.
    """
    motivo = _texto(motivo, "o motivo da contestação")

    # Trava o caso e depois o pedido, na mesma ordem das outras operações.
    # Locks the case and then the request, in the same order as the other operations.
    Caso.objects.select_for_update(no_key=True).get(pk=pedido.caso_id)
    travado = Pedido.objects.select_for_update(no_key=True).get(pk=pedido.pk)

    conferir(travado, estados.CONTESTAR, autor)
    Contestacao.objects.create(pedido=travado, autor=autor, motivo=motivo)
    # O motivo fica na contestação. O histórico e a trilha guardam só o fato.
    # The reason stays in the contestation. The history and the trail keep only the fact.
    return executar(travado, estados.CONTESTAR, autor, detalhe="Contestação registrada")


@transaction.atomic
def decidir(pedido, analista, aceita, justificativa):
    """Transições 11 e 12: o analista decide a contestação, sempre com justificativa.

    Aceitar encerra o pedido. Rejeitar libera o pedido para a escolha da saída.

    Transitions 11 and 12: the analyst decides the contestation, always with a justification.

    Accepting closes the request. Rejecting releases the request for the choice of exit.
    """
    justificativa = _texto(justificativa, "a justificativa da decisão")
    acao = estados.ACEITAR_CONTESTACAO if aceita else estados.REJEITAR_CONTESTACAO

    Caso.objects.select_for_update(no_key=True).get(pk=pedido.caso_id)
    travado = Pedido.objects.select_for_update(no_key=True).get(pk=pedido.pk)

    conferir(travado, acao, analista)
    contestacao = Contestacao.objects.filter(pedido_id=travado.pk).first()
    if contestacao is None:
        raise CondicaoNaoAtendida("Este pedido não tem contestação registrada.")
    DecisaoContestacao.objects.create(
        contestacao=contestacao, analista=analista, aceita=bool(aceita), justificativa=justificativa)
    return executar(travado, acao, analista,
                    detalhe="Contestação aceita" if aceita else "Contestação rejeitada")


def pedidos_aguardando_decisao():
    """Pedidos contestados que esperam a decisão de um analista, para o painel.

    Contested requests waiting for an analyst's decision, for the dashboard.
    """
    return list(
        Pedido.objects.filter(estado=estados.REVISAO_HUMANA).select_related("caso", "beneficiario"))


# --- Transição 10 / Transition 10 ---------------------------------------------

@transaction.atomic
def _vencer(pedido):
    """Libera um pedido cujo prazo passou sem contestação. Devolve o pedido, ou None se nada mudou.

    Releases a request whose deadline passed with no contestation. Returns the
    request, or None when nothing changed.
    """
    caso = Caso.objects.select_for_update(no_key=True).get(pk=pedido.caso_id)
    travado = Pedido.objects.select_for_update(no_key=True).get(pk=pedido.pk)
    limite = travado.contestacao_ate
    if travado.estado != estados.PRAZO_CONTESTACAO or limite is None:
        return None
    if not prazos.vencido(relogio.hoje(caso), limite):
        return None
    return executar(travado, estados.PRAZO_VENCE,
                    detalhe=f"Prazo encerrado em {limite:%d/%m/%Y} sem contestação")


def vencer_prazos(caso=None):
    """Transição 10 para todo pedido com o prazo vencido. Devolve a lista dos pedidos liberados.

    É o que o sistema roda todo dia (ver o comando vencer_prazos). Com caso,
    olha só os pedidos daquele caso. Rodar de novo não repete nada.

    Transition 10 for every request whose deadline has expired. Returns the
    list of released requests.

    This is what the system runs every day (see the vencer_prazos command).
    With caso, it looks only at that case's requests. Running it again repeats nothing.
    """
    pedidos = Pedido.objects.filter(estado=estados.PRAZO_CONTESTACAO)
    if caso is not None:
        pedidos = pedidos.filter(caso_id=caso.pk)
    liberados = []
    for pedido in pedidos.order_by("id"):
        liberado = _vencer(pedido)
        if liberado is not None:
            liberados.append(liberado)
    return liberados


@transaction.atomic
def preencher_prazos_antigos():
    """Grava a data-limite dos pedidos que entraram no prazo antes de o relógio existir. Devolve quantos foram.

    A data conta a partir do dia em que o parecer aprovou (transição 7). Roda
    uma vez, e rodar de novo não muda nada.

    Stores the deadline of requests that entered the period before the clock
    existed. Returns how many.

    The date counts from the day the opinion approved (transition 7). Run it
    once; running it again changes nothing.
    """
    preenchidos = 0
    antigos = Pedido.objects.select_for_update(no_key=True).filter(
        estado=estados.PRAZO_CONTESTACAO, contestacao_ate__isnull=True)
    for pedido in antigos.order_by("id"):
        aprovacao = pedido.transicoes.filter(numero=7).order_by("-id").first()
        parecer = Parecer.objects.filter(pedido_id=pedido.pk, decisao="aprova").order_by("-numero").first()
        dias = (parecer.resultado.get("exigencias") or {}).get("prazo_contestacao_dias") if parecer else None
        if aprovacao is None or dias is None:
            continue
        pedido.contestacao_ate = prazos.data_limite(timezone.localtime(aprovacao.ocorrida_em).date(), dias)
        pedido.save(update_fields=["contestacao_ate", "atualizado_em"])
        preenchidos += 1
    return preenchidos


# --- Relógio de teste / Test clock --------------------------------------------

def pode_adiantar(caso, usuario):
    """Diz se a pessoa pode adiantar o relógio de teste deste caso.

    Só em modo de demonstração, só perfil fictício da equipe e só em caso que não foi cancelado.

    Tells whether the person may move this case's test clock forward.

    Only in demo mode, only a fictional staff profile and only on a case that was not cancelled.
    """
    return (
        relogio.modo_demonstracao()
        and usuario is not None
        and getattr(usuario, "demo", False)
        and papeis.pode(usuario.papel, trilha.ADIANTAR_RELOGIO)
        and caso.cancelado_em is None
    )


def sugestao_de_dias(caso):
    """Quantos dias adiantar para vencer todos os prazos abertos do caso, ou None se não há prazo aberto.

    How many days to move forward so every open deadline in the case expires,
    or None when there is no open deadline.
    """
    hoje = relogio.hoje(caso)
    limites = caso.pedidos.filter(
        estado=estados.PRAZO_CONTESTACAO, contestacao_ate__isnull=False,
    ).values_list("contestacao_ate", flat=True)
    faltam = [prazos.dias_para_vencer(hoje, limite) for limite in limites]
    return max(faltam) if faltam else None


@transaction.atomic
def adiantar_relogio(caso, dias, autor):
    """Adianta o relógio de teste de um caso e libera os pedidos cujo prazo venceu com isso.

    É uma simulação, e fica registrada assim na trilha de auditoria. Não muda
    a data de nenhum registro: só o que o caso entende por "hoje".

    Moves a case's test clock forward and releases the requests whose
    deadline expired as a result.

    This is a simulation, and it is recorded as such in the audit trail. It
    changes no record's date: only what the case takes as "today".
    """
    if not relogio.modo_demonstracao():
        raise PermissionDenied("O relógio de teste só existe em modo de demonstração.")
    if autor is None or not autor.demo or not papeis.pode(autor.papel, trilha.ADIANTAR_RELOGIO):
        raise PermissionDenied("Este perfil não pode adiantar o relógio de teste.")
    if isinstance(dias, bool) or not isinstance(dias, int) or not 1 <= dias <= MAXIMO_DE_DIAS_POR_VEZ:
        raise CondicaoNaoAtendida(f"Informe de 1 a {MAXIMO_DE_DIAS_POR_VEZ} dias.")

    travado = Caso.objects.select_for_update(no_key=True).get(pk=caso.pk)
    if travado.cancelado_em is not None:
        raise CondicaoNaoAtendida("Este caso foi cancelado.")
    if travado.dias_adiantados + dias > MAXIMO_DE_DIAS_NO_CASO:
        raise CondicaoNaoAtendida(f"O relógio de teste de um caso adianta no máximo {MAXIMO_DE_DIAS_NO_CASO} dias.")

    # Trava todos os pedidos antes do primeiro registro na trilha (ver cartorio/auditoria.py).
    # Locks every request before the first trail record (see cartorio/auditoria.py).
    list(travado.pedidos.select_for_update(no_key=True).order_by("id"))

    travado.dias_adiantados += dias
    travado.save(update_fields=["dias_adiantados"])
    registrar(trilha.ADIANTAR_RELOGIO, ator=autor, caso=travado, dados={"dias": dias})
    vencer_prazos(travado)
    return travado

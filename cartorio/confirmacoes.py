"""Confirmação do evento pelas pessoas de confiança (RF4).

Cada pessoa indicada pelo titular responde uma vez: confirma ou não confirma.
Quando o caso reúne as confirmações que a regra exige (duas de três, em Alvor
e em Brisa), os pedidos que aguardavam seguem para o parecer.

Confirmation of the event by the trusted people (RF4).

Each person named by the holder answers once: confirms or does not confirm.
When the case gathers the confirmations the rule requires (two out of three,
in Alvor and in Brisa), the requests that were waiting move on to the opinion.
"""
from django.core.exceptions import PermissionDenied
from django.db import transaction

from cartorio import estados, papeis, trilha
from cartorio.auditoria import registrar
from cartorio.exigencias import minimo_de_confirmacoes
from cartorio.models import Caso, Confirmacao
from cartorio.parecer import emitir_parecer
from cartorio.pedidos import CondicaoNaoAtendida, conferir_quem_confirma, executar


def e_pessoa_de_confianca(caso, pessoa):
    """Diz se a pessoa foi indicada como pessoa de confiança na versão do cadastro usada no caso.

    Tells whether the person was named as a trusted person in the registration
    version used by the case.
    """
    if pessoa is None or not pessoa.is_authenticated:
        return False
    return caso.versao.pessoas_confianca.filter(usuario=pessoa).exists()


def casos_aguardando_resposta(pessoa):
    """Casos em aberto em que a pessoa foi indicada e ainda não respondeu.

    Open cases in which the person was named and has not answered yet.
    """
    return (
        Caso.objects.filter(versao__pessoas_confianca__usuario=pessoa, cancelado_em__isnull=True)
        .exclude(confirmacoes__pessoa=pessoa)
        .select_related("titular")
        .distinct()
    )


def situacao_das_confirmacoes(caso):
    """Uma linha por pessoa de confiança, com a resposta dela (ou None se está pendente).

    One row per trusted person, with their answer (or None while pending).
    """
    respostas = {resposta.pessoa_id: resposta for resposta in caso.confirmacoes.all()}
    return [
        {"pessoa": indicada.usuario, "resposta": respostas.get(indicada.usuario_id)}
        for indicada in caso.versao.pessoas_confianca.select_related("usuario")
    ]


def avancar_se_confirmado(pedido):
    """Transição 4: leva o pedido ao parecer se o caso já tem as confirmações exigidas.

    Só age em pedido que está aguardando confirmações. Quem assina a transição
    é a pessoa cuja confirmação completou o número exigido. Em seguida o motor
    de regras emite o parecer, que pode mover o pedido de novo. Devolve o
    pedido, atualizado ou como estava. Deve ser chamada com o caso já travado.

    Transition 4: takes the request to the opinion if the case already has the
    required confirmations.

    It only acts on a request that is waiting for confirmations. The
    transition is signed by the person whose confirmation completed the
    required number. Returns the request, updated or unchanged. It must be
    called with the case already locked. Right after, the rules engine issues
    the opinion, which may move the request again.
    """
    if pedido.estado != estados.AGUARDANDO_CONFIRMACOES:
        return pedido
    minimo = minimo_de_confirmacoes(pedido)
    positivas = list(
        Confirmacao.objects.filter(caso_id=pedido.caso_id, confirma=True).select_related("pessoa"))
    if minimo is None or len(positivas) < minimo[0]:
        return pedido

    quem_completou = positivas[minimo[0] - 1].pessoa
    nomes = ", ".join(resposta.pessoa.get_full_name() for resposta in positivas)
    em_parecer = executar(pedido, estados.CONFIRMAR_EVENTO, quem_completou,
                          detalhe=f"Confirmado por {nomes} ({minimo[1]})")
    # Ao entrar em parecer, o sistema chama o motor de regras na mesma operação.
    # On reaching the opinion stage, the system calls the rules engine in the same operation.
    return emitir_parecer(em_parecer)


@transaction.atomic
def responder(caso, pessoa, confirma, observacao=""):
    """Registra a resposta de uma pessoa de confiança e devolve o registro.

    Só responde quem foi indicado no cadastro usado pelo caso, uma única vez,
    e enquanto o caso está aberto. Se a resposta completar as confirmações
    exigidas, os pedidos que aguardavam seguem para o parecer.

    Records a trusted person's answer and returns the record.

    Only someone named in the registration used by the case can answer, only
    once, and only while the case is open. If the answer completes the
    required confirmations, the waiting requests move on to the opinion.
    """
    # Trava o caso: duas respostas ao mesmo tempo entram em fila, e a segunda
    # já enxerga a primeira na hora de contar.
    # Locks the case: two simultaneous answers queue up, and the second one
    # already sees the first when counting.
    travado = Caso.objects.select_for_update().get(pk=caso.pk)

    if not e_pessoa_de_confianca(travado, pessoa):
        raise PermissionDenied("Este perfil não foi indicado como pessoa de confiança neste caso.")
    if not papeis.pode(pessoa.papel, trilha.RESPONDER_CONFIRMACAO):
        raise PermissionDenied("Este papel não responde a pedidos de confirmação.")
    # Quem comunicou o falecimento, ou tem a receber no caso, não confirma.
    # Whoever reported the death, or stands to receive in the case, does not confirm.
    conferir_quem_confirma(travado, pessoa)
    if travado.cancelado_em is not None:
        raise CondicaoNaoAtendida("Este caso foi cancelado e não aceita mais respostas.")
    if Confirmacao.objects.filter(caso=travado, pessoa=pessoa).exists():
        raise CondicaoNaoAtendida("Você já respondeu sobre este caso. A resposta não pode ser alterada.")

    # Trava todos os pedidos antes do primeiro registro na trilha (ver cartorio/auditoria.py).
    # Locks every request before the first trail record (see cartorio/auditoria.py).
    pedidos = list(travado.pedidos.select_for_update().order_by("id"))

    resposta = Confirmacao.objects.create(
        caso=travado, pessoa=pessoa, confirma=bool(confirma), observacao=observacao.strip())
    # "Não confirmo" também vai para a trilha. A observação escrita pela pessoa fica só na resposta.
    # "Não confirmo" also goes into the trail. The note the person wrote stays only in the answer.
    registrar(trilha.RESPONDER_CONFIRMACAO, ator=pessoa, caso=travado,
              dados={"confirma": resposta.confirma})

    if resposta.confirma:
        for pedido in pedidos:
            if pedido.estado == estados.AGUARDANDO_CONFIRMACOES:
                avancar_se_confirmado(pedido)
    return resposta

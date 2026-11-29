"""Andamento dos casos e dos pedidos (RF7).

É o único lugar que muda o estado de um pedido. Cada mudança confere três
coisas, nesta ordem: a tabela de cartorio/estados.py aceita a ação no estado
atual, quem disparou tem o papel e o vínculo exigidos (ver
cartorio/papeis.py), e a transição fica
gravada no histórico do pedido e na trilha de auditoria (ver
cartorio/auditoria.py).

As condições que dependem de dados de outras tarefas (as duas confirmações, o
prazo de contestação, as saídas permitidas pelo parecer) entram junto com
essas tarefas, chamando as funções daqui.

Progress of cases and requests (RF7).

This is the only place that changes a request's state. Each change checks
three things, in this order: the table in cartorio/estados.py accepts the
action in the current state, whoever triggered it has the required role and
link (see cartorio/papeis.py), and the transition is written to the request
history and to the
audit trail (see cartorio/auditoria.py).

Conditions that depend on data from other tasks (the two confirmations, the
contestation deadline, the exits allowed by the opinion) arrive with those
tasks, calling the functions in this file.
"""
import unicodedata

from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from cartorio import estados, papeis
from cartorio.auditoria import registrar_transicao
from cartorio.cadastro import versao_vigente
from cartorio.exigencias import minimo_de_confirmacoes
from cartorio.mensagens import registrar_avisos, registrar_pedidos_de_confirmacao
from cartorio.models import Caso, Confirmacao, Parecer, Pedido, RegistroTransicao, Usuario

# Decisão que o motor precisa ter dado para cada transição do sistema.
# Decision the engine must have given for each system transition.
DECISAO_EXIGIDA = {
    estados.PARECER_PEDE_DOCUMENTOS: "pede_documentos",
    estados.PARECER_APROVA: "aprova",
    estados.PARECER_NEGA: "nega",
}


class CondicaoNaoAtendida(Exception):
    """A ação existe na tabela, mas uma condição dela não foi cumprida.

    The action is in the table, but one of its conditions was not met.
    """


def _vinculos(titular, versao, autor, beneficiario_id=None):
    """Vínculos de uma pessoa com um caso, nos termos da tabela de transições.

    Sem autor, quem age é o sistema. Com beneficiario_id, diz também se a
    pessoa responde por aquele pedido ou pelo pedido de outro beneficiário.

    Links between a person and a case, in the terms of the transition table.

    With no author, the system is acting. With beneficiario_id, it also tells
    whether the person answers for that request or for another beneficiary's.
    """
    if autor is None:
        return {estados.SISTEMA}

    achados = set()
    if autor.papel == Usuario.Papel.ASSESSOR:
        achados.add(estados.ASSESSOR)
    if autor.papel == Usuario.Papel.ANALISTA:
        achados.add(estados.ANALISTA)
    if autor.pk == titular.pk:
        achados.add(estados.TITULAR)

    # O representante legal age no lugar do beneficiário que representa.
    # The legal representative acts in place of the beneficiary they represent.
    for beneficiario in versao.beneficiarios.all():
        if autor.pk not in (beneficiario.usuario_id, beneficiario.representante_id):
            continue
        achados.add(estados.BENEFICIARIO)
        if beneficiario_id is not None:
            if beneficiario.pk == beneficiario_id:
                achados.add(estados.RESPONSAVEL)
            else:
                achados.add(estados.OUTRO_BENEFICIARIO)

    if versao.pessoas_confianca.filter(usuario=autor).exists():
        achados.add(estados.PESSOA_CONFIANCA)
    return achados


def vinculos(pedido, autor):
    """Vínculos de uma pessoa com um pedido (ver _vinculos).

    Links between a person and a request (see _vinculos).
    """
    caso = pedido.caso
    return _vinculos(caso.titular, caso.versao, autor, pedido.beneficiario_id)


def vinculos_no_caso(caso, autor):
    """Vínculos de uma pessoa com um caso, sem olhar um pedido específico (ver _vinculos).

    Links between a person and a case, without looking at a specific request (see _vinculos).
    """
    return _vinculos(caso.titular, caso.versao, autor)


def _conferir_autor(linha, vinculos_do_autor, autor):
    """Levanta PermissionDenied se o papel ou o vínculo do autor não serve para a linha da tabela.

    São duas conferências. Primeiro o papel, pela matriz de cartorio/papeis.py.
    Depois o vínculo com este caso: ter o papel certo não basta para agir no
    pedido de outra pessoa.

    Raises PermissionDenied when the author's role or link does not fit the table row.

    There are two checks. First the role, through the matrix in
    cartorio/papeis.py. Then the link to this case: having the right role is
    not enough to act on someone else's request.
    """
    papel = papeis.SISTEMA if autor is None else autor.papel
    if not papeis.pode(papel, linha.acao):
        raise PermissionDenied("Este papel não pode fazer esta ação.")
    if not vinculos_do_autor & set(linha.quem):
        raise PermissionDenied("Este perfil não pode fazer esta ação neste pedido.")


def conferir_quem_confirma(caso, pessoa):
    """Separação de funções: quem pede não confirma.

    Quem comunicou o falecimento não pode confirmá-lo, e quem tem a receber
    no caso (beneficiário ou representante) também não. O cadastro já impede
    essas combinações; esta conferência vale mesmo que um dado chegue errado
    ao banco.

    Separation of duties: whoever asks does not confirm.

    Whoever reported the death cannot confirm it, and neither can anyone who
    stands to receive in the case (beneficiary or representative). The
    registration already prevents these combinations; this check holds even
    if wrong data reaches the database.
    """
    if pessoa.pk == caso.comunicado_por_id:
        raise PermissionDenied("Quem comunicou o falecimento não pode confirmá-lo.")
    if estados.BENEFICIARIO in vinculos_no_caso(caso, pessoa):
        raise PermissionDenied("Beneficiário ou representante do caso não confirma o falecimento.")


def _conferir_separacao(pedido, acao, autor):
    """Separação de funções nas transições: quem pede não confirma, e quem confirma não executa.

    Separation of duties in the transitions: whoever asks does not confirm,
    and whoever confirms does not execute.
    """
    if autor is None:
        return
    if acao == estados.CONFIRMAR_EVENTO:
        conferir_quem_confirma(pedido.caso, autor)
    if acao == estados.ESCOLHER_SAIDA and Confirmacao.objects.filter(
            caso_id=pedido.caso_id, pessoa=autor).exists():
        raise PermissionDenied("Quem respondeu sobre o falecimento não executa a saída do pedido.")


def _registrar(pedido, linha, autor, detalhe=""):
    """Grava a transição no histórico do pedido e, em seguida, na trilha de auditoria.

    As duas gravações estão na mesma operação de banco: ou ficam as duas, ou nenhuma.

    Writes the transition to the request history and then to the audit trail.

    Both writes are in the same database operation: either both stay, or neither.
    """
    transicao = RegistroTransicao.objects.create(
        pedido=pedido,
        numero=linha.numero,
        de=linha.de,
        para=linha.para,
        acao=linha.acao,
        autor=autor,
        detalhe=detalhe,
    )
    registrar_transicao(transicao)
    return transicao


@transaction.atomic
def abrir_caso(titular, comunicado_por, relato=""):
    """Transição 1: comunica o evento e cria um pedido para cada beneficiário.

    Exige titular com cadastro ativo e sem outro caso em aberto. Quem comunica
    é o assessor ou um beneficiário do cadastro (ou o representante dele).
    Na mesma operação, grava o aviso de cada beneficiário na caixa de saída.

    Transition 1: reports the event and creates one request per beneficiary.

    It requires a holder with an active registration and no other open case.
    The event is reported by the advisor or by a beneficiary of the
    registration (or their representative). In the same operation, it stores
    each beneficiary's notice in the outbox.
    """
    # Trava a linha do titular: o cadastro não muda e ninguém abre outro caso no meio.
    # Locks the holder's row: the registration does not change and nobody opens another case meanwhile.
    Usuario.objects.select_for_update().get(pk=titular.pk)

    versao = versao_vigente(titular)
    if titular.papel != Usuario.Papel.TITULAR or versao is None:
        raise CondicaoNaoAtendida("Esta pessoa não tem cadastro de beneficiários ativo.")

    linha = estados.transicao(estados.NADA, estados.COMUNICAR_EVENTO)
    _conferir_autor(linha, _vinculos(titular, versao, comunicado_por), comunicado_por)

    if Caso.objects.filter(titular=titular, cancelado_em__isnull=True).exists():
        raise CondicaoNaoAtendida("Já existe um caso aberto para este titular.")

    caso = Caso.objects.create(
        titular=titular, versao=versao, comunicado_por=comunicado_por, relato=relato.strip())
    for beneficiario in versao.beneficiarios.all():
        pedido = Pedido.objects.create(caso=caso, beneficiario=beneficiario, estado=linha.para)
        _registrar(pedido, linha, comunicado_por)
    registrar_avisos(caso)
    registrar_pedidos_de_confirmacao(caso)
    return caso


def titulares_sem_caso_aberto():
    """Titulares com cadastro e sem caso em aberto: a lista que o assessor vê.

    Holders with a registration and no open case: the list the advisor sees.
    """
    com_caso_aberto = Caso.objects.filter(cancelado_em__isnull=True).values("titular_id")
    return (
        Usuario.objects.filter(papel=Usuario.Papel.TITULAR, versoes_cadastro__isnull=False)
        .exclude(pk__in=com_caso_aberto)
        .distinct()
        .order_by("first_name", "last_name")
    )


def _sem_acentos(texto):
    decomposto = unicodedata.normalize("NFKD", texto)
    limpo = "".join(letra for letra in decomposto if not unicodedata.combining(letra))
    return " ".join(limpo.casefold().split())


def localizar_titular(nome, autor):
    """Acha o titular pelo nome, mas só entre os que indicaram o autor no cadastro vigente.

    Beneficiário e representante não veem lista de titulares: digitam o nome.
    Assim, quem não sabia que foi indicado não descobre isso por esta tela.
    Devolve None se não houver exatamente um titular que combine.

    Finds the holder by name, but only among those who named the author in
    their current registration.

    Beneficiaries and representatives see no list of holders: they type the
    name. This way, someone who did not know they were named cannot find it
    out from this screen. Returns None unless exactly one holder matches.
    """
    procurado = _sem_acentos(nome)
    if not procurado:
        return None
    achados = []
    for titular in Usuario.objects.filter(papel=Usuario.Papel.TITULAR):
        if _sem_acentos(titular.get_full_name()) != procurado:
            continue
        versao = versao_vigente(titular)
        if versao is None:
            continue
        if versao.beneficiarios.filter(Q(usuario=autor) | Q(representante=autor)).exists():
            achados.append(titular)
    return achados[0] if len(achados) == 1 else None


def _exigir_confirmacoes(pedido):
    """Condição da transição 4: o caso já tem as confirmações que a regra exige.

    A conta fica aqui, junto da máquina de estados, e não na tela: nem uma
    chamada direta consegue levar o pedido ao parecer com uma confirmação só.

    Condition of transition 4: the case already has the confirmations the rule requires.

    The count lives here, next to the state machine, not on the screen: not
    even a direct call can take the request to the opinion with a single
    confirmation.
    """
    minimo = minimo_de_confirmacoes(pedido)
    recebidas = Confirmacao.objects.filter(caso_id=pedido.caso_id, confirma=True).count()
    if minimo is None:
        raise CondicaoNaoAtendida("Nenhuma regra cadastrada diz quantas confirmações este pedido exige.")
    if recebidas < minimo[0]:
        raise CondicaoNaoAtendida(
            f"O evento tem {recebidas} de {minimo[0]} confirmações exigidas ({minimo[1]}).")


def _ultimo_parecer(pedido):
    return Parecer.objects.filter(pedido_id=pedido.pk).order_by("-numero").first()


def _exigir_parecer(pedido, decisao):
    """Condição das transições 5, 7 e 8: o parecer mais recente do motor tem essa decisão.

    Nem o próprio sistema aprova, nega ou devolve um pedido sem um parecer
    gravado que diga isso.

    Condition of transitions 5, 7 and 8: the engine's latest opinion has this decision.

    Not even the system itself approves, denies or sends back a request
    without a stored opinion that says so.
    """
    parecer = _ultimo_parecer(pedido)
    if parecer is None or parecer.decisao != decisao:
        raise CondicaoNaoAtendida("Não há parecer do motor de regras com esta decisão para o pedido.")
    # O pedido só volta para a verificação se o que falta é documento.
    # The request only goes back to verification when what is missing is a document.
    if decisao == "pede_documentos" and not any(
        pendencia["tipo"] == "documento" for pendencia in parecer.resultado.get("pendencias", [])
    ):
        raise CondicaoNaoAtendida("O parecer não tem documento pendente.")


def _exigir_pendencia_de_analista(pedido):
    """Condição da transição 6: o parecer mais recente pede a revisão de um analista.

    Condition of transition 6: the latest opinion asks for an analyst's review.
    """
    parecer = _ultimo_parecer(pedido)
    pendencias = parecer.resultado.get("pendencias", []) if parecer else []
    if not any(pendencia["tipo"] == "revisao_analista" for pendencia in pendencias):
        raise CondicaoNaoAtendida("Este pedido não tem revisão de analista pendente.")


def _aplicar(pedido, acao, autor, detalhe):
    """Aplica uma linha da tabela a um pedido e grava o histórico.

    Applies one table row to a request and writes the history.
    """
    # Lê o pedido de novo, travado: duas ações ao mesmo tempo entram em fila,
    # e a segunda já enxerga o estado deixado pela primeira.
    # Reads the request again, locked: two simultaneous actions queue up, and
    # the second one already sees the state left by the first.
    travado = Pedido.objects.select_for_update().get(pk=pedido.pk)

    linha = estados.transicao(travado.estado, acao)
    _conferir_autor(linha, vinculos(travado, autor), autor)
    _conferir_separacao(travado, acao, autor)
    if acao == estados.CONFIRMAR_EVENTO:
        _exigir_confirmacoes(travado)
    if acao in DECISAO_EXIGIDA:
        _exigir_parecer(travado, DECISAO_EXIGIDA[acao])
    if acao == estados.REGISTRAR_REVISAO:
        _exigir_pendencia_de_analista(travado)

    _registrar(travado, linha, autor, detalhe)
    travado.estado = linha.para
    travado.save(update_fields=["estado", "atualizado_em"])
    return travado


@transaction.atomic
def executar(pedido, acao, autor=None, detalhe=""):
    """Executa uma ação em um pedido e devolve o pedido atualizado.

    autor=None significa que quem age é o sistema. Levanta TransicaoInvalida
    se a tabela não aceita a ação no estado atual, e PermissionDenied se o
    autor não tem o vínculo exigido.

    Runs an action on a request and returns the updated request.

    autor=None means the system is acting. Raises TransicaoInvalida when the
    table does not accept the action in the current state, and
    PermissionDenied when the author lacks the required link.
    """
    # Estas duas ações valem para o caso inteiro e têm função própria.
    # These two actions apply to the whole case and have their own functions.
    if acao == estados.COMUNICAR_EVENTO:
        raise ValueError("Use abrir_caso() para comunicar o evento.")
    if acao == estados.CANCELAR_CASO:
        raise ValueError("Use cancelar_caso() para cancelar o caso.")
    return _aplicar(pedido, acao, autor, detalhe)


@transaction.atomic
def cancelar_caso(caso, autor, motivo):
    """Transição 14: cancela o caso e encerra todos os pedidos em andamento.

    Quem cancela é o titular do caso ou o analista. Pedido já executado ou
    encerrado não é alterado.

    Transition 14: cancels the case and closes every ongoing request.

    The case is cancelled by its holder or by the analyst. A request that was
    already executed or closed is left untouched.
    """
    travado = Caso.objects.select_for_update().get(pk=caso.pk)

    linha = estados.transicao(estados.EVENTO_COMUNICADO, estados.CANCELAR_CASO)
    _conferir_autor(linha, vinculos_no_caso(travado, autor), autor)

    motivo = motivo.strip()
    if not motivo:
        raise CondicaoNaoAtendida("Informe o motivo do cancelamento.")
    if travado.cancelado_em is not None:
        raise CondicaoNaoAtendida("Este caso já foi cancelado.")

    # Trava todos os pedidos antes do primeiro registro na trilha (ver cartorio/auditoria.py).
    # Locks every request before the first trail record (see cartorio/auditoria.py).
    pedidos = list(travado.pedidos.select_for_update().order_by("id"))
    em_andamento = [pedido for pedido in pedidos if not pedido.finalizado]
    if not em_andamento:
        raise CondicaoNaoAtendida("Não há pedido em andamento neste caso.")
    for pedido in em_andamento:
        _aplicar(pedido, estados.CANCELAR_CASO, autor, motivo)

    travado.cancelado_em = timezone.now()
    travado.cancelado_por = autor
    travado.motivo_cancelamento = motivo
    travado.save(update_fields=["cancelado_em", "cancelado_por", "motivo_cancelamento"])
    return travado

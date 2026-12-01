"""Andamento dos casos e dos pedidos (RF7).

É o único lugar que muda o estado de um pedido. Cada mudança confere três
coisas, nesta ordem: a tabela de cartorio/estados.py aceita a ação no estado
atual, quem disparou tem o papel e o vínculo exigidos (ver
cartorio/papeis.py), e a transição fica
gravada no histórico do pedido e na trilha de auditoria (ver
cartorio/auditoria.py).

As condições de cada transição também ficam aqui: as confirmações exigidas, o
parecer do motor de regras, o prazo de contestação (RF10), as saídas que o
parecer permite (RF11) e a prova de vida do titular que cancela o caso (RF12).

Progress of cases and requests (RF7).

This is the only place that changes a request's state. Each change checks
three things, in this order: the table in cartorio/estados.py accepts the
action in the current state, whoever triggered it has the required role and
link (see cartorio/papeis.py), and the transition is written to the request
history and to the
audit trail (see cartorio/auditoria.py).

The conditions of each transition live here too: the required confirmations,
the rules engine's opinion, the contestation deadline (RF10), the exits the
opinion allows (RF11) and the proof of life of a holder cancelling the case (RF12).
"""
import unicodedata

from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from cartorio import estados, papeis, prazos, relogio
from cartorio.auditoria import registrar_transicao
from cartorio.cadastro import versao_vigente
from cartorio.exigencias import minimo_de_confirmacoes
from cartorio.mensagens import (
    registrar_avisos,
    registrar_avisos_de_cancelamento,
    registrar_pedidos_de_confirmacao,
)
from cartorio.models import (
    Caso,
    Confirmacao,
    Contestacao,
    DecisaoContestacao,
    Parecer,
    Pedido,
    ProvaDeVida,
    RegistroTransicao,
    RepresentanteDoPedido,
    Saida,
    Usuario,
)

# Tamanho máximo do motivo de um cancelamento.
# Maximum length of a cancellation reason.
TAMANHO_MAXIMO_DO_MOTIVO = 2000

# Decisão que o motor precisa ter dado para cada transição do sistema.
# Decision the engine must have given for each system transition.
DECISAO_EXIGIDA = {
    estados.PARECER_PEDE_DOCUMENTOS: "pede_documentos",
    estados.PARECER_APROVA: "aprova",
    estados.PARECER_NEGA: "nega",
}

# O que o analista precisa ter registrado para cada decisão sobre a contestação: aceita ou não.
# What the analyst must have recorded for each decision on the contestation: accepted or not.
DECISAO_DA_CONTESTACAO = {
    estados.ACEITAR_CONTESTACAO: True,
    estados.REJEITAR_CONTESTACAO: False,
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
    achados = _vinculos(caso.titular, caso.versao, autor, pedido.beneficiario_id)
    # RF14: o representante cadastrado no pedido age no lugar do beneficiário, como o do cadastro.
    # Nos outros pedidos do mesmo caso, ele conta como "outro beneficiário".
    # RF14: the representative registered on the request acts in place of the beneficiary, like the
    # one in the registration. On the other requests of the same case, they count as "other beneficiary".
    for pedido_id in _pedidos_que_representa(caso, autor):
        achados.add(estados.BENEFICIARIO)
        achados.add(estados.RESPONSAVEL if pedido_id == pedido.pk else estados.OUTRO_BENEFICIARIO)
    return achados


def _pedidos_que_representa(caso, autor):
    """Pedidos do caso em que a pessoa foi cadastrada como representante (ver cartorio/representantes.py).

    Requests of the case on which the person was registered as representative (see cartorio/representantes.py).
    """
    if autor is None or autor.papel != Usuario.Papel.REPRESENTANTE:
        return []
    return list(
        RepresentanteDoPedido.objects.filter(pedido__caso_id=caso.pk, representante_id=autor.pk)
        .values_list("pedido_id", flat=True))


def vinculos_no_caso(caso, autor):
    """Vínculos de uma pessoa com um caso, sem olhar um pedido específico (ver _vinculos).

    Links between a person and a case, without looking at a specific request (see _vinculos).
    """
    achados = _vinculos(caso.titular, caso.versao, autor)
    if _pedidos_que_representa(caso, autor):
        achados.add(estados.BENEFICIARIO)
    return achados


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
    # Um representante de dois beneficiários do mesmo caso é "outro beneficiário"
    # e também responde por este pedido: não pode contestá-lo.
    # A representative of two beneficiaries in the same case is "another
    # beneficiary" and also answers for this request: they cannot contest it.
    if acao == estados.CONTESTAR and estados.RESPONSAVEL in vinculos(pedido, autor):
        raise PermissionDenied("Ninguém contesta o próprio pedido.")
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
    Usuario.objects.select_for_update(no_key=True).get(pk=titular.pk)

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


def data_limite_da_contestacao(pedido):
    """Último dia para contestar um pedido aprovado hoje, pela regra efetiva do parecer.

    O prazo em dias vem do parecer que aprovou o pedido, e o dia de hoje vem
    do relógio do caso. Sem parecer com esse dado, devolve None.

    Last day to contest a request approved today, by the opinion's effective rule.

    The number of days comes from the opinion that approved the request, and
    today's date comes from the case's clock. With no opinion carrying that
    data, it returns None.
    """
    parecer = _ultimo_parecer(pedido)
    exigencias = parecer.resultado.get("exigencias") if parecer else None
    if not exigencias or "prazo_contestacao_dias" not in exigencias:
        return None
    return prazos.data_limite(relogio.hoje(pedido.caso), exigencias["prazo_contestacao_dias"])


def _exigir_prazo_aberto(pedido):
    """Condição da transição 9: a contestação chega dentro do prazo.

    Condition of transition 9: the contestation arrives within the deadline.
    """
    limite = pedido.contestacao_ate
    if limite is None:
        raise CondicaoNaoAtendida("Este pedido não tem prazo de contestação registrado.")
    if prazos.vencido(relogio.hoje(pedido.caso), limite):
        raise CondicaoNaoAtendida(f"O prazo de contestação terminou em {limite:%d/%m/%Y}.")


def _exigir_prazo_vencido(pedido):
    """Condição da transição 10: o prazo de contestação já passou.

    Nem o próprio sistema libera o pedido antes da data-limite.

    Condition of transition 10: the contestation deadline has passed.

    Not even the system itself releases the request before the deadline.
    """
    limite = pedido.contestacao_ate
    if limite is None:
        raise CondicaoNaoAtendida("Este pedido não tem prazo de contestação registrado.")
    if not prazos.vencido(relogio.hoje(pedido.caso), limite):
        raise CondicaoNaoAtendida(f"O prazo de contestação vai até {limite:%d/%m/%Y}.")


def _exigir_contestacao_registrada(pedido):
    """Condição da transição 9: a contestação, com o motivo, já está gravada.

    Quem grava é cartorio/contestacao.py. Uma chamada direta, sem motivo, é recusada.

    Condition of transition 9: the contestation, with its reason, is already stored.

    cartorio/contestacao.py stores it. A direct call, with no reason, is refused.
    """
    if not Contestacao.objects.filter(pedido_id=pedido.pk).exists():
        raise CondicaoNaoAtendida("A contestação precisa ser registrada com o motivo.")


def _exigir_decisao_registrada(pedido, aceita):
    """Condição das transições 11 e 12: a decisão do analista, com a justificativa, já está gravada.

    Condition of transitions 11 and 12: the analyst's decision, with its justification, is already stored.
    """
    if not DecisaoContestacao.objects.filter(contestacao__pedido_id=pedido.pk, aceita=aceita).exists():
        raise CondicaoNaoAtendida("A decisão sobre a contestação precisa ser registrada com a justificativa.")


def saidas_do_parecer(pedido):
    """Saídas que o parecer que aprovou o pedido permite, como ["portabilidade", "resgate"].

    Lista vazia se o parecer mais recente não aprova o pedido. Beneficiário
    menor de idade, por exemplo, só tem a portabilidade.

    Exits allowed by the opinion that approved the request, such as ["portabilidade", "resgate"].

    Empty list when the latest opinion does not approve the request. An
    underage beneficiary, for example, only has portability.
    """
    parecer = _ultimo_parecer(pedido)
    if parecer is None or parecer.decisao != "aprova":
        return []
    return list((parecer.resultado.get("exigencias") or {}).get("saidas_permitidas", []))


def _exigir_saida_registrada(pedido):
    """Condição da transição 13: a saída está gravada, com a conta, e o parecer a permite.

    Quem grava é cartorio/saidas.py. Nem uma chamada direta executa uma saída
    que o parecer não permite, ou sem a conta registrada.

    Condition of transition 13: the exit is stored, with its calculation, and the opinion allows it.

    cartorio/saidas.py stores it. Not even a direct call executes an exit the
    opinion does not allow, or one with no recorded calculation.
    """
    saida = Saida.objects.filter(pedido_id=pedido.pk).first()
    if saida is None:
        raise CondicaoNaoAtendida("A saída precisa ser escolhida e registrada com a conta.")
    if saida.tipo not in saidas_do_parecer(pedido):
        raise CondicaoNaoAtendida("O parecer deste pedido não permite esta saída.")


def _conferir(pedido, acao, autor):
    """Confere tudo o que a ação exige e devolve a linha da tabela. Não grava nada.

    A ordem é sempre a mesma: a tabela de estados, o papel e o vínculo de
    quem age, a separação de funções e, por fim, as condições da transição.

    Checks everything the action requires and returns the table row. It writes nothing.

    The order is always the same: the state table, the role and link of
    whoever acts, the separation of duties and, last, the transition's conditions.
    """
    linha = estados.transicao(pedido.estado, acao)
    _conferir_autor(linha, vinculos(pedido, autor), autor)
    _conferir_separacao(pedido, acao, autor)
    if acao == estados.CONFIRMAR_EVENTO:
        _exigir_confirmacoes(pedido)
    if acao in DECISAO_EXIGIDA:
        _exigir_parecer(pedido, DECISAO_EXIGIDA[acao])
    if acao == estados.REGISTRAR_REVISAO:
        _exigir_pendencia_de_analista(pedido)
    if acao == estados.CONTESTAR:
        _exigir_prazo_aberto(pedido)
    if acao == estados.PRAZO_VENCE:
        _exigir_prazo_vencido(pedido)
    return linha


def conferir(pedido, acao, autor=None):
    """Diz se a ação pode ser feita agora, sem gravar nada. Levanta a mesma recusa de executar().

    Serve para a tela saber se mostra um botão e para conferir antes de gravar
    o motivo de uma contestação.

    Tells whether the action can be performed now, writing nothing. It raises
    the same refusal as executar().

    It lets the screen decide whether to show a button and lets a
    contestation be checked before its reason is stored.
    """
    return _conferir(pedido, acao, autor)


def _aplicar(pedido, acao, autor, detalhe):
    """Aplica uma linha da tabela a um pedido e grava o histórico.

    Applies one table row to a request and writes the history.
    """
    # Lê o pedido de novo, travado: duas ações ao mesmo tempo entram em fila,
    # e a segunda já enxerga o estado deixado pela primeira.
    # Reads the request again, locked: two simultaneous actions queue up, and
    # the second one already sees the state left by the first.
    # no_key=True: a trava não segura a gravação da trilha, que só confere se o pedido existe (ver cartorio/auditoria.py).
    # no_key=True: the lock does not hold back the trail write, which only checks that the request exists (see cartorio/auditoria.py).
    travado = Pedido.objects.select_for_update(no_key=True).get(pk=pedido.pk)

    linha = _conferir(travado, acao, autor)
    if acao == estados.CONTESTAR:
        _exigir_contestacao_registrada(travado)
    if acao in DECISAO_DA_CONTESTACAO:
        _exigir_decisao_registrada(travado, DECISAO_DA_CONTESTACAO[acao])
    if acao == estados.ESCOLHER_SAIDA:
        _exigir_saida_registrada(travado)

    campos = ["estado", "atualizado_em"]
    # Ao aprovar, o sistema grava até que dia o pedido pode ser contestado.
    # On approval, the system stores the last day on which the request can be contested.
    if acao == estados.PARECER_APROVA:
        travado.contestacao_ate = data_limite_da_contestacao(travado)
        campos.append("contestacao_ate")

    _registrar(travado, linha, autor, detalhe)
    travado.estado = linha.para
    travado.save(update_fields=campos)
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


def _exigir_prova_de_vida(caso):
    """Condição da transição 14 quando quem cancela é o titular: a prova de vida está gravada.

    Quem grava é cartorio/cancelamento.py. Nem uma chamada direta cancela o
    caso em nome do titular sem a prova registrada.

    Condition of transition 14 when the holder is the one cancelling: the proof of life is stored.

    cartorio/cancelamento.py stores it. Not even a direct call cancels the
    case on the holder's behalf without the recorded proof.
    """
    if not ProvaDeVida.objects.filter(caso_id=caso.pk, titular_id=caso.titular_id).exists():
        raise CondicaoNaoAtendida("O titular só cancela o caso depois de fazer a prova de vida.")


@transaction.atomic
def cancelar_caso(caso, autor, motivo):
    """Transição 14: cancela o caso e encerra todos os pedidos em andamento.

    Quem cancela é o titular do caso, depois da prova de vida, ou o analista.
    Os dois informam o motivo. Pedido já executado ou encerrado não é
    alterado. Na mesma operação, grava na caixa de saída o aviso de
    cancelamento de cada pedido encerrado, sem o motivo.

    Transition 14: cancels the case and closes every ongoing request.

    The case is cancelled by its holder, after the proof of life, or by the
    analyst. Both give the reason. A request that was already executed or
    closed is left untouched. In the same operation, it stores in the outbox
    the cancellation notice of each closed request, without the reason.
    """
    travado = Caso.objects.select_for_update(no_key=True).get(pk=caso.pk)

    linha = estados.transicao(estados.EVENTO_COMUNICADO, estados.CANCELAR_CASO)
    _conferir_autor(linha, vinculos_no_caso(travado, autor), autor)

    motivo = motivo.strip()
    if not motivo:
        raise CondicaoNaoAtendida("Informe o motivo do cancelamento.")
    if len(motivo) > TAMANHO_MAXIMO_DO_MOTIVO:
        raise CondicaoNaoAtendida(
            f"O motivo do cancelamento pode ter até {TAMANHO_MAXIMO_DO_MOTIVO} caracteres.")
    if travado.cancelado_em is not None:
        raise CondicaoNaoAtendida("Este caso já foi cancelado.")
    if autor.pk == travado.titular_id:
        _exigir_prova_de_vida(travado)

    # Trava todos os pedidos antes do primeiro registro na trilha (ver cartorio/auditoria.py).
    # Locks every request before the first trail record (see cartorio/auditoria.py).
    pedidos = list(travado.pedidos.select_for_update(no_key=True).order_by("id"))
    em_andamento = [pedido for pedido in pedidos if not pedido.finalizado]
    if not em_andamento:
        raise CondicaoNaoAtendida("Não há pedido em andamento neste caso.")
    for pedido in em_andamento:
        _aplicar(pedido, estados.CANCELAR_CASO, autor, motivo)

    travado.cancelado_em = timezone.now()
    travado.cancelado_por = autor
    travado.motivo_cancelamento = motivo
    travado.save(update_fields=["cancelado_em", "cancelado_por", "motivo_cancelamento"])
    registrar_avisos_de_cancelamento(travado, em_andamento)
    return travado

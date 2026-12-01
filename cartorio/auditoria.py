"""Trilha de auditoria: gravação e verificação (RF6).

É o único lugar que grava na trilha. Cada acontecimento vira um registro novo
no fim da cadeia, na mesma operação de banco do acontecimento: se a transição
é desfeita, o registro dela também é. A conta do hash fica em cartorio/trilha.py.

Para duas gravações ao mesmo tempo não usarem a mesma posição, a trilha tem
uma trava própria. Ela é sempre a última trava de cada operação: quem mexe em
vários pedidos trava todos antes de gravar o primeiro registro.

Cada registro aponta para o caso, o pedido e quem agiu. Ao gravar, o
PostgreSQL confere se essas linhas existem e, para isso, pega nelas uma trava
leve. Essa trava leve espera por select_for_update() comum, e aí a trilha
deixaria de ser a última trava: duas operações podiam ficar uma esperando a
outra. Por isso toda trava de linha do sistema usa
select_for_update(no_key=True), que impede duas alterações ao mesmo tempo e
deixa essa conferência passar (ver tests/test_travas.py e
tests/test_concorrencia.py).

Audit trail: writing and verification (RF6).

This is the only place that writes to the trail. Each event becomes a new
record at the end of the chain, in the same database operation as the event:
if the transition is rolled back, so is its record. The hash calculation
lives in cartorio/trilha.py.

So that two simultaneous writes never take the same position, the trail has
its own lock. It is always the last lock of each operation: code that touches
several requests locks all of them before writing the first record.

Each record points to the case, the request and whoever acted. When writing,
PostgreSQL checks that those rows exist and, to do so, takes a light lock on
them. That light lock waits for a plain select_for_update(), and then the
trail would no longer be the last lock: two operations could end up waiting
for each other. That is why every row lock in the system uses
select_for_update(no_key=True), which prevents two simultaneous changes and
lets that check through (see tests/test_travas.py and
tests/test_concorrencia.py).
"""
from collections import namedtuple

from django.db import connection, transaction
from django.utils import timezone

from cartorio import estados, trilha
from cartorio.exigencias import versao_das_regras
from cartorio.models import Pedido, RegistroAuditoria, RegistroTransicao

# Número que identifica a trava da trilha no PostgreSQL. Só precisa ser sempre o mesmo.
# Number that identifies the trail lock in PostgreSQL. It only needs to be always the same.
CHAVE_DA_TRAVA = 620261128

# Papel gravado para uma conta que não tem papel no cartório (administração).
# Role stored for an account with no role in the registry (administration).
SEM_PAPEL = "sem_papel"


def _travar_trilha():
    """Põe em fila quem quer gravar na trilha, até o fim da operação de banco.

    No PostgreSQL é uma trava consultiva, que não depende de linha nenhuma e
    por isso funciona também com a trilha vazia. Outros bancos, como o SQLite,
    já deixam um só gravar por vez.

    Queues whoever wants to write to the trail, until the database operation ends.

    On PostgreSQL this is an advisory lock, which depends on no row and so
    also works with an empty trail. Other databases, such as SQLite, already
    let only one writer in at a time.
    """
    if connection.vendor == "postgresql":
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(%s)", [CHAVE_DA_TRAVA])


@transaction.atomic
def registrar(acao, ator=None, caso=None, pedido=None, estado_anterior="", estado_novo="",
              dados=None, instante=None):
    """Acrescenta um registro ao fim da trilha e devolve esse registro.

    ator=None significa que quem age é o sistema. Com pedido, o caso e a
    versão das regras são preenchidos a partir dele. dados só aceita as chaves
    de trilha.CHAVES_PERMITIDAS.

    Appends a record to the end of the trail and returns it.

    ator=None means the system is acting. With pedido, the case and the rules
    version are filled in from it. dados only accepts the keys in
    trilha.CHAVES_PERMITIDAS.
    """
    dados = trilha.conferir_dados(dados or {})
    if ator is None:
        papel = trilha.SISTEMA
    else:
        papel = ator.papel or SEM_PAPEL

    caso_id = caso.pk if caso is not None else None
    versao_regra = ""
    if pedido is not None:
        caso_id = pedido.caso_id
        versao_regra = versao_das_regras(pedido)

    # Daqui até o fim da operação, só esta gravação mexe no fim da cadeia.
    # From here to the end of the operation, only this write touches the end of the chain.
    _travar_trilha()
    ultimo = RegistroAuditoria.objects.order_by("-sequencia").first()

    registro = RegistroAuditoria(
        sequencia=(ultimo.sequencia if ultimo else 0) + 1,
        ocorrido_em=instante or timezone.now(),
        caso_id=caso_id,
        pedido=pedido,
        ator=ator,
        papel=papel,
        acao=acao,
        estado_anterior=estado_anterior,
        estado_novo=estado_novo,
        versao_regra=versao_regra,
        dados=dados,
        hash_anterior=ultimo.hash_registro if ultimo else trilha.GENESE,
    )
    registro.hash_registro = trilha.calcular_hash(registro.hash_anterior, registro.conteudo())
    registro.save()
    return registro


def registrar_transicao(transicao):
    """Grava na trilha uma transição que acabou de entrar no histórico do pedido.

    O instante é o mesmo do histórico, para os dois registros poderem ser
    comparados depois, na verificação.

    Writes to the trail a transition that has just entered the request history.

    The instant is the same as in the history, so the two records can be
    compared later, during verification.
    """
    return registrar(
        acao=transicao.acao,
        ator=transicao.autor,
        pedido=transicao.pedido,
        estado_anterior=transicao.de,
        estado_novo=transicao.para,
        dados={"linha": transicao.numero},
        instante=transicao.ocorrida_em,
    )


# --- Verificação / Verification ----------------------------------------------

Resultado = namedtuple("Resultado", "total problemas ultimo_hash")

_ACOES_DE_TRANSICAO = frozenset(codigo for codigo, _ in estados.ACOES)


def _chave(pedido_id, linha, instante):
    # Uma transição e o registro dela na trilha têm o mesmo pedido, a mesma linha e o mesmo instante.
    # A transition and its trail record share the same request, the same row and the same instant.
    return (pedido_id, linha, trilha.formatar_instante(instante))


def _comparar_com_o_historico(registros):
    """Confere a trilha contra o histórico e o estado atual dos pedidos.

    A cadeia sozinha não mostra que os últimos registros foram apagados. O
    histórico dos pedidos mostra: toda transição tem que estar na trilha, com
    os mesmos dados, e o estado de cada pedido tem que ser o da última
    transição dele.

    Checks the trail against the history and the current state of the requests.

    The chain alone does not show that the last records were deleted. The
    request history does: every transition must be in the trail, with the
    same data, and each request's state must be that of its last transition.
    """
    problemas = []
    na_trilha = {}
    ultima = {}
    for registro in registros:
        if registro.acao not in _ACOES_DE_TRANSICAO or registro.pedido_id is None:
            continue
        chave = _chave(registro.pedido_id, registro.dados.get("linha"), registro.ocorrido_em)
        na_trilha[chave] = registro
        # A última transição é a de instante mais recente: um histórico importado
        # depois (ver importar_historico) entra no fim da cadeia com instante antigo.
        # The last transition is the one with the latest instant: a history imported
        # later (see importar_historico) joins the end of the chain with an old instant.
        anterior = ultima.get(registro.pedido_id)
        if anterior is None or registro.ocorrido_em >= anterior.ocorrido_em:
            ultima[registro.pedido_id] = registro

    no_historico = set()
    for transicao in RegistroTransicao.objects.order_by("id"):
        chave = _chave(transicao.pedido_id, transicao.numero, transicao.ocorrida_em)
        no_historico.add(chave)
        registro = na_trilha.get(chave)
        if registro is None:
            problemas.append(trilha.Problema(
                None,
                f"A transição '{transicao.nome_acao}' do pedido {transicao.pedido_id} está no "
                "histórico, mas não está na trilha."))
        elif (registro.acao, registro.estado_anterior, registro.estado_novo, registro.ator_id) != (
                transicao.acao, transicao.de, transicao.para, transicao.autor_id):
            problemas.append(trilha.Problema(
                registro.sequencia,
                f"O histórico do pedido {transicao.pedido_id} não bate com a trilha "
                f"na transição '{transicao.nome_acao}'."))

    for chave, registro in na_trilha.items():
        if chave not in no_historico:
            problemas.append(trilha.Problema(
                registro.sequencia,
                f"A trilha registra uma transição do pedido {registro.pedido_id} que não está mais no histórico."))

    for pedido_id, estado in Pedido.objects.values_list("id", "estado"):
        registro = ultima.get(pedido_id)
        if registro is not None and registro.estado_novo != estado:
            problemas.append(trilha.Problema(
                None,
                f"O pedido {pedido_id} está em '{estados.nome_do_estado(estado)}', mas a última "
                f"transição na trilha o deixou em '{registro.nome_estado_novo}'."))
    return problemas


def verificar():
    """Verifica a trilha inteira e devolve o total de registros, os problemas e o último hash.

    Lista de problemas vazia significa trilha íntegra. Só lê: não grava nada.

    Checks the whole trail and returns the record count, the problems and the last hash.

    An empty problem list means an intact trail. It only reads: nothing is written.
    """
    registros = list(RegistroAuditoria.objects.order_by("sequencia"))
    problemas = trilha.verificar_cadeia(
        {
            "sequencia": registro.sequencia,
            "hash_anterior": registro.hash_anterior,
            "hash": registro.hash_registro,
            "conteudo": registro.conteudo(),
        }
        for registro in registros
    )
    problemas += _comparar_com_o_historico(registros)
    ultimo_hash = registros[-1].hash_registro if registros else trilha.GENESE
    return Resultado(len(registros), problemas, ultimo_hash)


@transaction.atomic
def importar_historico():
    """Grava na trilha as transições do histórico que ainda não estão nela, e devolve quantas foram.

    Serve para um banco que já tinha casos antes de a trilha existir. Roda
    uma vez, e rodar de novo não repete nada.

    Writes to the trail the history transitions that are not in it yet, and returns how many.

    It is meant for a database that already had cases before the trail
    existed. Run it once; running it again repeats nothing.
    """
    ja_gravadas = {
        _chave(registro.pedido_id, registro.dados.get("linha"), registro.ocorrido_em)
        for registro in RegistroAuditoria.objects.filter(acao__in=_ACOES_DE_TRANSICAO)
    }
    importadas = 0
    transicoes = RegistroTransicao.objects.select_related("pedido__caso__titular", "pedido__beneficiario", "autor")
    for transicao in transicoes.order_by("id"):
        if _chave(transicao.pedido_id, transicao.numero, transicao.ocorrida_em) not in ja_gravadas:
            registrar_transicao(transicao)
            importadas += 1
    return importadas

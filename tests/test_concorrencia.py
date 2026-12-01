"""Testes de concorrência (RF16): duas ações ao mesmo tempo nunca deixam o caso inconsistente.

Cada teste solta as ações em threads que largam juntas, cada uma com a
própria conexão, em um banco PostgreSQL de verdade. Por isso os testes gravam
de fato no banco (transaction=True) em vez de desfazer tudo no fim.

O que segura a consistência é a ordem das travas do núcleo: primeiro o caso,
depois os pedidos e, por último, a trilha de auditoria. Aqui isso é conferido
pelo resultado, e a verificação da trilha passa no fim de cada teste.

Cada teste roda algumas vezes seguidas, porque uma corrida pode dar certo por
sorte em uma rodada só.

Concurrency tests (RF16): two actions at once never leave the case inconsistent.

Each test releases the actions in threads that start together, each with its
own connection, on a real PostgreSQL database. That is why the tests really
write to the database (transaction=True) instead of rolling everything back.

What keeps things consistent is the core's lock order: first the case, then
the requests and, last, the audit trail. Here this is checked by the outcome,
and the trail verification passes at the end of every test.

Each test runs a few times in a row, because a race can go right by luck in
a single round.
"""
import threading
from types import SimpleNamespace

import pytest
from django.core.management import call_command
from django.db import connection

from cartorio import estados as e
from cartorio import trilha
from cartorio.auditoria import registrar, verificar
from cartorio.cancelamento import cancelar_com_prova_de_vida
from cartorio.confirmacoes import responder
from cartorio.contestacao import adiantar_relogio, contestar, vencer_prazos
from cartorio.models import (
    Caso,
    Confirmacao,
    Contestacao,
    Parecer,
    Pedido,
    RegistroAuditoria,
    Saida,
    Usuario,
)
from cartorio.pedidos import CondicaoNaoAtendida, abrir_caso, cancelar_caso, executar
from cartorio.saidas import escolher_saida
from cartorio.verificacao import concluir_envio, enviar_documento

pytestmark = pytest.mark.django_db(transaction=True)

DOCUMENTOS_DE_ALVOR = ["atestado_obito", "documento_identidade", "prova_facial"]

# Quantas vezes seguidas cada teste roda.
# How many times in a row each test runs.
RODADAS = range(3)

# Tempo máximo, em segundos, que uma thread espera por uma trava ou pelo fim do teste.
# Sem ele, um erro de ordem de travas deixaria a bateria de testes parada.
# Maximum time, in seconds, a thread waits for a lock or for the test to end.
# Without it, a lock-order mistake would leave the test run hanging.
ESPERA = 20


def _ao_mesmo_tempo(*acoes):
    """Roda as ações em threads que largam juntas e devolve, na ordem, ("ok", resultado) ou ("erro", exceção).

    Cada thread abre a própria conexão antes da largada e a fecha no fim.

    Runs the actions in threads that start together and returns, in order,
    ("ok", result) or ("erro", exception).

    Each thread opens its own connection before the start and closes it at the end.
    """
    largada = threading.Barrier(len(acoes))
    resultados = [None] * len(acoes)

    def rodar(indice, acao):
        try:
            with connection.cursor() as cursor:
                cursor.execute(f"SET lock_timeout = '{ESPERA}s'")
                cursor.execute(f"SET statement_timeout = '{ESPERA}s'")
            largada.wait(timeout=ESPERA)
            resultados[indice] = ("ok", acao())
        except Exception as erro:  # noqa: BLE001 - o teste confere o tipo do erro depois / the test checks the error type later
            resultados[indice] = ("erro", erro)
        finally:
            connection.close()

    threads = [threading.Thread(target=rodar, args=(indice, acao), daemon=True) for indice, acao in enumerate(acoes)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=ESPERA * 3)
    assert not any(thread.is_alive() for thread in threads), "Uma thread ficou presa esperando uma trava."
    return resultados


def _certos(resultados):
    return [valor for tipo, valor in resultados if tipo == "ok"]


def _erros(resultados):
    return [valor for tipo, valor in resultados if tipo == "erro"]


def _estado(pedido):
    return Pedido.objects.get(pk=pedido.pk).estado


def _da_trilha(acao):
    return RegistroAuditoria.objects.filter(acao=acao)


def _trilha_integra_e_sem_buracos():
    """A verificação da trilha passa e as sequências seguem uma atrás da outra, sem repetir nem pular.

    The trail verification passes and the sequences follow one another, with no repeats or gaps.
    """
    assert verificar().problemas == []
    sequencias = list(RegistroAuditoria.objects.order_by("sequencia").values_list("sequencia", flat=True))
    assert sequencias == list(range(sequencias[0], sequencias[0] + len(sequencias)))


@pytest.fixture
def perfis(transactional_db):
    call_command("criar_demo")
    return {usuario.username: usuario for usuario in Usuario.objects.filter(demo=True)}


@pytest.fixture
def duarte(perfis):
    """Caso da Helena aberto pelo assessor, com os pedidos da Marina e do Caio ainda no começo.

    Helena's case opened by the advisor, with Marina's and Caio's requests still at the start.
    """
    caso = abrir_caso(perfis["helena"], comunicado_por=perfis["renato"])
    pedidos = {pedido.beneficiario.nome: pedido for pedido in caso.pedidos.all()}
    return SimpleNamespace(p=perfis, caso=caso, marina=pedidos["Marina Duarte"], caio=pedidos["Caio Duarte"])


def _verificar_a_marina(duarte):
    pedido = executar(duarte.marina, e.INICIAR_VERIFICACAO, duarte.p["marina"])
    for tipo in DOCUMENTOS_DE_ALVOR:
        enviar_documento(pedido, tipo, duarte.p["marina"])
    return concluir_envio(pedido, duarte.p["marina"])


def _marina_no_prazo(duarte):
    """Leva o pedido da Marina até o prazo de contestação: duas confirmações, documentos e parecer aprovado.

    Takes Marina's request up to the contestation deadline: two confirmations, documents and an approving opinion.
    """
    responder(duarte.caso, duarte.p["otavio"], confirma=True)
    responder(duarte.caso, duarte.p["livia"], confirma=True)
    pedido = _verificar_a_marina(duarte)
    assert pedido.estado == e.PRAZO_CONTESTACAO
    return pedido


def _marina_liberada(duarte):
    """Leva o pedido da Marina até a espera da escolha da saída, com o prazo vencido.

    Takes Marina's request up to waiting for the choice of exit, with the deadline expired.
    """
    pedido = _marina_no_prazo(duarte)
    Caso.objects.filter(pk=duarte.caso.pk).update(dias_adiantados=31)
    vencer_prazos(duarte.caso)
    pedido = Pedido.objects.get(pk=pedido.pk)
    assert pedido.estado == e.AGUARDANDO_ESCOLHA
    return pedido


# --- Duas confirmações simultâneas / Two simultaneous confirmations ---------------

@pytest.mark.parametrize("rodada", RODADAS)
def test_duas_confirmacoes_ao_mesmo_tempo_contam_certo_e_avancam_uma_vez_so(duarte, rodada):
    p = duarte.p
    assert _verificar_a_marina(duarte).estado == e.AGUARDANDO_CONFIRMACOES

    resultados = _ao_mesmo_tempo(
        lambda: responder(duarte.caso, p["otavio"], confirma=True),
        lambda: responder(duarte.caso, p["livia"], confirma=True),
    )

    assert _erros(resultados) == []
    assert Confirmacao.objects.filter(caso=duarte.caso, confirma=True).count() == 2
    assert _da_trilha(trilha.RESPONDER_CONFIRMACAO).count() == 2
    # O pedido da Marina avançou para o parecer uma única vez, e recebeu um único parecer.
    # Marina's request moved on to the opinion only once, and got a single opinion.
    assert duarte.marina.transicoes.filter(acao=e.CONFIRMAR_EVENTO).count() == 1
    assert Parecer.objects.filter(pedido=duarte.marina).count() == 1
    assert _estado(duarte.marina) == e.PRAZO_CONTESTACAO
    assert _estado(duarte.caio) == e.EVENTO_COMUNICADO
    _trilha_integra_e_sem_buracos()


@pytest.mark.parametrize("rodada", RODADAS)
def test_tres_confirmacoes_ao_mesmo_tempo_tambem_avancam_uma_vez_so(duarte, rodada):
    p = duarte.p
    _verificar_a_marina(duarte)

    resultados = _ao_mesmo_tempo(*[
        (lambda pessoa=p[nome]: responder(duarte.caso, pessoa, confirma=True))
        for nome in ("otavio", "livia", "sergio")
    ])

    assert _erros(resultados) == []
    assert Confirmacao.objects.filter(caso=duarte.caso).count() == 3
    assert duarte.marina.transicoes.filter(acao=e.CONFIRMAR_EVENTO).count() == 1
    assert Parecer.objects.filter(pedido=duarte.marina).count() == 1
    assert _estado(duarte.marina) == e.PRAZO_CONTESTACAO
    _trilha_integra_e_sem_buracos()


@pytest.mark.parametrize("rodada", RODADAS)
def test_a_mesma_pessoa_respondendo_duas_vezes_ao_mesmo_tempo_conta_uma_vez(duarte, rodada):
    otavio = duarte.p["otavio"]
    resultados = _ao_mesmo_tempo(
        lambda: responder(duarte.caso, otavio, confirma=True),
        lambda: responder(duarte.caso, otavio, confirma=True),
    )

    assert len(_certos(resultados)) == 1
    assert [type(erro) for erro in _erros(resultados)] == [CondicaoNaoAtendida]
    assert Confirmacao.objects.filter(caso=duarte.caso, pessoa=otavio).count() == 1
    assert _da_trilha(trilha.RESPONDER_CONFIRMACAO).count() == 1
    _trilha_integra_e_sem_buracos()


# --- Dois cliques para executar a saída / Two clicks to execute the exit ----------

@pytest.mark.parametrize("rodada", RODADAS)
@pytest.mark.parametrize("saidas", [("portabilidade", "portabilidade"), ("portabilidade", "resgate")],
                         ids=["mesma-saida", "saidas-diferentes"])
def test_dois_cliques_para_executar_a_saida_executam_uma_vez_so(duarte, saidas, rodada):
    marina = duarte.p["marina"]
    pedido = _marina_liberada(duarte)

    resultados = _ao_mesmo_tempo(*[
        (lambda tipo=tipo: escolher_saida(pedido, marina, tipo)) for tipo in saidas
    ])

    assert len(_certos(resultados)) == 1
    assert [type(erro) for erro in _erros(resultados)] == [e.TransicaoInvalida]
    # Uma saída gravada, uma liquidação simulada e uma só transição para "Executado".
    # One exit stored, one simulated settlement and a single transition to "Executado".
    saida = Saida.objects.get(pedido=pedido)
    assert saida.tipo in saidas
    assert _da_trilha(trilha.LIQUIDAR_SAIDA).count() == 1
    assert pedido.transicoes.filter(acao=e.ESCOLHER_SAIDA).count() == 1
    assert _estado(pedido) == e.EXECUTADO
    _trilha_integra_e_sem_buracos()


# --- Contestação e vencimento do prazo ao mesmo tempo / Contestation and deadline expiry at once ---

@pytest.mark.parametrize("rodada", RODADAS)
def test_contestacao_e_vencimento_do_prazo_ao_mesmo_tempo_vale_um_dos_dois(duarte, rodada):
    p = duarte.p
    pedido = _marina_no_prazo(duarte)

    # O Bruno contesta no mesmo instante em que o relógio do caso passa do último dia do prazo.
    # Bruno contests at the same instant the case's clock passes the last day of the deadline.
    resultados = _ao_mesmo_tempo(
        lambda: contestar(pedido, p["bruno"], "O percentual do Caio está em disputa"),
        lambda: adiantar_relogio(duarte.caso, 31, p["renato"]),
    )

    contestou = pedido.transicoes.filter(acao=e.CONTESTAR).count()
    venceu = pedido.transicoes.filter(acao=e.PRAZO_VENCE).count()
    assert (contestou, venceu) in {(1, 0), (0, 1)}
    assert Contestacao.objects.filter(pedido=pedido).count() == contestou
    if contestou:
        # A contestação chegou primeiro: o pedido está em revisão humana e o prazo não o liberou.
        # The contestation came first: the request is in human review and the deadline did not release it.
        assert _erros(resultados) == []
        assert _estado(pedido) == e.REVISAO_HUMANA
    else:
        # O prazo venceu primeiro: o pedido foi liberado e a contestação foi recusada, sem gravar o motivo.
        # The deadline expired first: the request was released and the contestation was refused, storing no reason.
        assert [type(erro) for erro in _erros(resultados)] == [e.TransicaoInvalida]
        assert _estado(pedido) == e.AGUARDANDO_ESCOLHA
    assert Caso.objects.get(pk=duarte.caso.pk).dias_adiantados == 31
    _trilha_integra_e_sem_buracos()


# --- Cancelamento enquanto um beneficiário age / Cancellation while a beneficiary acts ---

@pytest.mark.parametrize("rodada", RODADAS)
def test_cancelamento_pelo_titular_e_execucao_da_saida_ao_mesmo_tempo(duarte, rodada):
    p = duarte.p
    pedido = _marina_liberada(duarte)

    resultados = _ao_mesmo_tempo(
        lambda: cancelar_com_prova_de_vida(duarte.caso, p["helena"], "Estou viva"),
        lambda: escolher_saida(pedido, p["marina"], "portabilidade"),
    )

    # O cancelamento sempre acontece, porque o pedido do Caio ainda estava em andamento.
    # The cancellation always happens, because Caio's request was still ongoing.
    assert resultados[0][0] == "ok"
    assert Caso.objects.get(pk=duarte.caso.pk).cancelado_em is not None
    assert _estado(duarte.caio) == e.ENCERRADO

    primeiro_cancelamento = min(_da_trilha(e.CANCELAR_CASO).values_list("sequencia", flat=True))
    execucoes = list(_da_trilha(e.ESCOLHER_SAIDA)) + list(_da_trilha(trilha.LIQUIDAR_SAIDA))
    # Nenhum pedido é executado depois do cancelamento.
    # No request is executed after the cancellation.
    assert all(registro.sequencia < primeiro_cancelamento for registro in execucoes)
    if resultados[1][0] == "ok":
        # A saída chegou primeiro: o pedido executado não muda com o cancelamento.
        # The exit came first: the executed request does not change with the cancellation.
        assert _estado(pedido) == e.EXECUTADO
        assert Saida.objects.filter(pedido=pedido).count() == 1
        assert len(execucoes) == 2
    else:
        # O cancelamento chegou primeiro: o pedido foi encerrado e nada foi executado.
        # The cancellation came first: the request was closed and nothing was executed.
        assert isinstance(resultados[1][1], e.TransicaoInvalida)
        assert _estado(pedido) == e.ENCERRADO
        assert Saida.objects.count() == 0
        assert execucoes == []
    _trilha_integra_e_sem_buracos()


@pytest.mark.parametrize("rodada", RODADAS)
def test_cancelamento_pela_analista_enquanto_os_beneficiarios_agem(duarte, rodada):
    p = duarte.p
    resultados = _ao_mesmo_tempo(
        lambda: cancelar_caso(duarte.caso, p["julia"], "Comunicação feita por engano"),
        lambda: executar(duarte.marina, e.INICIAR_VERIFICACAO, p["marina"]),
        lambda: executar(duarte.caio, e.INICIAR_VERIFICACAO, p["bruno"]),
    )

    assert resultados[0][0] == "ok"
    for tipo, valor in resultados[1:]:
        assert tipo == "ok" or isinstance(valor, e.TransicaoInvalida)
    # Tenha o beneficiário agido antes ou não, a última coisa que aconteceu em cada pedido foi o cancelamento.
    # Whether the beneficiary acted before or not, the last thing that happened to each request was the cancellation.
    for pedido in (duarte.marina, duarte.caio):
        assert _estado(pedido) == e.ENCERRADO
        assert pedido.transicoes.order_by("id").last().acao == e.CANCELAR_CASO
    assert _da_trilha(e.CANCELAR_CASO).count() == 2
    _trilha_integra_e_sem_buracos()


# --- Gravações simultâneas na trilha / Simultaneous writes to the trail -----------

@pytest.mark.parametrize("rodada", RODADAS)
def test_gravacoes_simultaneas_na_trilha_mantem_a_cadeia_integra(perfis, rodada):
    antes = RegistroAuditoria.objects.count()
    nomes = ["helena", "marina", "bruno", "otavio", "renato", "julia", "marcos", "alvaro"]

    resultados = _ao_mesmo_tempo(*[
        (lambda ator=perfis[nome]: registrar(trilha.ACESSO_NEGADO, ator=ator, dados={"rota": "teste_de_concorrencia"}))
        for nome in nomes
    ])

    assert _erros(resultados) == []
    assert RegistroAuditoria.objects.count() == antes + len(nomes)
    # Cada registro aponta para o hash do anterior: ninguém gravou em cima de ninguém.
    # Each record points to the previous one's hash: nobody wrote over anybody.
    hashes = list(RegistroAuditoria.objects.order_by("sequencia").values_list("hash_anterior", "hash_registro"))
    assert all(atual[0] == anterior[1] for anterior, atual in zip(hashes, hashes[1:]))
    _trilha_integra_e_sem_buracos()


@pytest.mark.parametrize("rodada", RODADAS)
def test_acoes_diferentes_ao_mesmo_tempo_no_mesmo_caso_mantem_a_trilha_integra(duarte, rodada):
    p = duarte.p
    resultados = _ao_mesmo_tempo(
        lambda: executar(duarte.marina, e.INICIAR_VERIFICACAO, p["marina"]),
        lambda: executar(duarte.caio, e.INICIAR_VERIFICACAO, p["bruno"]),
        lambda: responder(duarte.caso, p["otavio"], confirma=True),
        lambda: responder(duarte.caso, p["livia"], confirma=False),
    )

    assert _erros(resultados) == []
    assert _estado(duarte.marina) == e.EM_VERIFICACAO
    assert _estado(duarte.caio) == e.EM_VERIFICACAO
    assert Confirmacao.objects.filter(caso=duarte.caso).count() == 2
    _trilha_integra_e_sem_buracos()

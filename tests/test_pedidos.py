"""Testes do andamento dos pedidos (RF7): um teste por transição, com banco.

Usam a família Duarte da carga de demonstração: Helena é a titular, Marina
responde pelo próprio pedido e Bruno responde pelo pedido do Caio, de 15 anos.

Tests of the request progress (RF7): one test per transition, with database.

They use the Duarte family from the demo data: Helena is the holder, Marina
answers for her own request and Bruno answers for the request of Caio, aged 15.
"""
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest
from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.db import IntegrityError, transaction

from cartorio import estados as e
from cartorio import prazos, relogio
from cartorio.cadastro import criar_versao
from cartorio.cancelamento import cancelar_com_prova_de_vida
from cartorio.confirmacoes import avancar_se_confirmado, responder
from cartorio.contestacao import contestar, decidir, vencer_prazos
from cartorio.models import Beneficiario, Caso, Confirmacao, Pedido, RegistroTransicao, Usuario
from cartorio.parecer import registrar_revisao
from cartorio.pedidos import CondicaoNaoAtendida, abrir_caso, cancelar_caso, executar
from cartorio.saidas import escolher_saida
from cartorio.verificacao import concluir_envio, enviar_documento

DOCUMENTOS_DE_ALVOR = ["atestado_obito", "documento_identidade", "prova_facial"]


@pytest.fixture
def perfis(db):
    call_command("criar_demo")
    return {usuario.username: usuario for usuario in Usuario.objects.filter(demo=True)}


@pytest.fixture
def cenario(perfis):
    """Caso da Helena já aberto pelo assessor, com os pedidos da Marina e do Caio.

    Helena's case already opened by the advisor, with Marina's and Caio's requests.
    """
    caso = abrir_caso(perfis["helena"], comunicado_por=perfis["renato"])
    pedidos = {pedido.beneficiario.nome: pedido for pedido in caso.pedidos.all()}
    return SimpleNamespace(
        p=perfis,
        caso=caso,
        marina=pedidos["Marina Duarte"],
        caio=pedidos["Caio Duarte"],
    )


def _enviar_e_concluir(pedido, responsavel, tipos=DOCUMENTOS_DE_ALVOR):
    for tipo in tipos:
        enviar_documento(pedido, tipo, responsavel)
    return concluir_envio(pedido, responsavel)


def _confirmar(c, pedido):
    """Otávio e Lívia confirmam o evento (se ainda não confirmaram). O motor emite o parecer em seguida.

    Otávio and Lívia confirm the event (if they have not yet). The engine issues the opinion right after.
    """
    for nome in ("otavio", "livia"):
        if not Confirmacao.objects.filter(caso=c.caso, pessoa=c.p[nome]).exists():
            responder(c.caso, c.p[nome], confirma=True)
    return avancar_se_confirmado(Pedido.objects.get(pk=pedido.pk))


def _vencer_o_prazo(pedido):
    """Põe o relógio do caso no dia seguinte ao fim do prazo e roda a conferência diária dos prazos.

    Puts the case's clock on the day after the deadline and runs the daily deadline check.
    """
    caso = Caso.objects.get(pk=pedido.caso_id)
    dias = prazos.dias_para_vencer(relogio.hoje(caso), Pedido.objects.get(pk=pedido.pk).contestacao_ate)
    Caso.objects.filter(pk=caso.pk).update(dias_adiantados=caso.dias_adiantados + dias)
    vencer_prazos(caso)
    return Pedido.objects.get(pk=pedido.pk)


def _avancar(c, pedido, ate):
    """Leva um pedido recém-criado até o estado pedido, pelo caminho sem pendências.

    Com todos os documentos e as duas confirmações, o motor aprova e o pedido
    passa direto pelo parecer, até o prazo de contestação.

    Moves a freshly created request to the given state, along the path with no pending items.

    With every document and both confirmations, the engine approves and the
    request goes straight through the opinion, up to the contestation period.
    """
    responsavel = c.p["marina"] if pedido.pk == c.marina.pk else c.p["bruno"]

    pedido = executar(pedido, e.INICIAR_VERIFICACAO, responsavel)
    if ate == e.EM_VERIFICACAO:
        return pedido
    pedido = _enviar_e_concluir(pedido, responsavel)
    if ate == e.AGUARDANDO_CONFIRMACOES:
        return pedido
    pedido = _confirmar(c, pedido)
    if ate == e.PRAZO_CONTESTACAO:
        return pedido
    pedido = _vencer_o_prazo(pedido)
    if ate == e.AGUARDANDO_ESCOLHA:
        return pedido
    pedido = escolher_saida(pedido, responsavel, "portabilidade")
    if ate == e.EXECUTADO:
        return pedido
    raise AssertionError(f"Estado fora do caminho sem pendências: {ate}")


def _clara_em_parecer(c):
    """Clara mora em Brisa, que exige analista: com tudo enviado, o pedido para em parecer.

    Clara lives in Brisa, which requires an analyst: with everything submitted, the request rests at the opinion stage.
    """
    caso = abrir_caso(c.p["alvaro"], comunicado_por=c.p["renato"])
    clara = caso.pedidos.get(beneficiario__nome="Clara Mendes")
    clara = executar(clara, e.INICIAR_VERIFICACAO, c.p["clara"])
    _enviar_e_concluir(clara, c.p["clara"], DOCUMENTOS_DE_ALVOR + ["comprovante_vinculo"])
    responder(caso, c.p["ivo"], confirma=True)
    responder(caso, c.p["nadia"], confirma=True)
    return Pedido.objects.get(pk=clara.pk)


def _em_revisao_humana(c):
    pedido = _avancar(c, c.marina, e.PRAZO_CONTESTACAO)
    return contestar(pedido, c.p["bruno"], "Percentual em disputa")


def _historico(pedido):
    return list(pedido.transicoes.values_list("numero", flat=True))


def _estado(pedido):
    return Pedido.objects.get(pk=pedido.pk).estado


# --- Uma transição por teste / One transition per test -----------------------

def test_transicao_01_comunicar_o_evento_cria_um_pedido_por_beneficiario(cenario):
    caso = cenario.caso
    assert caso.titular == cenario.p["helena"]
    assert caso.comunicado_por == cenario.p["renato"]
    # O caso guarda a versão vigente na hora da comunicação: a 2, com os dois filhos.
    # The case keeps the version in force when the event was reported: version 2, with both children.
    assert caso.versao.numero == 2
    assert caso.pedidos.count() == 2
    assert {pedido.estado for pedido in caso.pedidos.all()} == {e.EVENTO_COMUNICADO}

    registro = cenario.marina.transicoes.get()
    assert (registro.numero, registro.de, registro.para) == (1, e.NADA, e.EVENTO_COMUNICADO)
    assert registro.autor == cenario.p["renato"]


def test_transicao_02_beneficiario_comeca_a_prova_de_identidade(cenario):
    pedido = executar(cenario.marina, e.INICIAR_VERIFICACAO, cenario.p["marina"])
    assert pedido.estado == e.EM_VERIFICACAO
    assert _historico(pedido) == [1, 2]


def test_transicao_03_beneficiario_conclui_o_envio_de_documentos(cenario):
    pedido = _avancar(cenario, cenario.marina, e.EM_VERIFICACAO)
    pedido = executar(pedido, e.CONCLUIR_DOCUMENTOS, cenario.p["marina"])
    assert pedido.estado == e.AGUARDANDO_CONFIRMACOES
    assert _historico(pedido) == [1, 2, 3]


def test_transicao_04_segunda_confirmacao_leva_o_pedido_ao_parecer(cenario):
    pedido = _avancar(cenario, cenario.marina, e.AGUARDANDO_CONFIRMACOES)

    responder(cenario.caso, cenario.p["otavio"], confirma=True)
    assert _estado(pedido) == e.AGUARDANDO_CONFIRMACOES

    # A segunda confirmação faz a transição 4, e o motor já emite o parecer (aqui, a 7).
    # The second confirmation makes transition 4, and the engine issues the opinion at once (here, 7).
    responder(cenario.caso, cenario.p["livia"], confirma=True)
    assert _historico(pedido) == [1, 2, 3, 4, 7]
    # Quem assina a transição é a pessoa cuja confirmação completou as duas exigidas.
    # The transition is signed by the person whose confirmation completed the two required.
    registro = pedido.transicoes.get(numero=4)
    assert (registro.de, registro.para) == (e.AGUARDANDO_CONFIRMACOES, e.EM_PARECER)
    assert registro.autor == cenario.p["livia"]


def test_transicao_04_nao_acontece_com_uma_confirmacao_so(cenario):
    # Nem chamando a máquina de estados direto: a condição fica junto da tabela.
    # Not even by calling the state machine directly: the condition lives next to the table.
    pedido = _avancar(cenario, cenario.marina, e.AGUARDANDO_CONFIRMACOES)
    responder(cenario.caso, cenario.p["otavio"], confirma=True)
    with pytest.raises(CondicaoNaoAtendida):
        executar(pedido, e.CONFIRMAR_EVENTO, cenario.p["otavio"])
    assert _estado(pedido) == e.AGUARDANDO_CONFIRMACOES
    assert _historico(pedido) == [1, 2, 3]


def test_transicao_05_parecer_pede_documentos_e_volta_para_verificacao(cenario):
    marina = cenario.p["marina"]
    pedido = _avancar(cenario, cenario.marina, e.EM_VERIFICACAO)
    _enviar_e_concluir(pedido, marina, ["atestado_obito", "documento_identidade"])
    pedido = _confirmar(cenario, pedido)

    assert pedido.estado == e.EM_VERIFICACAO
    assert _historico(pedido) == [1, 2, 3, 4, 5]
    registro = pedido.transicoes.last()
    assert registro.autor is None
    assert registro.nome_autor == "Sistema"
    assert registro.detalhe == "Parecer 1: falta Prova facial"


def test_transicao_06_analista_registra_revisao_e_o_motor_avalia_de_novo(cenario):
    pedido = _clara_em_parecer(cenario)
    assert pedido.estado == e.EM_PARECER

    pedido = registrar_revisao(pedido, cenario.p["julia"], aprovada=True, justificativa="Documentos conferidos")
    # A pendência de analista some. A de representante local continua, e o pedido segue em parecer.
    # The analyst item is gone. The local representative item remains, and the request stays at the opinion stage.
    assert pedido.estado == e.EM_PARECER
    assert _historico(pedido) == [1, 2, 3, 4, 6]
    assert pedido.transicoes.last().autor == cenario.p["julia"]
    pendencias = [pendencia["tipo"] for pendencia in pedido.pareceres.last().resultado["pendencias"]]
    assert pendencias == ["representante"]


def test_transicao_07_parecer_aprova_e_abre_o_prazo_de_contestacao(cenario):
    pedido = _avancar(cenario, cenario.marina, e.PRAZO_CONTESTACAO)
    assert pedido.estado == e.PRAZO_CONTESTACAO
    registro = pedido.transicoes.last()
    assert (registro.numero, registro.autor, registro.detalhe) == (7, None, "Parecer 1: aprovado")
    assert pedido.pareceres.get().decisao == "aprova"


def test_transicao_08_parecer_nega_e_encerra_o_pedido(cenario):
    # A Sofia passa a morar em um país fictício que nunca tem arquivo de regra: o motor nega.
    # Sofia now lives in a fictional country that never has a rule file: the engine denies.
    Beneficiario.objects.filter(nome="Sofia Mendes").update(pais="NRT")
    caso = abrir_caso(cenario.p["alvaro"], comunicado_por=cenario.p["renato"])
    sofia = caso.pedidos.get(beneficiario__nome="Sofia Mendes")
    sofia = executar(sofia, e.INICIAR_VERIFICACAO, cenario.p["sofia"])
    _enviar_e_concluir(sofia, cenario.p["sofia"])
    responder(caso, cenario.p["ivo"], confirma=True)
    responder(caso, cenario.p["nadia"], confirma=True)

    sofia = Pedido.objects.get(pk=sofia.pk)
    assert sofia.estado == e.ENCERRADO
    assert sofia.finalizado
    assert _historico(sofia) == [1, 2, 3, 4, 8]


def test_transicao_09_outro_beneficiario_contesta_dentro_do_prazo(cenario):
    # Bruno representa o Caio, que é outro beneficiário do mesmo caso.
    # Bruno represents Caio, who is another beneficiary of the same case.
    pedido = _em_revisao_humana(cenario)
    assert pedido.estado == e.REVISAO_HUMANA
    assert pedido.transicoes.last().autor == cenario.p["bruno"]


def test_transicao_09_assessor_tambem_pode_contestar(cenario):
    pedido = _avancar(cenario, cenario.marina, e.PRAZO_CONTESTACAO)
    pedido = contestar(pedido, cenario.p["renato"], "Documento em dúvida")
    assert pedido.estado == e.REVISAO_HUMANA


def test_transicao_10_prazo_vence_sem_contestacao(cenario):
    pedido = _avancar(cenario, cenario.marina, e.PRAZO_CONTESTACAO)
    pedido = _vencer_o_prazo(pedido)
    assert pedido.estado == e.AGUARDANDO_ESCOLHA
    registro = pedido.transicoes.last()
    assert (registro.numero, registro.autor) == (10, None)


def test_transicao_11_analista_rejeita_a_contestacao(cenario):
    pedido = _em_revisao_humana(cenario)
    pedido = decidir(pedido, cenario.p["julia"], aceita=False, justificativa="O cadastro vigente confirma o percentual")
    assert pedido.estado == e.AGUARDANDO_ESCOLHA


def test_transicao_12_analista_aceita_a_contestacao_e_encerra(cenario):
    pedido = _em_revisao_humana(cenario)
    pedido = decidir(pedido, cenario.p["julia"], aceita=True, justificativa="Documento de identidade vencido")
    assert pedido.estado == e.ENCERRADO


def test_transicao_13_beneficiario_escolhe_a_saida_e_so_executa_uma_vez(cenario):
    pedido = _avancar(cenario, cenario.marina, e.AGUARDANDO_ESCOLHA)
    pedido = escolher_saida(pedido, cenario.p["marina"], "portabilidade")
    assert pedido.estado == e.EXECUTADO
    assert _historico(pedido) == [1, 2, 3, 4, 7, 10, 13]

    # A segunda tentativa é rejeitada e não deixa rastro de execução dupla.
    # The second attempt is rejected and leaves no trace of a double execution.
    with pytest.raises(e.TransicaoInvalida):
        escolher_saida(pedido, cenario.p["marina"], "resgate")
    assert _historico(pedido) == [1, 2, 3, 4, 7, 10, 13]


def test_transicao_14_titular_cancela_o_caso_e_encerra_os_pedidos(cenario):
    _avancar(cenario, cenario.marina, e.AGUARDANDO_CONFIRMACOES)
    caso = cancelar_com_prova_de_vida(cenario.caso, cenario.p["helena"], "Titular viva: prova de vida apresentada")

    assert caso.cancelado_em is not None
    assert caso.cancelado_por == cenario.p["helena"]
    assert _estado(cenario.marina) == e.ENCERRADO
    assert _estado(cenario.caio) == e.ENCERRADO
    registro = cenario.caio.transicoes.last()
    assert (registro.numero, registro.de, registro.para) == (14, e.EVENTO_COMUNICADO, e.ENCERRADO)
    assert registro.detalhe == "Titular viva: prova de vida apresentada"


def test_transicao_14_analista_tambem_pode_cancelar(cenario):
    caso = cancelar_caso(cenario.caso, cenario.p["julia"], "Evento falso")
    assert caso.cancelado_por == cenario.p["julia"]
    assert _estado(cenario.marina) == e.ENCERRADO


# --- Abertura do caso / Opening the case -------------------------------------

@pytest.mark.parametrize("quem", ["marina", "bruno"])
def test_beneficiario_ou_representante_pode_comunicar_o_evento(perfis, quem):
    caso = abrir_caso(perfis["helena"], comunicado_por=perfis[quem])
    assert caso.pedidos.count() == 2


@pytest.mark.parametrize("quem", ["otavio", "tiago", "julia", "helena"])
def test_quem_nao_e_assessor_nem_beneficiario_nao_comunica_o_evento(perfis, quem):
    # Pessoa de confiança, beneficiário de outro titular, analista e a própria titular.
    # Trusted person, another holder's beneficiary, analyst and the holder herself.
    with pytest.raises(PermissionDenied):
        abrir_caso(perfis["helena"], comunicado_por=perfis[quem])
    assert Caso.objects.count() == 0


def test_titular_sem_cadastro_nao_tem_caso_aberto(perfis):
    sem_cadastro = Usuario.objects.create_user(username="sem-cadastro", papel="titular")
    with pytest.raises(CondicaoNaoAtendida):
        abrir_caso(sem_cadastro, comunicado_por=perfis["renato"])


def test_nao_abre_dois_casos_para_o_mesmo_titular(cenario):
    with pytest.raises(CondicaoNaoAtendida):
        abrir_caso(cenario.p["helena"], comunicado_por=cenario.p["marina"])
    assert Caso.objects.filter(titular=cenario.p["helena"]).count() == 1


def test_banco_recusa_segundo_caso_aberto_mesmo_sem_passar_pela_funcao(cenario):
    with pytest.raises(IntegrityError), transaction.atomic():
        Caso.objects.create(
            titular=cenario.p["helena"],
            versao=cenario.caso.versao,
            comunicado_por=cenario.p["renato"],
        )


def test_depois_do_cancelamento_pode_haver_um_caso_novo(cenario):
    cancelar_com_prova_de_vida(cenario.caso, cenario.p["helena"], "Titular viva")
    novo = abrir_caso(cenario.p["helena"], comunicado_por=cenario.p["renato"])
    assert novo.pk != cenario.caso.pk
    assert novo.pedidos.count() == 2


def test_alterar_o_cadastro_depois_nao_muda_o_caso(cenario):
    criar_versao(
        titular=cenario.p["helena"],
        criada_por=cenario.p["helena"],
        beneficiarios=[
            {"nome": "Marina Duarte", "pais": "ALV", "data_nascimento": date(1992, 5, 10),
             "percentual": Decimal("100"), "usuario": cenario.p["marina"]},
        ],
        pessoas_confianca=[cenario.p["otavio"], cenario.p["livia"], cenario.p["sergio"]],
        motivo="Revogação da indicação do Caio",
    )
    caso = Caso.objects.get(pk=cenario.caso.pk)
    assert caso.versao.numero == 2
    assert caso.pedidos.count() == 2


# --- Quem pode disparar / Who can trigger ------------------------------------

def test_beneficiario_nao_age_no_pedido_de_outro(cenario):
    with pytest.raises(PermissionDenied):
        executar(cenario.caio, e.INICIAR_VERIFICACAO, cenario.p["marina"])
    assert _estado(cenario.caio) == e.EVENTO_COMUNICADO


def test_representante_age_pelo_beneficiario_menor(cenario):
    pedido = executar(cenario.caio, e.INICIAR_VERIFICACAO, cenario.p["bruno"])
    assert pedido.estado == e.EM_VERIFICACAO


def test_pessoa_de_fora_do_caso_nao_age(cenario):
    # Tiago é beneficiário, mas de outro titular.
    # Tiago is a beneficiary, but of another holder.
    with pytest.raises(PermissionDenied):
        executar(cenario.marina, e.INICIAR_VERIFICACAO, cenario.p["tiago"])


def test_pessoa_de_confianca_de_outro_titular_nao_confirma(cenario):
    pedido = _avancar(cenario, cenario.marina, e.AGUARDANDO_CONFIRMACOES)
    with pytest.raises(PermissionDenied):
        executar(pedido, e.CONFIRMAR_EVENTO, cenario.p["ivo"])
    assert _estado(pedido) == e.AGUARDANDO_CONFIRMACOES


def test_beneficiario_nao_contesta_o_proprio_pedido(cenario):
    pedido = _avancar(cenario, cenario.marina, e.PRAZO_CONTESTACAO)
    with pytest.raises(PermissionDenied):
        executar(pedido, e.CONTESTAR, cenario.p["marina"])


def test_pessoa_nao_dispara_acao_do_sistema(cenario):
    # Nem o analista aprova na mão: quem decide o parecer é o motor de regras.
    # Not even the analyst approves by hand: the rules engine decides the opinion.
    pedido = _clara_em_parecer(cenario)
    for perfil in ("julia", "renato", "clara"):
        with pytest.raises(PermissionDenied):
            executar(pedido, e.PARECER_APROVA, cenario.p[perfil])
    assert _estado(pedido) == e.EM_PARECER


def test_nem_o_sistema_move_o_pedido_sem_parecer_do_motor_com_essa_decisao(cenario):
    # O parecer mais recente da Clara tem pendências que não são de documento:
    # não há como aprovar, negar nem devolver o pedido por fora.
    # Clara's latest opinion has pending items that are not documents: there is
    # no way to approve, deny or send the request back around it.
    pedido = _clara_em_parecer(cenario)
    for acao in (e.PARECER_APROVA, e.PARECER_NEGA, e.PARECER_PEDE_DOCUMENTOS):
        with pytest.raises(CondicaoNaoAtendida):
            executar(pedido, acao)
    assert _estado(pedido) == e.EM_PARECER
    assert _historico(pedido) == [1, 2, 3, 4]


def test_sistema_nao_dispara_acao_de_pessoa(cenario):
    with pytest.raises(PermissionDenied):
        executar(cenario.marina, e.INICIAR_VERIFICACAO)


def test_so_o_analista_decide_a_contestacao(cenario):
    pedido = _em_revisao_humana(cenario)
    for perfil in ("renato", "marina", "bruno", "helena"):
        with pytest.raises(PermissionDenied):
            executar(pedido, e.REJEITAR_CONTESTACAO, cenario.p[perfil])
    assert _estado(pedido) == e.REVISAO_HUMANA


# --- Estado errado e histórico / Wrong state and history ---------------------

def test_acao_fora_de_hora_e_rejeitada_e_nao_muda_nada(cenario):
    with pytest.raises(e.TransicaoInvalida):
        executar(cenario.marina, e.ESCOLHER_SAIDA, cenario.p["marina"])
    assert _estado(cenario.marina) == e.EVENTO_COMUNICADO
    assert _historico(cenario.marina) == [1]


def test_pedido_encerrado_nao_aceita_mais_nenhuma_acao(cenario):
    cancelar_com_prova_de_vida(cenario.caso, cenario.p["helena"], "Titular viva")
    assert _estado(cenario.marina) == e.ENCERRADO
    for acao, _ in e.ACOES:
        if acao in (e.COMUNICAR_EVENTO, e.CANCELAR_CASO):
            continue
        with pytest.raises(e.TransicaoInvalida):
            executar(cenario.marina, acao)


def test_um_beneficiario_atrasado_nao_trava_o_outro(cenario):
    pedido = _avancar(cenario, cenario.marina, e.EXECUTADO)
    assert pedido.estado == e.EXECUTADO
    assert _estado(cenario.caio) == e.EVENTO_COMUNICADO


def test_historico_nao_pode_ser_editado_nem_apagado(cenario):
    registro = cenario.marina.transicoes.get()
    registro.para = e.EXECUTADO
    with pytest.raises(RuntimeError):
        registro.save()
    with pytest.raises(RuntimeError):
        registro.delete()
    assert RegistroTransicao.objects.get(pk=registro.pk).para == e.EVENTO_COMUNICADO


# --- Cancelamento / Cancellation ---------------------------------------------

@pytest.mark.parametrize("quem", ["marina", "bruno", "renato", "otavio", "alvaro"])
def test_so_o_titular_do_caso_ou_o_analista_cancela(cenario, quem):
    with pytest.raises(PermissionDenied):
        cancelar_caso(cenario.caso, cenario.p[quem], "Tentativa indevida")
    assert Caso.objects.get(pk=cenario.caso.pk).cancelado_em is None
    assert _estado(cenario.marina) == e.EVENTO_COMUNICADO


def test_cancelamento_exige_motivo(cenario):
    with pytest.raises(CondicaoNaoAtendida):
        cancelar_caso(cenario.caso, cenario.p["helena"], "   ")


def test_cancelamento_nao_desfaz_pedido_ja_executado(cenario):
    _avancar(cenario, cenario.marina, e.EXECUTADO)
    cancelar_caso(cenario.caso, cenario.p["julia"], "Evento falso")
    assert _estado(cenario.marina) == e.EXECUTADO
    assert _estado(cenario.caio) == e.ENCERRADO


def test_caso_nao_e_cancelado_duas_vezes(cenario):
    cancelar_com_prova_de_vida(cenario.caso, cenario.p["helena"], "Titular viva")
    with pytest.raises(CondicaoNaoAtendida):
        cancelar_caso(cenario.caso, cenario.p["helena"], "De novo")


def test_acoes_do_caso_inteiro_nao_passam_por_executar(cenario):
    with pytest.raises(ValueError):
        executar(cenario.marina, e.CANCELAR_CASO, cenario.p["helena"])
    with pytest.raises(ValueError):
        executar(cenario.marina, e.COMUNICAR_EVENTO, cenario.p["renato"])

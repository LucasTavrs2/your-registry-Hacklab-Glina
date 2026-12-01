"""Testes da troca de pessoas de confiança e da falta de confirmação (RF13), com banco.

Usam a família Duarte da carga de demonstração: Helena indicou Otávio, Lívia
e Sérgio. Ivo, Nádia e Raul são pessoas de confiança da outra família e
servem de substitutos.

Tests of the replacement of trusted people and of the lack of confirmation (RF13), with database.

They use the Duarte family from the demo data: Helena named Otávio, Lívia and
Sérgio. Ivo, Nádia and Raul are trusted people of the other family and serve
as substitutes.
"""
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest
from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.urls import reverse

from cartorio import estados as e
from cartorio import trilha
from cartorio.cadastro import (
    CadastroInvalido,
    criar_versao,
    historico_do_cadastro,
    trocar_pessoas_de_confianca,
    versao_vigente,
)
from cartorio.confirmacoes import (
    casos_aguardando_resposta,
    casos_sem_confirmacao_possivel,
    e_pessoa_de_confianca,
    pedidos_sem_confirmacao_possivel,
    responder,
    situacao_das_confirmacoes,
)
from cartorio.models import Caso, Mensagem, Pedido, RegistroAuditoria, Usuario, VersaoCadastro
from cartorio.pedidos import abrir_caso, cancelar_caso, executar
from cartorio.verificacao import concluir_envio, enviar_documento

DOCUMENTOS_DE_ALVOR = ["atestado_obito", "documento_identidade", "prova_facial"]
MOTIVO = "Sérgio mudou de país e pediu para sair"


@pytest.fixture
def perfis(db):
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


def _trocar(perfis, nomes, motivo=MOTIVO, por="helena"):
    return trocar_pessoas_de_confianca(
        perfis["helena"], perfis[por], [perfis[nome] for nome in nomes], motivo)


def _pessoas(versao):
    return [indicada.usuario.username for indicada in versao.pessoas_confianca.all()]


def _beneficiarios(versao):
    return [
        (b.nome, b.pais, b.data_nascimento, b.percentual, b.usuario_id, b.representante_id)
        for b in versao.beneficiarios.all()
    ]


def _filhos(perfis):
    return [
        {"nome": "Marina Duarte", "pais": "ALV", "data_nascimento": date(1992, 5, 10),
         "percentual": Decimal("60"), "usuario": perfis["marina"]},
        {"nome": "Caio Duarte", "pais": "ALV", "data_nascimento": date(2011, 8, 20),
         "percentual": Decimal("40"), "representante": perfis["bruno"]},
    ]


def _estado(pedido):
    return Pedido.objects.get(pk=pedido.pk).estado


def _pagina(resposta):
    return resposta.content.decode()


def _ids(pedidos):
    return [pedido.pk for pedido in pedidos]


# --- Troca válida / Valid replacement -------------------------------------------

def test_trocar_uma_pessoa_cria_versao_nova_sem_refazer_o_cadastro(perfis):
    helena = perfis["helena"]
    anterior = versao_vigente(helena)
    versao = _trocar(perfis, ["otavio", "livia", "ivo"])

    assert versao.numero == 3
    assert versao.motivo == MOTIVO
    assert _pessoas(versao) == ["otavio", "livia", "ivo"]
    # Beneficiários, percentuais e instruções vêm copiados da versão anterior.
    # Beneficiaries, percentages and instructions are copied from the previous version.
    assert _beneficiarios(versao) == _beneficiarios(anterior)
    assert versao.instrucoes == anterior.instrucoes
    # A versão anterior continua intacta no histórico.
    # The previous version stays intact in the history.
    assert _pessoas(VersaoCadastro.objects.get(titular=helena, numero=2)) == ["otavio", "livia", "sergio"]
    registro = RegistroAuditoria.objects.filter(acao=trilha.ALTERAR_CADASTRO).last()
    assert (registro.ator, registro.dados) == (helena, {"versao_cadastro": 3})


def test_trocar_as_tres_pessoas_de_uma_vez(perfis):
    versao = _trocar(perfis, ["ivo", "nadia", "raul"], motivo="Mudança de cidade")
    assert versao.numero == 3
    assert _pessoas(versao) == ["ivo", "nadia", "raul"]


def test_trocas_seguidas_criam_uma_versao_cada(perfis):
    _trocar(perfis, ["otavio", "livia", "ivo"])
    versao = _trocar(perfis, ["otavio", "nadia", "ivo"], motivo="Lívia pediu para sair")
    assert versao.numero == 4
    assert _pessoas(versao) == ["otavio", "nadia", "ivo"]


def test_formulario_completo_tambem_exige_motivo_para_trocar_pessoa(perfis):
    helena = perfis["helena"]
    novas = [perfis["otavio"], perfis["livia"], perfis["ivo"]]
    with pytest.raises(CadastroInvalido) as erro:
        criar_versao(titular=helena, criada_por=helena, beneficiarios=_filhos(perfis), pessoas_confianca=novas)
    assert erro.value.erros == ["Informe o motivo da troca das pessoas de confiança."]
    assert versao_vigente(helena).numero == 2

    versao = criar_versao(titular=helena, criada_por=helena, beneficiarios=_filhos(perfis),
                          pessoas_confianca=novas, motivo=MOTIVO)
    assert _pessoas(versao) == ["otavio", "livia", "ivo"]


def test_mesmas_pessoas_em_outra_ordem_nao_e_troca(perfis):
    helena = perfis["helena"]
    with pytest.raises(CadastroInvalido) as erro:
        _trocar(perfis, ["sergio", "otavio", "livia"])
    assert erro.value.erros == ["Nenhuma pessoa de confiança foi trocada."]
    assert versao_vigente(helena).numero == 2
    # Pelo formulário completo, manter as mesmas pessoas dispensa o motivo.
    # Through the full form, keeping the same people needs no reason.
    mesmas = [perfis["sergio"], perfis["otavio"], perfis["livia"]]
    versao = criar_versao(titular=helena, criada_por=helena, beneficiarios=_filhos(perfis), pessoas_confianca=mesmas)
    assert versao.numero == 3


# --- Troca inválida / Invalid replacement ----------------------------------------

@pytest.mark.parametrize("nomes, trecho", [
    (["otavio", "livia"], "três pessoas de confiança diferentes"),
    (["otavio", "livia", "livia"], "três pessoas de confiança diferentes"),
    (["otavio", "livia", "ivo", "nadia"], "três pessoas de confiança diferentes"),
    (["otavio", "livia", "marina"], "é beneficiário e não pode ser pessoa de confiança"),
    (["otavio", "livia", "bruno"], "não tem o papel de pessoa de confiança"),
    (["otavio", "livia", "helena"], "O titular não pode ser pessoa de confiança do próprio cadastro"),
    (["otavio", "livia", "renato"], "não tem o papel de pessoa de confiança"),
    (["otavio", "livia", "alvaro"], "não tem o papel de pessoa de confiança"),
])
def test_troca_invalida_nao_grava_nada(perfis, nomes, trecho):
    antes = RegistroAuditoria.objects.count()
    with pytest.raises(CadastroInvalido) as erro:
        _trocar(perfis, nomes)
    assert any(trecho in mensagem for mensagem in erro.value.erros), erro.value.erros
    assert versao_vigente(perfis["helena"]).numero == 2
    assert _pessoas(versao_vigente(perfis["helena"])) == ["otavio", "livia", "sergio"]
    assert RegistroAuditoria.objects.count() == antes


@pytest.mark.parametrize("motivo, esperado", [
    ("", "Informe o motivo da troca das pessoas de confiança."),
    ("   ", "Informe o motivo da troca das pessoas de confiança."),
    ("x" * 201, "O motivo pode ter até 200 caracteres."),
])
def test_troca_sem_motivo_valido_nao_grava(perfis, motivo, esperado):
    with pytest.raises(CadastroInvalido) as erro:
        _trocar(perfis, ["otavio", "livia", "ivo"], motivo=motivo)
    assert erro.value.erros == [esperado]
    assert versao_vigente(perfis["helena"]).numero == 2


@pytest.mark.parametrize("quem", ["alvaro", "marina", "bruno", "otavio", "renato", "julia", "marcos"])
def test_so_o_titular_troca_as_proprias_pessoas_de_confianca(perfis, quem):
    with pytest.raises(PermissionDenied):
        _trocar(perfis, ["otavio", "livia", "ivo"], por=quem)
    assert versao_vigente(perfis["helena"]).numero == 2


def test_titular_sem_cadastro_nao_tem_o_que_trocar(perfis):
    novo = Usuario.objects.create_user(username="novo_titular", first_name="Nuno", last_name="Vaz", papel="titular")
    with pytest.raises(CadastroInvalido) as erro:
        trocar_pessoas_de_confianca(novo, novo, [perfis["otavio"], perfis["livia"], perfis["ivo"]], MOTIVO)
    assert erro.value.erros == ["Indique os beneficiários antes de trocar as pessoas de confiança."]
    assert versao_vigente(novo) is None


# --- Caso já aberto / Case already open --------------------------------------------

def test_caso_aberto_continua_com_as_pessoas_da_versao_da_comunicacao(duarte):
    p = duarte.p
    _trocar(p, ["otavio", "livia", "ivo"])

    caso = Caso.objects.get(pk=duarte.caso.pk)
    assert caso.versao.numero == 2
    assert versao_vigente(p["helena"]).numero == 3
    assert [linha["pessoa"].username for linha in situacao_das_confirmacoes(caso)] == ["otavio", "livia", "sergio"]
    # Quem entrou depois não confirma este caso; quem saiu continua confirmando.
    # Whoever came in later does not confirm this case; whoever left still does.
    assert not e_pessoa_de_confianca(caso, p["ivo"])
    assert e_pessoa_de_confianca(caso, p["sergio"])
    assert list(casos_aguardando_resposta(p["ivo"])) == []
    assert [aguardando.pk for aguardando in casos_aguardando_resposta(p["sergio"])] == [caso.pk]
    with pytest.raises(PermissionDenied):
        responder(caso, p["ivo"], confirma=True)
    assert responder(caso, p["sergio"], confirma=True).confirma is True
    # Os pedidos de confirmação já gravados não mudam, e ninguém novo é avisado.
    # The confirmation requests already stored do not change, and nobody new is notified.
    pedidos = Mensagem.objects.filter(caso=caso, tipo=Mensagem.Tipo.PEDIDO_CONFIRMACAO)
    assert {mensagem.destinatario.username for mensagem in pedidos} == {"otavio", "livia", "sergio"}


def test_pessoa_que_saiu_do_cadastro_ainda_completa_as_confirmacoes_do_caso_aberto(duarte):
    p = duarte.p
    pedido = executar(duarte.marina, e.INICIAR_VERIFICACAO, p["marina"])
    for tipo in DOCUMENTOS_DE_ALVOR:
        enviar_documento(pedido, tipo, p["marina"])
    concluir_envio(pedido, p["marina"])
    assert _estado(duarte.marina) == e.AGUARDANDO_CONFIRMACOES

    _trocar(p, ["otavio", "ivo", "nadia"], motivo="Lívia e Sérgio saem")
    responder(duarte.caso, p["livia"], confirma=True)
    responder(duarte.caso, p["sergio"], confirma=True)

    # As duas confirmações valeram: o pedido saiu da espera e recebeu o parecer.
    # Both confirmations counted: the request left the wait and got its opinion.
    assert _estado(duarte.marina) == e.PRAZO_CONTESTACAO
    assert pedidos_sem_confirmacao_possivel(duarte.caso) == []


def test_caso_aberto_depois_da_troca_usa_as_pessoas_novas(perfis):
    _trocar(perfis, ["otavio", "livia", "ivo"])
    caso = abrir_caso(perfis["helena"], comunicado_por=perfis["renato"])

    assert caso.versao.numero == 3
    assert e_pessoa_de_confianca(caso, perfis["ivo"])
    assert not e_pessoa_de_confianca(caso, perfis["sergio"])
    pedidos = Mensagem.objects.filter(caso=caso, tipo=Mensagem.Tipo.PEDIDO_CONFIRMACAO)
    assert {mensagem.destinatario.username for mensagem in pedidos} == {"otavio", "livia", "ivo"}
    with pytest.raises(PermissionDenied):
        responder(caso, perfis["sergio"], confirma=True)


# --- Histórico / History ------------------------------------------------------------

def test_historico_mostra_quem_entrou_e_quem_saiu_em_cada_versao(perfis):
    _trocar(perfis, ["otavio", "livia", "ivo"])
    _trocar(perfis, ["nadia", "raul", "ivo"], motivo="Otávio e Lívia saem")

    historico = historico_do_cadastro(perfis["helena"])
    ivo, nadia, raul = (perfis[nome].get_full_name() for nome in ("ivo", "nadia", "raul"))
    assert [(linha["versao"].numero, linha["entraram"], linha["sairam"]) for linha in historico] == [
        (4, [nadia, raul], ["Otávio Reis", "Lívia Duarte"]),
        (3, [ivo], ["Sérgio Pires"]),
        (2, [], []),
        (1, [], []),
    ]
    # A revogação do RF12 continua aparecendo na versão em que aconteceu.
    # The RF12 revocation still shows in the version where it happened.
    assert [linha["revogadas"] for linha in historico] == [[], [], ["Paulo Antunes"], []]


def test_tela_do_cadastro_mostra_a_troca_no_historico_e_o_botao_de_trocar(client, perfis):
    client.force_login(perfis["helena"])
    assert reverse("cadastro_confianca") in _pagina(client.get(reverse("cadastro")))

    _trocar(perfis, ["otavio", "livia", "ivo"])
    ivo = perfis["ivo"].get_full_name()
    pagina = _pagina(client.get(reverse("cadastro")))
    assert "Versão vigente: 3" in pagina
    assert f"saiu Sérgio Pires; entrou {ivo}" in pagina
    assert MOTIVO in pagina
    versao = _pagina(client.get(reverse("cadastro_versao", args=[3])))
    assert "Pessoas de confiança trocadas nesta versão" in versao
    assert f"saiu Sérgio Pires; entrou {ivo}" in versao
    # A versão antiga não tem troca a mostrar nem botão de trocar.
    # The old version has no replacement to show and no replace button.
    antiga = _pagina(client.get(reverse("cadastro_versao", args=[2])))
    assert "Pessoas de confiança trocadas nesta versão" not in antiga
    assert reverse("cadastro_confianca") not in antiga


# --- Tela da troca / Replacement screen ----------------------------------------------

def _formulario(perfis, nomes, motivo=MOTIVO):
    dados = {f"confianca_{indice}": str(perfis[nome].pk) for indice, nome in enumerate(nomes)}
    dados["motivo"] = motivo
    return dados


def test_tela_da_troca_abre_com_as_pessoas_atuais_escolhidas(client, perfis):
    client.force_login(perfis["helena"])
    resposta = client.get(reverse("cadastro_confianca"))
    assert resposta.status_code == 200
    pagina = _pagina(resposta)
    for nome in ("otavio", "livia", "sergio"):
        assert f'value="{perfis[nome].pk}" selected' in pagina
    assert f'value="{perfis["ivo"].pk}" selected' not in pagina
    assert "cria a versão 3" in pagina
    # A tela não pede os beneficiários de novo.
    # The screen does not ask for the beneficiaries again.
    assert 'name="nome_0"' not in pagina


@pytest.mark.parametrize("quem", ["marina", "bruno", "otavio", "renato", "julia", "marcos"])
def test_tela_da_troca_e_so_para_o_papel_de_titular(client, perfis, quem):
    client.force_login(perfis[quem])
    assert client.get(reverse("cadastro_confianca")).status_code == 403
    resposta = client.post(reverse("cadastro_confianca"), _formulario(perfis, ["otavio", "livia", "ivo"]))
    assert resposta.status_code == 403
    assert versao_vigente(perfis["helena"]).numero == 2


def test_tela_da_troca_exige_login(client, perfis):
    assert client.get(reverse("cadastro_confianca")).status_code == 302


def test_titular_troca_pela_tela_e_so_o_proprio_cadastro_muda(client, perfis):
    client.force_login(perfis["helena"])
    resposta = client.post(reverse("cadastro_confianca"), _formulario(perfis, ["otavio", "livia", "ivo"]))
    assert resposta.status_code == 302
    assert resposta.url == reverse("cadastro")

    vigente = versao_vigente(perfis["helena"])
    assert (vigente.numero, vigente.motivo) == (3, MOTIVO)
    assert _pessoas(vigente) == ["otavio", "livia", "ivo"]
    assert versao_vigente(perfis["alvaro"]).numero == 1


@pytest.mark.parametrize("nomes, motivo, mensagem", [
    (["otavio", "livia", "ivo"], "", "Informe o motivo da troca das pessoas de confiança."),
    (["otavio", "livia", "sergio"], MOTIVO, "Nenhuma pessoa de confiança foi trocada."),
    (["otavio", "livia"], MOTIVO, "Indique três pessoas de confiança diferentes."),
    (["otavio", "ivo", "ivo"], MOTIVO, "Indique três pessoas de confiança diferentes."),
])
def test_tela_da_troca_mostra_o_erro_e_nao_grava(client, perfis, nomes, motivo, mensagem):
    client.force_login(perfis["helena"])
    resposta = client.post(reverse("cadastro_confianca"), _formulario(perfis, nomes, motivo))
    assert resposta.status_code == 200
    assert mensagem in _pagina(resposta)
    assert versao_vigente(perfis["helena"]).numero == 2


def test_tela_da_troca_ignora_perfil_que_nao_existe(client, perfis):
    client.force_login(perfis["helena"])
    dados = {"confianca_0": str(perfis["otavio"].pk), "confianca_1": "999999", "confianca_2": "abc", "motivo": MOTIVO}
    resposta = client.post(reverse("cadastro_confianca"), dados)
    assert resposta.status_code == 200
    assert "Indique três pessoas de confiança diferentes." in _pagina(resposta)
    assert versao_vigente(perfis["helena"]).numero == 2


def test_titular_sem_cadastro_e_levado_ao_formulario_completo(client, perfis):
    novo = Usuario.objects.create_user(username="novo_titular", first_name="Nuno", last_name="Vaz", papel="titular")
    client.force_login(novo)
    resposta = client.get(reverse("cadastro_confianca"))
    assert resposta.status_code == 302
    assert resposta.url == reverse("cadastro_editar")


def test_formulario_completo_mostra_o_erro_do_motivo_da_troca(client, perfis):
    client.force_login(perfis["helena"])
    dados = {
        "nome_0": "Marina Duarte", "pais_0": "ALV", "nascimento_0": "1992-05-10",
        "percentual_0": "60", "usuario_0": str(perfis["marina"].pk),
        "nome_1": "Caio Duarte", "pais_1": "ALV", "nascimento_1": "2011-08-20",
        "percentual_1": "40", "representante_1": str(perfis["bruno"].pk),
        **_formulario(perfis, ["otavio", "livia", "ivo"], motivo=""),
    }
    resposta = client.post(reverse("cadastro_editar"), dados)
    assert resposta.status_code == 200
    assert "Informe o motivo da troca das pessoas de confiança." in _pagina(resposta)
    assert versao_vigente(perfis["helena"]).numero == 2


def test_tela_da_troca_avisa_que_o_caso_aberto_nao_muda(client, duarte):
    client.force_login(duarte.p["helena"])
    pagina = _pagina(client.get(reverse("cadastro_confianca")))
    assert "Há um caso aberto em seu nome." in pagina
    assert "Um caso já aberto não muda" in pagina


# --- Quando as pessoas não bastam para confirmar / When the people are not enough to confirm ---

def test_duas_negativas_deixam_os_pedidos_sem_confirmacao_possivel(duarte):
    p = duarte.p
    responder(duarte.caso, p["otavio"], confirma=False)
    assert pedidos_sem_confirmacao_possivel(duarte.caso) == []
    assert casos_sem_confirmacao_possivel() == []

    responder(duarte.caso, p["livia"], confirma=False)
    assert _ids(pedidos_sem_confirmacao_possivel(duarte.caso)) == [duarte.marina.pk, duarte.caio.pk]
    assert [caso.pk for caso in casos_sem_confirmacao_possivel()] == [duarte.caso.pk]


def test_uma_negativa_com_duas_positivas_nao_para_nada(duarte):
    p = duarte.p
    responder(duarte.caso, p["otavio"], confirma=True)
    responder(duarte.caso, p["livia"], confirma=False)
    responder(duarte.caso, p["sergio"], confirma=True)
    assert pedidos_sem_confirmacao_possivel(duarte.caso) == []
    assert casos_sem_confirmacao_possivel() == []


def test_pedido_que_ja_passou_das_confirmacoes_nao_entra_na_lista(duarte):
    p = duarte.p
    responder(duarte.caso, p["otavio"], confirma=False)
    responder(duarte.caso, p["livia"], confirma=False)
    # Estado mudado direto no banco: com as regras de hoje, os dois pedidos pedem as mesmas duas confirmações.
    # State changed straight in the database: under today's rules, both requests ask for the same two confirmations.
    Pedido.objects.filter(pk=duarte.marina.pk).update(estado=e.AGUARDANDO_ESCOLHA)
    assert _ids(pedidos_sem_confirmacao_possivel(duarte.caso)) == [duarte.caio.pk]


def test_caso_cancelado_sai_da_lista(duarte):
    p = duarte.p
    responder(duarte.caso, p["otavio"], confirma=False)
    responder(duarte.caso, p["livia"], confirma=False)
    cancelado = cancelar_caso(duarte.caso, p["julia"], "Duas pessoas de confiança não confirmaram o falecimento")

    assert pedidos_sem_confirmacao_possivel(cancelado) == []
    assert casos_sem_confirmacao_possivel() == []
    assert _estado(duarte.marina) == e.ENCERRADO
    assert _estado(duarte.caio) == e.ENCERRADO
    assert Mensagem.objects.filter(caso=duarte.caso, tipo=Mensagem.Tipo.CASO_CANCELADO).count() == 2


def test_trocar_pessoas_no_cadastro_nao_destrava_o_caso_aberto(duarte):
    p = duarte.p
    responder(duarte.caso, p["otavio"], confirma=False)
    responder(duarte.caso, p["livia"], confirma=False)
    _trocar(p, ["ivo", "nadia", "sergio"], motivo="Troca depois da comunicação")

    assert _ids(pedidos_sem_confirmacao_possivel(duarte.caso)) == [duarte.marina.pk, duarte.caio.pk]
    for nome in ("ivo", "nadia"):
        with pytest.raises(PermissionDenied):
            responder(duarte.caso, p[nome], confirma=True)
    assert _estado(duarte.marina) == e.EVENTO_COMUNICADO


def test_analista_ve_o_caminho_e_cancela_por_falta_de_confirmacao(client, duarte):
    p = duarte.p
    responder(duarte.caso, p["otavio"], confirma=False)
    responder(duarte.caso, p["livia"], confirma=False)
    client.force_login(p["julia"])

    painel = _pagina(client.get(reverse("painel")))
    assert "Casos sem confirmação possível" in painel
    assert duarte.caso.codigo in painel
    pagina = _pagina(client.get(reverse("caso", args=[duarte.caso.codigo])))
    assert "não são suficientes" in pagina
    assert "a equipe não indica outras no lugar" in pagina
    assert "Cancelar o caso por falta de confirmação" in pagina
    tela = _pagina(client.get(reverse("caso_cancelar", args=[duarte.caso.codigo])))
    assert "Falta de confirmação." in tela
    assert "ainda pode seguir" not in tela

    resposta = client.post(reverse("caso_cancelar", args=[duarte.caso.codigo]),
                           {"ciente": "sim", "motivo": "Duas pessoas de confiança não confirmaram"})
    assert resposta.status_code == 302
    assert Caso.objects.get(pk=duarte.caso.pk).cancelado_em is not None
    assert "Casos sem confirmação possível" not in _pagina(client.get(reverse("painel")))


def test_assessor_e_auditor_veem_o_alerta_mas_nao_o_caminho_de_cancelar(client, duarte):
    p = duarte.p
    responder(duarte.caso, p["otavio"], confirma=False)
    responder(duarte.caso, p["livia"], confirma=False)
    for quem in ("renato", "marcos"):
        client.force_login(p[quem])
        pagina = _pagina(client.get(reverse("caso", args=[duarte.caso.codigo])))
        assert "não são suficientes" in pagina
        assert "cabe à analista" in pagina
        assert "Cancelar o caso por falta de confirmação" not in pagina
        assert "Casos sem confirmação possível" not in _pagina(client.get(reverse("painel")))


def test_tela_avisa_quando_o_cancelamento_encerra_pedido_que_ainda_segue(client, duarte):
    p = duarte.p
    responder(duarte.caso, p["otavio"], confirma=False)
    responder(duarte.caso, p["livia"], confirma=False)
    Pedido.objects.filter(pk=duarte.marina.pk).update(estado=e.AGUARDANDO_ESCOLHA)
    client.force_login(p["julia"])

    pagina = _pagina(client.get(reverse("caso", args=[duarte.caso.codigo])))
    assert "O cancelamento encerra também" in pagina
    assert "o pedido de Marina Duarte" in pagina
    tela = _pagina(client.get(reverse("caso_cancelar", args=[duarte.caso.codigo])))
    assert "ainda pode seguir e também é encerrado se você cancelar agora" in tela


def test_quem_responde_pelo_pedido_fica_sabendo_que_ele_parou_sem_ver_quem_respondeu(client, duarte):
    p = duarte.p
    responder(duarte.caso, p["otavio"], confirma=False, observacao="Falei com a Helena hoje cedo")
    for quem in ("marina", "bruno"):
        client.force_login(p[quem])
        assert "não bastam para este pedido seguir" not in _pagina(
            client.get(reverse("caso", args=[duarte.caso.codigo])))

    responder(duarte.caso, p["livia"], confirma=False)
    for quem in ("marina", "bruno"):
        client.force_login(p[quem])
        pagina = _pagina(client.get(reverse("caso", args=[duarte.caso.codigo])))
        assert "As respostas das pessoas de confiança não bastam para este pedido seguir." in pagina
        for escondido in ("Otávio", "Lívia", "Falei com a Helena", "Não confirmou", "Cancelar o caso"):
            assert escondido not in pagina, escondido


def test_sem_negativas_ninguem_ve_alerta(client, duarte):
    client.force_login(duarte.p["julia"])
    assert "não são suficientes" not in _pagina(client.get(reverse("caso", args=[duarte.caso.codigo])))
    assert "Casos sem confirmação possível" not in _pagina(client.get(reverse("painel")))
    assert "Falta de confirmação." not in _pagina(client.get(reverse("caso_cancelar", args=[duarte.caso.codigo])))

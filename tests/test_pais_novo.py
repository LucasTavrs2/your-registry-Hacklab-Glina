"""Testes de Costa Nova dentro do sistema (RF15), com banco.

Só rodam quando existe regras/CNV.yaml. Antes do arquivo, o pedido da Sofia é
negado por falta de regra. Depois dele, um caso novo avalia a Sofia pela
regra de Costa Nova, sem nenhuma linha de código para o país, e o pedido
antigo, já encerrado, não reabre.

O que o parecer novo precisa trazer está em casos/10-sofia-costa-nova.json:
os testes comparam com esse arquivo, e não com números escritos aqui.

Tests of Costa Nova inside the system (RF15), with database.

They only run when regras/CNV.yaml exists. Before the file, Sofia's request
is denied for lack of a rule. After it, a new case evaluates Sofia under the
Costa Nova rule, with not a single line of code for the country, and the old
request, already closed, does not reopen.

What the new opinion must carry is in casos/10-sofia-costa-nova.json: the
tests compare against that file, not against numbers written here.
"""
import json
from pathlib import Path

import pytest
from django.core.management import call_command

from cartorio import estados as e
from cartorio import exigencias as modulo_das_exigencias
from cartorio import parecer as modulo_do_parecer
from cartorio.confirmacoes import pedidos_sem_confirmacao_possivel, responder
from cartorio.exigencias import minimo_de_confirmacoes, versao_das_regras
from cartorio.models import Parecer, Pedido, Usuario
from cartorio.parecer import emitir_parecer, ultimo_parecer
from cartorio.pedidos import abrir_caso, cancelar_caso, executar
from cartorio.verificacao import concluir_envio, documentos_exigidos, enviar_documento
from motor import carregar_regras

RAIZ = Path(__file__).resolve().parent.parent
CASO_10 = RAIZ / "casos" / "10-sofia-costa-nova.json"

pytestmark = pytest.mark.skipif(
    not (RAIZ / "regras" / "CNV.yaml").exists() or not CASO_10.exists(),
    reason="Costa Nova ainda não tem arquivo de regra nem o caso 10.")

PESSOAS_DE_CONFIANCA = ["ivo", "nadia", "raul"]


@pytest.fixture
def perfis(db):
    call_command("criar_demo")
    return {usuario.username: usuario for usuario in Usuario.objects.filter(demo=True)}


def _esperado():
    return json.loads(CASO_10.read_text(encoding="utf-8"))["parecer_esperado"]


def _da_sofia(caso):
    return caso.pedidos.get(beneficiario__nome="Sofia Mendes")


def _verificar(pedido, responsavel):
    """Envia todos os documentos que as regras do pedido exigem, sejam quais forem, e conclui.

    Submits every document the request's rules require, whatever they are, and concludes.
    """
    pedido = executar(pedido, e.INICIAR_VERIFICACAO, responsavel)
    for documento in documentos_exigidos(pedido):
        enviar_documento(pedido, documento["tipo"], responsavel)
    return concluir_envio(pedido, responsavel)


def _recarregar(pedido):
    return Pedido.objects.get(pk=pedido.pk)


def _esconder_costa_nova(monkeypatch):
    """Faz o sistema enxergar as regras como eram antes do arquivo de Costa Nova.

    Makes the system see the rules as they were before the Costa Nova file.
    """
    sem_costa_nova = {pais: regra for pais, regra in carregar_regras().items() if pais != "CNV"}
    for modulo in (modulo_do_parecer, modulo_das_exigencias):
        monkeypatch.setattr(modulo, "carregar_regras", lambda: sem_costa_nova)


def test_caso_novo_avalia_a_sofia_e_o_pedido_antigo_nao_reabre(perfis, monkeypatch):
    p = perfis
    # Antes do arquivo: o motor nega o pedido da Sofia por falta de regra, e o pedido é encerrado.
    # Before the file: the engine denies Sofia's request for lack of a rule, and the request is closed.
    with monkeypatch.context() as antes:
        _esconder_costa_nova(antes)
        antigo = abrir_caso(p["alvaro"], comunicado_por=p["renato"])
        responder(antigo, p["ivo"], confirma=True)
        responder(antigo, p["nadia"], confirma=True)
        pedido_antigo = _verificar(_da_sofia(antigo), p["sofia"])
        assert pedido_antigo.estado == e.ENCERRADO
        assert ultimo_parecer(pedido_antigo).decisao == "nega"

    # O arquivo de Costa Nova entra. O pedido antigo, já encerrado, não é avaliado de novo.
    # The Costa Nova file comes in. The old request, already closed, is not evaluated again.
    assert emitir_parecer(pedido_antigo).estado == e.ENCERRADO
    call_command("emitir_pareceres")
    assert _recarregar(pedido_antigo).estado == e.ENCERRADO
    assert Parecer.objects.filter(pedido=pedido_antigo).count() == 1

    # Um caso novo só existe com outra comunicação, depois de o caso antigo ser cancelado.
    # A new case only exists with another report, after the old case is cancelled.
    cancelar_caso(antigo, p["julia"], "Caso refeito depois da regra de Costa Nova")
    novo = abrir_caso(p["alvaro"], comunicado_por=p["renato"])
    for nome in PESSOAS_DE_CONFIANCA:
        responder(novo, p[nome], confirma=True)
    pedido_novo = _verificar(_da_sofia(novo), p["sofia"])

    esperado = _esperado()
    resultado = ultimo_parecer(pedido_novo).resultado
    assert resultado["decisao"] == esperado["decisao"] == "aprova"
    assert resultado["regras_aplicadas"] == esperado["regras_aplicadas"]
    assert {"pais": "CNV", "versao": "1.0"} in resultado["regras_aplicadas"]
    assert resultado["pendencias"] == esperado["pendencias"] == []
    assert resultado["exigencias"] == esperado["exigencias"]
    assert pedido_novo.estado == e.PRAZO_CONTESTACAO
    assert "CNV v1.0" in versao_das_regras(pedido_novo)

    # O pedido antigo continua como estava, com o parecer que recebeu na época.
    # The old request stays as it was, with the opinion it got at the time.
    assert _recarregar(pedido_antigo).estado == e.ENCERRADO
    assert ultimo_parecer(pedido_antigo).decisao == "nega"
    assert pedido_novo.pk != pedido_antigo.pk


def test_pedido_da_sofia_espera_as_confirmacoes_que_a_regra_dela_exige(perfis):
    p = perfis
    caso = abrir_caso(p["alvaro"], comunicado_por=p["renato"])
    sofia = _da_sofia(caso)
    # O número vem do arquivo de regra, e não deste teste.
    # The number comes from the rule file, not from this test.
    exigidas = minimo_de_confirmacoes(sofia)[0]

    # Com uma confirmação a menos do que a regra pede, o pedido espera.
    # With one confirmation fewer than the rule asks for, the request waits.
    for nome in PESSOAS_DE_CONFIANCA[:exigidas - 1]:
        responder(caso, p[nome], confirma=True)
    sofia = _verificar(sofia, p["sofia"])
    assert sofia.estado == e.AGUARDANDO_CONFIRMACOES
    assert pedidos_sem_confirmacao_possivel(caso) == []

    # A confirmação que faltava leva o pedido ao parecer, e o motor aprova.
    # The missing confirmation takes the request to the opinion, and the engine approves.
    responder(caso, p[PESSOAS_DE_CONFIANCA[exigidas - 1]], confirma=True)
    assert _recarregar(sofia).estado == e.PRAZO_CONTESTACAO

"""Testes do cadastro de beneficiários com histórico (RF1).

Tests of the beneficiary registration with history (RF1).
"""
from datetime import date
from decimal import Decimal

import pytest
from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.urls import reverse

from cartorio.cadastro import CadastroInvalido, criar_versao, versao_vigente
from cartorio.models import Beneficiario, Usuario, VersaoCadastro


@pytest.fixture
def pessoas(db):
    def criar(username, nome, sobrenome, papel):
        return Usuario.objects.create_user(
            username=username, first_name=nome, last_name=sobrenome, papel=papel)

    return {
        "titular": criar("titular", "Helena", "Duarte", "titular"),
        "outro_titular": criar("outro", "Álvaro", "Mendes", "titular"),
        "marina": criar("marina", "Marina", "Duarte", "beneficiario"),
        "bruno": criar("bruno", "Bruno", "Duarte", "representante"),
        "confianca": [
            criar("otavio", "Otávio", "Reis", "pessoa_confianca"),
            criar("livia", "Lívia", "Duarte", "pessoa_confianca"),
            criar("sergio", "Sérgio", "Pires", "pessoa_confianca"),
        ],
    }


def _filhos(pessoas, percentual_marina="60", percentual_caio="40"):
    return [
        {"nome": "Marina Duarte", "pais": "ALV", "data_nascimento": date(1992, 5, 10),
         "percentual": Decimal(percentual_marina), "usuario": pessoas["marina"]},
        {"nome": "Caio Duarte", "pais": "ALV", "data_nascimento": date(2011, 8, 20),
         "percentual": Decimal(percentual_caio), "representante": pessoas["bruno"]},
    ]


def _criar(pessoas, beneficiarios=None, confianca=None, **extras):
    titular = pessoas["titular"]
    return criar_versao(
        titular=titular,
        criada_por=extras.pop("criada_por", titular),
        beneficiarios=_filhos(pessoas) if beneficiarios is None else beneficiarios,
        pessoas_confianca=pessoas["confianca"] if confianca is None else confianca,
        **extras,
    )


# --- Regras do cadastro / Registration rules --------------------------------

def test_primeira_versao_recebe_o_numero_1(pessoas):
    versao = _criar(pessoas)
    assert versao.numero == 1
    assert [b.nome for b in versao.beneficiarios.all()] == ["Marina Duarte", "Caio Duarte"]
    assert versao.pessoas_confianca.count() == 3


def test_alterar_cria_versao_nova_e_mantem_a_anterior(pessoas):
    primeira = _criar(pessoas)
    segunda = _criar(pessoas, beneficiarios=_filhos(pessoas, "70", "30"), motivo="Ajuste dos percentuais")

    assert segunda.numero == 2
    assert versao_vigente(pessoas["titular"]).pk == segunda.pk
    # A versão 1 continua intacta no histórico.
    # Version 1 stays intact in the history.
    assert [b.percentual for b in primeira.beneficiarios.all()] == [Decimal("60"), Decimal("40")]
    assert VersaoCadastro.objects.filter(titular=pessoas["titular"]).count() == 2


def test_soma_diferente_de_100_e_rejeitada(pessoas):
    with pytest.raises(CadastroInvalido) as erro:
        _criar(pessoas, beneficiarios=_filhos(pessoas, "60", "30"))
    assert any("precisam somar 100%" in mensagem for mensagem in erro.value.erros)
    assert VersaoCadastro.objects.count() == 0


def test_percentual_zero_e_rejeitado(pessoas):
    with pytest.raises(CadastroInvalido):
        _criar(pessoas, beneficiarios=_filhos(pessoas, "100", "0"))


def test_beneficiario_duplicado_e_rejeitado(pessoas):
    repetido = [
        {"nome": "Caio Duarte", "pais": "ALV", "data_nascimento": date(2011, 8, 20), "percentual": Decimal("50")},
        {"nome": "  caio duarte ", "pais": "ALV", "data_nascimento": date(2011, 8, 20), "percentual": Decimal("50")},
    ]
    with pytest.raises(CadastroInvalido) as erro:
        _criar(pessoas, beneficiarios=repetido)
    assert any("mais de uma vez" in mensagem for mensagem in erro.value.erros)


def test_sem_beneficiario_e_rejeitado(pessoas):
    with pytest.raises(CadastroInvalido):
        _criar(pessoas, beneficiarios=[])


def test_exige_tres_pessoas_de_confianca_diferentes(pessoas):
    otavio, livia, _ = pessoas["confianca"]
    with pytest.raises(CadastroInvalido):
        _criar(pessoas, confianca=[otavio, livia])
    with pytest.raises(CadastroInvalido):
        _criar(pessoas, confianca=[otavio, livia, livia])


def test_beneficiario_nao_pode_ser_pessoa_de_confianca(pessoas):
    otavio, livia, _ = pessoas["confianca"]
    with pytest.raises(CadastroInvalido) as erro:
        _criar(pessoas, confianca=[otavio, livia, pessoas["marina"]])
    assert any("não pode ser pessoa de confiança" in mensagem for mensagem in erro.value.erros)


def test_so_o_titular_altera_o_proprio_cadastro(pessoas):
    with pytest.raises(PermissionDenied):
        _criar(pessoas, criada_por=pessoas["outro_titular"])
    assert VersaoCadastro.objects.count() == 0


def test_versao_e_beneficiario_nao_podem_ser_editados(pessoas):
    versao = _criar(pessoas)
    versao.motivo = "Tentativa de reescrever o histórico"
    with pytest.raises(RuntimeError):
        versao.save()

    beneficiario = versao.beneficiarios.first()
    beneficiario.percentual = Decimal("99")
    with pytest.raises(RuntimeError):
        beneficiario.save()
    with pytest.raises(RuntimeError):
        beneficiario.delete()


def test_idade_e_calculada_na_data_de_referencia(pessoas):
    versao = _criar(pessoas)
    caio = versao.beneficiarios.get(nome="Caio Duarte")
    assert caio.idade_em(date(2026, 11, 28)) == 15
    # Um dia antes do aniversário ainda conta a idade anterior.
    # One day before the birthday the previous age still counts.
    assert caio.idade_em(date(2026, 8, 19)) == 14
    assert caio.idade_em(date(2026, 8, 20)) == 15


# --- Carga de demonstração / Demo data ---------------------------------------

@pytest.fixture
def demo(db):
    call_command("criar_demo")


def test_carga_helena_tem_duas_versoes_e_a_revogacao(demo):
    helena = Usuario.objects.get(username="helena")
    versoes = list(VersaoCadastro.objects.filter(titular=helena).order_by("numero"))
    assert [versao.numero for versao in versoes] == [1, 2]
    assert [b.nome for b in versoes[0].beneficiarios.all()] == ["Paulo Antunes"]

    vigente = versao_vigente(helena)
    assert vigente.numero == 2
    assert {b.nome: b.percentual for b in vigente.beneficiarios.all()} == {
        "Marina Duarte": Decimal("60"),
        "Caio Duarte": Decimal("40"),
    }
    assert helena.posicao.cotas == 1000


def test_carga_alvaro_tem_beneficiarios_em_tres_paises(demo):
    alvaro = Usuario.objects.get(username="alvaro")
    vigente = versao_vigente(alvaro)
    assert {b.pais for b in vigente.beneficiarios.all()} == {"BRI", "ALV", "CNV"}
    assert sum(b.percentual for b in vigente.beneficiarios.all()) == Decimal("100")


def test_carga_pode_rodar_duas_vezes_sem_duplicar(demo):
    call_command("criar_demo")
    assert VersaoCadastro.objects.count() == 3
    assert Beneficiario.objects.count() == 6


# --- Telas do titular / Holder screens ---------------------------------------

def test_tela_mostra_a_versao_vigente_e_o_historico(client, demo):
    client.force_login(Usuario.objects.get(username="helena"))
    pagina = client.get(reverse("cadastro")).content.decode()
    assert "Versão vigente: 2" in pagina
    assert "Marina Duarte" in pagina
    assert "60%" in pagina
    assert "Ver versão 1" in pagina


def test_versao_antiga_continua_consultavel(client, demo):
    client.force_login(Usuario.objects.get(username="helena"))
    resposta = client.get(reverse("cadastro_versao", args=[1]))
    assert resposta.status_code == 200
    pagina = resposta.content.decode()
    assert "Paulo Antunes" in pagina
    assert "não vale mais" in pagina


def test_titular_nao_ve_versao_de_outro_titular(client, demo):
    client.force_login(Usuario.objects.get(username="alvaro"))
    # Álvaro só tem a versão 1; a versão 2 é da Helena.
    # Álvaro only has version 1; version 2 belongs to Helena.
    assert client.get(reverse("cadastro_versao", args=[2])).status_code == 404


def test_cadastro_e_so_para_o_papel_de_titular(client, demo):
    client.force_login(Usuario.objects.get(username="marina"))
    assert client.get(reverse("cadastro")).status_code == 403
    assert client.get(reverse("cadastro_editar")).status_code == 403


def _formulario(demo_usuarios, percentual_marina, percentual_caio):
    return {
        "nome_0": "Marina Duarte", "pais_0": "ALV", "nascimento_0": "1992-05-10",
        "percentual_0": percentual_marina, "usuario_0": str(demo_usuarios["marina"].pk),
        "nome_1": "Caio Duarte", "pais_1": "ALV", "nascimento_1": "2011-08-20",
        "percentual_1": percentual_caio, "representante_1": str(demo_usuarios["bruno"].pk),
        "confianca_0": str(demo_usuarios["otavio"].pk),
        "confianca_1": str(demo_usuarios["livia"].pk),
        "confianca_2": str(demo_usuarios["sergio"].pk),
        "motivo": "Ajuste dos percentuais",
    }


def test_titular_altera_pelo_formulario_e_gera_versao_3(client, demo):
    usuarios = {usuario.username: usuario for usuario in Usuario.objects.filter(demo=True)}
    client.force_login(usuarios["helena"])

    resposta = client.post(reverse("cadastro_editar"), _formulario(usuarios, "70", "30"))
    assert resposta.status_code == 302

    vigente = versao_vigente(usuarios["helena"])
    assert vigente.numero == 3
    assert vigente.motivo == "Ajuste dos percentuais"
    caio = vigente.beneficiarios.get(nome="Caio Duarte")
    assert caio.percentual == Decimal("30")
    assert caio.representante_id == usuarios["bruno"].pk


def test_formulario_com_soma_errada_mostra_o_erro_e_nao_grava(client, demo):
    usuarios = {usuario.username: usuario for usuario in Usuario.objects.filter(demo=True)}
    client.force_login(usuarios["helena"])

    resposta = client.post(reverse("cadastro_editar"), _formulario(usuarios, "70", "20"))
    assert resposta.status_code == 200
    assert "precisam somar 100%" in resposta.content.decode()
    assert versao_vigente(usuarios["helena"]).numero == 2

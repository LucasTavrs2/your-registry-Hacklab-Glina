"""Testes da porta de entrada e das duas áreas: Portal de Sucessão e Painel da Instituição.

Tests of the front door and the two areas: Succession Portal and Institution Panel.
"""
import pytest
from django.core.management import call_command
from django.urls import reverse


@pytest.fixture
def perfis(db):
    call_command("criar_demo")


def _pagina(resposta):
    return resposta.content.decode()


# --- Porta de entrada / Front door --------------------------------------------

def test_porta_de_entrada_oferece_as_duas_areas(client, perfis):
    resposta = client.get(reverse("entrada"))
    assert resposta.status_code == 200
    pagina = _pagina(resposta)
    assert "Por onde você quer entrar?" in pagina
    assert reverse("inicio") + "?area=portal" in pagina
    assert reverse("inicio") + "?area=instituicao" in pagina
    assert "Portal de Sucessão" in pagina
    assert "Painel da Instituição" in pagina


def test_porta_de_entrada_fica_na_raiz_do_site(client, perfis):
    assert reverse("entrada") == "/"


def test_porta_de_entrada_traz_o_roteiro_e_o_reinicio(client, perfis):
    pagina = _pagina(client.get(reverse("entrada")))
    assert "Roteiro para ver o fluxo completo" in pagina
    assert reverse("reiniciar_demonstracao") in pagina
    assert reverse("recebi_aviso") in pagina


def test_porta_de_entrada_nao_tem_botao_de_entrar_direto(client, perfis):
    # A porta só leva às áreas; entrar com um perfil acontece na tela de cada área.
    # The door only leads to the areas; signing in with a profile happens on each area's screen.
    assert "Entrar como" not in _pagina(client.get(reverse("entrada")))


def test_porta_de_entrada_avisa_quando_ainda_ha_um_perfil_ativo(client, perfis):
    client.post(reverse("entrar_como", args=["clara"]))
    pagina = _pagina(client.get(reverse("entrada")))
    assert "Você ainda está como" in pagina
    assert "Clara Mendes (Beneficiário)" in pagina


def test_fora_do_modo_de_demonstracao_a_porta_nao_oferece_o_reinicio(client, perfis, settings):
    settings.MODO_DEMONSTRACAO = False
    assert reverse("reiniciar_demonstracao") not in _pagina(client.get(reverse("entrada")))


# --- Portal de Sucessão / Succession Portal ------------------------------------

def test_portal_mostra_so_os_papeis_de_clientes_e_familia(client, perfis):
    pagina = _pagina(client.get(reverse("inicio"), {"area": "portal"}))
    assert "<h1>Portal de Sucessão</h1>" in pagina
    for codigo in ("titular", "beneficiario", "representante", "pessoa_confianca"):
        assert f"?papel={codigo}" in pagina
    for da_equipe in ("renato", "julia", "marcos"):
        assert reverse("entrar_como", args=[da_equipe]) not in pagina


def test_portal_usa_a_barra_verde(client, perfis):
    pagina = _pagina(client.get(reverse("inicio"), {"area": "portal"}))
    assert '<body class="portal">' in pagina


def test_portal_leva_ao_painel_da_instituicao(client, perfis):
    pagina = _pagina(client.get(reverse("inicio"), {"area": "portal"}))
    assert reverse("inicio") + "?area=instituicao" in pagina


def test_escolha_da_pessoa_de_um_papel_do_portal_continua_no_portal(client, perfis):
    pagina = _pagina(client.get(reverse("inicio"), {"papel": "beneficiario"}))
    assert '<body class="portal">' in pagina
    assert reverse("inicio") + "?area=portal" in pagina


# --- Painel da Instituição / Institution Panel ---------------------------------

def test_painel_da_instituicao_mostra_so_a_equipe(client, perfis):
    pagina = _pagina(client.get(reverse("inicio"), {"area": "instituicao"}))
    assert "<h1>Painel da Instituição</h1>" in pagina
    for nome in ("Renato", "Júlia", "Marcos"):
        assert f"Entrar como {nome}" in pagina
    for codigo in ("titular", "beneficiario", "representante", "pessoa_confianca"):
        assert f"?papel={codigo}" not in pagina


def test_painel_da_instituicao_usa_a_barra_escura(client, perfis):
    pagina = _pagina(client.get(reverse("inicio"), {"area": "instituicao"}))
    assert "<body>" in pagina
    assert '<body class="portal">' not in pagina


def test_painel_da_instituicao_leva_ao_portal(client, perfis):
    pagina = _pagina(client.get(reverse("inicio"), {"area": "instituicao"}))
    assert reverse("inicio") + "?area=portal" in pagina


# --- Botão de voltar / Back button ---------------------------------------------

@pytest.mark.parametrize("area", ["portal", "instituicao", ""])
def test_a_lista_de_papeis_tem_botao_de_voltar_para_a_porta_de_entrada(client, perfis, area):
    pagina = _pagina(client.get(reverse("inicio"), {"area": area}))
    assert f'<a class="botao secundario" href="{reverse("entrada")}">' in pagina
    assert "Voltar para o início" in pagina


@pytest.mark.parametrize("papel, area, nome", [
    ("beneficiario", "portal", "Portal de Sucessão"),
    ("pessoa_confianca", "portal", "Portal de Sucessão"),
])
def test_a_escolha_da_pessoa_tem_botao_de_voltar_para_a_area(client, perfis, papel, area, nome):
    pagina = _pagina(client.get(reverse("inicio"), {"papel": papel}))
    assert f'<a class="botao secundario" href="{reverse("inicio")}?area={area}">' in pagina
    assert f"Voltar para o {nome}" in pagina


def test_a_porta_de_entrada_nao_tem_botao_de_voltar(client, perfis):
    # A porta é a primeira tela: não há para onde voltar.
    # The door is the first screen: there is nowhere to go back to.
    assert "Voltar para o início" not in _pagina(client.get(reverse("entrada")))


# --- Todos os perfis / Every profile -------------------------------------------

@pytest.mark.parametrize("area", ["", "inventada"])
def test_sem_area_conhecida_a_tela_mostra_todos_os_papeis(client, perfis, area):
    pagina = _pagina(client.get(reverse("inicio"), {"area": area}))
    assert "Quem você quer ser?" in pagina
    assert "?papel=titular" in pagina
    assert "Entrar como Renato" in pagina


def test_as_duas_areas_juntas_alcancam_todos_os_perfis(client, perfis):
    from cartorio.demo import PERFIS_DEMO
    from cartorio.models import Usuario

    paginas = ""
    for area in ("portal", "instituicao"):
        paginas += _pagina(client.get(reverse("inicio"), {"area": area}))
    for codigo, _ in Usuario.Papel.choices:
        paginas += _pagina(client.get(reverse("inicio"), {"papel": codigo}))
    for perfil in PERFIS_DEMO:
        assert reverse("entrar_como", args=[perfil["username"]]) in paginas


def test_a_marca_do_topo_leva_a_porta_de_entrada(client, perfis):
    pagina = _pagina(client.get(reverse("inicio")))
    assert f'<a href="{reverse("entrada")}" translate="no">Your Registry</a>' in pagina

"""Testes dos perfis de demonstração e do acesso sem senha.

Tests of the demo profiles and the password-free access.
"""
import pytest
from django.core.management import call_command
from django.urls import reverse

from cartorio.demo import PERFIS_DEMO
from cartorio.models import Usuario


@pytest.fixture
def perfis(db):
    call_command("criar_demo")


def test_comando_cria_todos_os_perfis(perfis):
    assert Usuario.objects.filter(demo=True).count() == len(PERFIS_DEMO)


def test_comando_pode_rodar_duas_vezes(perfis):
    call_command("criar_demo")
    assert Usuario.objects.filter(demo=True).count() == len(PERFIS_DEMO)


def test_perfis_de_demonstracao_nao_tem_senha(perfis):
    assert not any(usuario.has_usable_password() for usuario in Usuario.objects.filter(demo=True))


def _pagina(resposta):
    return resposta.content.decode()


# --- Tela de entrada: primeiro o papel, depois a pessoa ----------------------
# --- Entry screen: first the role, then the person ---------------------------

def test_tela_de_entrada_mostra_os_sete_papeis(client, perfis):
    resposta = client.get(reverse("inicio"))
    assert resposta.status_code == 200
    pagina = _pagina(resposta)
    assert "Quem você quer ser?" in pagina
    for papel in ("Titular", "Beneficiário", "Representante legal", "Pessoa de confiança",
                  "Assessor", "Analista", "Auditor"):
        assert papel in pagina


def test_papel_com_uma_pessoa_so_ja_tem_o_botao_de_entrar(client, perfis):
    pagina = _pagina(client.get(reverse("inicio")))
    for nome in ("Renato", "Júlia", "Marcos"):
        assert f"Entrar como {nome}" in pagina


def test_papel_com_varias_pessoas_leva_para_a_escolha_da_pessoa(client, perfis):
    pagina = _pagina(client.get(reverse("inicio")))
    assert "Entrar como Helena" not in pagina
    assert "Entrar como Marina" not in pagina
    # O papel de representante tem duas pessoas: o representante legal do Caio e a representante local da Clara.
    # The representative role has two people: Caio's legal representative and Clara's local representative.
    assert "Entrar como Bruno" not in pagina
    for codigo in ("titular", "beneficiario", "representante", "pessoa_confianca"):
        assert f"?papel={codigo}" in pagina


def test_escolha_da_pessoa_mostra_so_as_pessoas_daquele_papel(client, perfis):
    pagina = _pagina(client.get(reverse("inicio"), {"papel": "beneficiario"}))
    assert "Beneficiário: quem você quer ser?" in pagina
    for nome in ("Marina", "Clara", "Tiago", "Sofia"):
        assert f"Entrar como {nome}" in pagina
    assert "Entrar como Helena" not in pagina
    assert "Entrar como Renato" not in pagina
    # Cada pessoa aparece com a família, para não confundir as duas famílias.
    # Each person is shown with their family, so the two families are not mixed up.
    assert "Família Duarte (Alvor)" in pagina
    assert "Família Mendes (Brisa, Alvor e Costa Nova)" in pagina


def test_papel_desconhecido_volta_para_a_lista_de_papeis(client, perfis):
    pagina = _pagina(client.get(reverse("inicio"), {"papel": "inventado"}))
    assert "Quem você quer ser?" in pagina


def test_todo_perfil_de_demonstracao_pode_ser_alcancado_pela_tela(client, perfis):
    paginas = _pagina(client.get(reverse("inicio")))
    for codigo, _ in Usuario.Papel.choices:
        paginas += _pagina(client.get(reverse("inicio"), {"papel": codigo}))
    for perfil in PERFIS_DEMO:
        assert reverse("entrar_como", args=[perfil["username"]]) in paginas


# --- Quem está usando o sistema / Who is using the system --------------------

def test_faixa_do_topo_diz_quem_esta_usando_o_sistema(client, perfis):
    client.post(reverse("entrar_como", args=["clara"]))
    for endereco in (reverse("painel"), reverse("recebi_aviso")):
        pagina = _pagina(client.get(endereco))
        assert "Você está usando o sistema como" in pagina
        assert "Clara Mendes" in pagina
        assert "papel-beneficiario" in pagina
        assert "Família Mendes" in pagina


def test_sem_login_nao_ha_faixa(client, perfis):
    assert "Você está usando o sistema como" not in _pagina(client.get(reverse("inicio")))


def test_painel_avisa_a_troca_de_perfil_uma_unica_vez(client, perfis):
    client.post(reverse("entrar_como", args=["renato"]))
    client.get(reverse("painel"))
    client.post(reverse("sair"))
    client.post(reverse("entrar_como", args=["clara"]))

    pagina = _pagina(client.get(reverse("painel")))
    assert "Perfil trocado." in pagina
    assert "Você saiu de Renato Lima (Assessor)" in pagina
    assert "Clara Mendes (Beneficiário)" in pagina

    # Ao recarregar, o aviso já não aparece, e o nome do perfil anterior também não.
    # On reload, the notice is gone, and so is the previous profile's name.
    pagina = _pagina(client.get(reverse("painel")))
    assert "Perfil trocado." not in pagina
    assert "Renato" not in pagina


def test_troca_direta_sem_sair_tambem_e_avisada(client, perfis):
    client.post(reverse("entrar_como", args=["helena"]))
    client.post(reverse("entrar_como", args=["marina"]))
    pagina = _pagina(client.get(reverse("painel")))
    assert "Você saiu de Helena Duarte (Titular)" in pagina
    assert "Marina Duarte (Beneficiário)" in pagina


def test_primeira_entrada_nao_fala_em_perfil_anterior(client, perfis):
    client.post(reverse("entrar_como", args=["marina"]))
    pagina = _pagina(client.get(reverse("painel")))
    assert "Você entrou." in pagina
    assert "Perfil trocado." not in pagina


def test_tela_de_entrada_avisa_quando_ainda_ha_um_perfil_ativo(client, perfis):
    client.post(reverse("entrar_como", args=["clara"]))
    pagina = _pagina(client.get(reverse("inicio")))
    assert "Você ainda está como" in pagina
    assert "Clara Mendes (Beneficiário)" in pagina


def test_entrar_como_perfil_de_demonstracao(client, perfis):
    resposta = client.post(reverse("entrar_como", args=["helena"]))
    assert resposta.status_code == 302
    assert resposta.url == reverse("painel")

    painel = client.get(reverse("painel"))
    assert painel.status_code == 200
    assert "Helena Duarte" in painel.content.decode()


def test_entrar_como_exige_post(client, perfis):
    # Um simples link (GET) não pode trocar o usuário da sessão.
    # A plain link (GET) must not switch the session user.
    resposta = client.get(reverse("entrar_como", args=["helena"]))
    assert resposta.status_code == 405


@pytest.mark.django_db
def test_nao_entra_como_usuario_que_nao_e_demonstracao(client):
    # Contas reais nunca entram pelo botão, mesmo que alguém adivinhe o nome.
    # Real accounts never sign in through the button, even if someone guesses the name.
    Usuario.objects.create_user(username="conta-real", password="uma-senha-qualquer-123")
    resposta = client.post(reverse("entrar_como", args=["conta-real"]))
    assert resposta.status_code == 404


@pytest.mark.django_db
def test_nao_entra_como_administrador_marcado_como_demonstracao(client):
    Usuario.objects.create_user(username="admin-demo", demo=True, is_staff=True, is_superuser=True)
    resposta = client.post(reverse("entrar_como", args=["admin-demo"]))
    assert resposta.status_code == 404


@pytest.mark.django_db
def test_painel_exige_login(client):
    resposta = client.get(reverse("painel"))
    assert resposta.status_code == 302
    assert resposta.url.startswith(reverse("inicio"))

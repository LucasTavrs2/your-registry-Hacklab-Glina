"""Telas do núcleo do Cartório Digital.

Views of the Digital Registry core.
"""
from datetime import date
from decimal import Decimal, InvalidOperation

from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from cartorio.cadastro import TOTAL_PESSOAS_CONFIANCA, CadastroInvalido, criar_versao, versao_vigente
from cartorio.demo import GRUPOS, PERFIS_DEMO
from cartorio.models import Usuario, VersaoCadastro
from cartorio.paises import PAISES
from cartorio.permissoes import papel_exigido

# Quantas linhas de beneficiário o formulário mostra.
# How many beneficiary rows the form shows.
LINHAS_BENEFICIARIOS = 5


def inicio(request):
    """Página inicial: lista os perfis de demonstração, agrupados por família.

    Home page: lists the demo profiles, grouped by family.
    """
    existentes = {usuario.username: usuario for usuario in Usuario.objects.filter(demo=True)}
    grupos = []
    for nome in GRUPOS:
        perfis = [
            {"usuario": existentes[perfil["username"]], "descricao": perfil["descricao"]}
            for perfil in PERFIS_DEMO
            if perfil["grupo"] == nome and perfil["username"] in existentes
        ]
        if perfis:
            grupos.append({"nome": nome, "perfis": perfis})
    return render(request, "cartorio/inicio.html", {"grupos": grupos})


@require_POST
def entrar_como(request, username):
    """Entra como um perfil de demonstração, sem senha.

    Só vale para perfis fictícios (demo=True) que não são administradores.
    É o acesso de teste pronto exigido pelo edital (item 9.2-A, letra d).

    Signs in as a demo profile, with no password.

    Only works for fictional profiles (demo=True) that are not administrators.
    This is the ready-made test access required by the rules (item 9.2-A, d).
    """
    try:
        usuario = Usuario.objects.get(
            username=username,
            demo=True,
            is_active=True,
            is_staff=False,
            is_superuser=False,
        )
    except Usuario.DoesNotExist:
        raise Http404("Perfil de demonstração não encontrado.")
    login(request, usuario, backend="django.contrib.auth.backends.ModelBackend")
    return redirect("painel")


@require_POST
def sair(request):
    """Sai do perfil atual e volta para a escolha de perfis.

    Signs out of the current profile and goes back to the profile picker.
    """
    logout(request)
    return redirect("inicio")


@login_required
def painel(request):
    """Painel do perfil que entrou. As ações de cada papel entram aqui.

    Dashboard of the signed-in profile. Each role's actions will live here.
    """
    return render(request, "cartorio/painel.html")


# ---------------------------------------------------------------------------
# RF1: cadastro de beneficiários, com histórico.
# RF1: beneficiary registration, with history.
# ---------------------------------------------------------------------------

@papel_exigido("titular")
def cadastro(request):
    """Mostra a versão vigente do cadastro do titular e o histórico de versões.

    Shows the current version of the holder's registration and the version history.
    """
    contexto = {
        "vigente": versao_vigente(request.user),
        "historico": VersaoCadastro.objects.filter(titular=request.user),
        "posicao": getattr(request.user, "posicao", None),
    }
    return render(request, "cartorio/cadastro.html", contexto)


@papel_exigido("titular")
def cadastro_versao(request, numero):
    """Mostra uma versão antiga do cadastro, só para leitura.

    Shows an old version of the registration, read-only.
    """
    versao = get_object_or_404(VersaoCadastro, titular=request.user, numero=numero)
    vigente = versao_vigente(request.user)
    return render(request, "cartorio/cadastro_versao.html", {"versao": versao, "vigente": vigente})


@papel_exigido("titular")
def cadastro_editar(request):
    """Formulário de alteração: salvar sempre cria uma versão nova.

    Change form: saving always creates a new version.
    """
    vigente = versao_vigente(request.user)
    erros = []

    if request.method == "POST":
        linhas, beneficiarios, erros = _ler_beneficiarios(request.POST)
        ids_confianca = [request.POST.get(f"confianca_{i}", "") for i in range(TOTAL_PESSOAS_CONFIANCA)]
        instrucoes = request.POST.get("instrucoes", "").strip()
        motivo = request.POST.get("motivo", "").strip()

        encontradas = {
            str(usuario.pk): usuario
            for usuario in Usuario.objects.filter(pk__in=[i for i in ids_confianca if i.isdigit()])
        }
        pessoas = [encontradas[i] for i in ids_confianca if i in encontradas]

        if not erros:
            try:
                criar_versao(
                    titular=request.user,
                    criada_por=request.user,
                    beneficiarios=beneficiarios,
                    pessoas_confianca=pessoas,
                    instrucoes=instrucoes,
                    motivo=motivo,
                )
                return redirect("cadastro")
            except CadastroInvalido as invalido:
                erros = invalido.erros
    else:
        linhas, ids_confianca, instrucoes = _valores_iniciais(vigente)
        motivo = ""

    contexto = {
        "vigente": vigente,
        "erros": erros,
        "linhas": linhas,
        "confianca": [
            {"indice": i, "numero": i + 1, "valor": ids_confianca[i]}
            for i in range(TOTAL_PESSOAS_CONFIANCA)
        ],
        "instrucoes": instrucoes,
        "motivo": motivo,
        "paises": list(PAISES.items()),
        "opcoes_usuario": _opcoes(Usuario.Papel.BENEFICIARIO),
        "opcoes_representante": _opcoes(Usuario.Papel.REPRESENTANTE),
        "opcoes_confianca": _opcoes(Usuario.Papel.PESSOA_CONFIANCA),
    }
    return render(request, "cartorio/cadastro_editar.html", contexto)


def _opcoes(papel):
    """Perfis de um papel, prontos para um campo de seleção.

    Profiles of one role, ready for a select field.
    """
    usuarios = Usuario.objects.filter(papel=papel, is_active=True).order_by("first_name", "last_name")
    return [{"id": str(usuario.pk), "nome": usuario.get_full_name() or usuario.username} for usuario in usuarios]


def _linha_vazia(indice):
    return {"indice": indice, "numero": indice + 1, "nome": "", "pais": "", "nascimento": "",
            "percentual": "", "usuario": "", "representante": ""}


def _valores_iniciais(vigente):
    """Preenche o formulário com a versão vigente, ou em branco se não houver.

    Fills the form with the current version, or blank when there is none.
    """
    linhas = [_linha_vazia(i) for i in range(LINHAS_BENEFICIARIOS)]
    ids_confianca = [""] * TOTAL_PESSOAS_CONFIANCA
    instrucoes = ""
    if vigente is not None:
        for linha, b in zip(linhas, vigente.beneficiarios.all()):
            linha.update({
                "nome": b.nome,
                "pais": b.pais,
                "nascimento": b.data_nascimento.isoformat(),
                "percentual": f"{b.percentual.normalize():f}",
                "usuario": str(b.usuario_id or ""),
                "representante": str(b.representante_id or ""),
            })
        atuais = [str(pessoa.usuario_id) for pessoa in vigente.pessoas_confianca.all()]
        for i, valor in enumerate(atuais[:TOTAL_PESSOAS_CONFIANCA]):
            ids_confianca[i] = valor
        instrucoes = vigente.instrucoes
    return linhas, ids_confianca, instrucoes


def _ler_beneficiarios(post):
    """Lê as linhas de beneficiário do formulário.

    Devolve as linhas como foram digitadas (para reexibir), os beneficiários
    já convertidos e os erros de preenchimento.

    Reads the beneficiary rows of the form.

    Returns the rows as typed (to show again), the converted beneficiaries
    and the input errors.
    """
    linhas, beneficiarios, erros = [], [], []
    for i in range(LINHAS_BENEFICIARIOS):
        linha = _linha_vazia(i)
        for campo in ("nome", "pais", "nascimento", "percentual", "usuario", "representante"):
            linha[campo] = post.get(f"{campo}_{i}", "").strip()
        linhas.append(linha)

        # Linha totalmente em branco é ignorada.
        # A fully blank row is skipped.
        if not any(linha[campo] for campo in ("nome", "pais", "nascimento", "percentual")):
            continue

        problemas = []
        if not linha["nome"]:
            problemas.append("falta o nome")
        if linha["pais"] not in PAISES:
            problemas.append("escolha o país")
        try:
            nascimento = date.fromisoformat(linha["nascimento"])
        except ValueError:
            nascimento = None
            problemas.append("data de nascimento inválida")
        try:
            percentual = Decimal(linha["percentual"].replace(",", "."))
        except InvalidOperation:
            percentual = None
            problemas.append("percentual inválido")

        usuario = _perfil(linha["usuario"], Usuario.Papel.BENEFICIARIO)
        representante = _perfil(linha["representante"], Usuario.Papel.REPRESENTANTE)

        if problemas:
            erros.append(f"Beneficiário {i + 1}: {', '.join(problemas)}.")
            continue
        beneficiarios.append({
            "nome": linha["nome"],
            "pais": linha["pais"],
            "data_nascimento": nascimento,
            "percentual": percentual,
            "usuario": usuario,
            "representante": representante,
        })
    return linhas, beneficiarios, erros


def _perfil(valor, papel):
    """Usuário escolhido em um campo de seleção, ou None se estiver em branco.

    User picked in a select field, or None when blank.
    """
    if not valor.isdigit():
        return None
    return Usuario.objects.filter(pk=int(valor), papel=papel).first()

"""Telas do núcleo do Cartório Digital.

Views of the Digital Registry core.
"""
from datetime import date
from decimal import Decimal, InvalidOperation

from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from cartorio import estados, papeis, relogio, trilha
from cartorio.auditoria import verificar
from cartorio.cadastro import TAMANHO_MAXIMO_DO_MOTIVO as TAMANHO_DO_MOTIVO_DO_CADASTRO
from cartorio.cadastro import (
    TOTAL_PESSOAS_CONFIANCA,
    CadastroInvalido,
    criar_versao,
    historico_do_cadastro,
    trocar_pessoas_de_confianca,
    versao_vigente,
)
from cartorio.cancelamento import (
    cancelar_com_prova_de_vida,
    caso_aberto_do_titular,
    pode_cancelar,
    situacao_dos_pedidos,
)
from cartorio.confirmacoes import (
    casos_aguardando_resposta,
    casos_sem_confirmacao_possivel,
    e_pessoa_de_confianca,
    pedidos_sem_confirmacao_possivel,
    responder,
    situacao_das_confirmacoes,
)
from cartorio.contestacao import (
    MAXIMO_DE_DIAS_POR_VEZ,
    TAMANHO_MAXIMO_DO_TEXTO,
    adiantar_relogio,
    contestar,
    decidir,
    pedidos_aguardando_decisao,
    pode_adiantar,
    pode_contestar,
    prazo_do_pedido,
    sugestao_de_dias,
)
from cartorio.demo import PAPEIS_DEMO, PERFIS_DEMO
from cartorio.demonstracao import reiniciar
from cartorio.etapas import etapas_do_pedido, resumo_das_etapas
from cartorio.exigencias import minimo_de_confirmacoes
from cartorio.models import (
    Caso,
    Confirmacao,
    Contestacao,
    DecisaoContestacao,
    Mensagem,
    Pedido,
    ProvaDeVida,
    RegistroAuditoria,
    RepresentanteDoPedido,
    Saida,
    Usuario,
    VersaoCadastro,
)
from cartorio.paises import PAISES
from cartorio.parecer import (
    aguarda_revisao,
    apresentar,
    pedidos_aguardando_representante,
    pedidos_aguardando_revisao,
    quem_recebe,
    registrar_revisao,
    ultimo_parecer,
)
from cartorio.pedidos import TAMANHO_MAXIMO_DO_MOTIVO as TAMANHO_DO_MOTIVO_DO_CANCELAMENTO
from cartorio.pedidos import (
    CondicaoNaoAtendida,
    abrir_caso,
    cancelar_caso,
    executar,
    localizar_titular,
    titulares_sem_caso_aberto,
    vinculos,
)
from cartorio.permissoes import acao_exigida, registrar_negado
from cartorio.representantes import (
    cadastrar_representante,
    o_que_falta,
    pode_cadastrar,
    representantes_disponiveis,
)
from cartorio.saidas import apresentar as apresentar_saidas
from cartorio.saidas import apresentar_executada, escolher_saida
from cartorio.verificacao import concluir_envio, documentos_exigidos, enviar_documento, identidade_provada

# Quantas linhas de beneficiário o formulário mostra.
# How many beneficiary rows the form shows.
LINHAS_BENEFICIARIOS = 5

# Papéis da equipe da estrutura de investimento, que acompanham todos os casos (ver cartorio/papeis.py).
# Roles of the investment structure staff, who follow every case (see cartorio/papeis.py).
EQUIPE = papeis.EQUIPE

# Quantos registros a tela da trilha de auditoria mostra, dos mais recentes para os mais antigos.
# How many records the audit trail screen shows, from the most recent to the oldest.
REGISTROS_NA_TELA = 200



# As duas áreas do sistema. Clientes e família usam o portal; a equipe da estrutura usa o painel.
# The two areas of the system. Clients and family use the portal; the structure's staff use the panel.
AREA_PORTAL = "portal"
AREA_INSTITUICAO = "instituicao"
AREAS = {AREA_PORTAL: "Portal de Sucessão", AREA_INSTITUICAO: "Painel da Instituição"}


def entrada(request):
    """Porta de entrada: a pessoa escolhe entre o Portal de Sucessão e o Painel da Instituição.

    Cada área leva à lista dos papéis dela (ver inicio). Nada é gravado aqui.

    Front door: the person picks between the Succession Portal and the Institution Panel.

    Each area leads to the list of its roles (see inicio). Nothing is written here.
    """
    return render(request, "cartorio/entrada.html", {
        "areas": AREAS,
        "modo_demonstracao": relogio.modo_demonstracao(),
    })


def inicio(request):
    """Escolha do perfil: primeiro o papel, depois a pessoa.

    Sem parâmetro, mostra os sete papéis. Com "area", mostra só os papéis do
    Portal de Sucessão ou do Painel da Instituição, com a barra da área. Papel
    com um só perfil já traz o botão de entrar. Com "papel", mostra as pessoas
    daquele papel.

    Profile choice: first the role, then the person.

    With no parameter, it shows the seven roles. With "area", it shows only the
    roles of the Succession Portal or of the Institution Panel, with that
    area's bar. A role with a single profile already carries the sign-in
    button. With "papel", it shows the people in that role.
    """
    existentes = {usuario.username: usuario for usuario in Usuario.objects.filter(demo=True)}
    nomes = dict(Usuario.Papel.choices)
    papeis = []
    for codigo, descricao in PAPEIS_DEMO:
        perfis = [
            {"usuario": existentes[perfil["username"]], "descricao": perfil["descricao"], "grupo": perfil["grupo"]}
            for perfil in PERFIS_DEMO
            if perfil["papel"] == codigo and perfil["username"] in existentes
        ]
        if perfis:
            papeis.append({
                "codigo": codigo,
                "nome": nomes[codigo],
                "descricao": descricao,
                "perfis": perfis,
                "unico": perfis[0] if len(perfis) == 1 else None,
                # A tela de entrada separa a equipe da estrutura dos clientes e da família.
                # The entry screen separates the structure's staff from clients and family.
                "equipe": codigo in EQUIPE,
            })

    pedido = request.GET.get("papel", "")
    escolhido = next((papel for papel in papeis if papel["codigo"] == pedido), None)
    # A área vem do papel escolhido ou do parâmetro. Valor desconhecido mostra todos os papéis.
    # The area comes from the chosen role or from the parameter. An unknown value shows every role.
    if escolhido:
        area = AREA_INSTITUICAO if escolhido["equipe"] else AREA_PORTAL
    else:
        area = request.GET.get("area", "")
        if area not in AREAS:
            area = ""
    contexto = {
        "papeis": papeis,
        "escolhido": escolhido,
        "area": area,
        "nome_da_area": AREAS.get(area, ""),
        "desatualizada": request.GET.get("desatualizada") == "1",
        # O reinício da demonstração só aparece em modo de demonstração.
        # The demo reset only shows up in demo mode.
        "modo_demonstracao": relogio.modo_demonstracao(),
        "reiniciada": request.GET.get("reiniciada") == "1",
    }
    return render(request, "cartorio/inicio.html", contexto)


def pagina_desatualizada(request, reason=""):
    """Chamada pelo Django quando um formulário chega com o código de segurança vencido.

    Acontece quando a pessoa troca de perfil e depois usa um formulário de
    uma página aberta antes, que era de outro perfil. Nada é executado: a
    pessoa vai para a tela de entrada, com um aviso. Entrar e sair de um
    perfil não passam por aqui (ver entrar_como).

    Called by Django when a form arrives with an expired security token.

    It happens when the person switches profile and then uses a form from a
    page opened earlier, which belonged to another profile. Nothing is
    executed: the person goes to the entry screen, with a notice. Signing in
    and out of a profile never get here (see entrar_como).
    """
    return redirect(reverse("inicio") + "?desatualizada=1")


@csrf_exempt
@require_POST
def entrar_como(request, username):
    """Entra como um perfil de demonstração, sem senha.

    Só vale para perfis fictícios (demo=True) que não são administradores.
    É o acesso de teste pronto exigido pelo edital (item 9.2-A, letra d).

    Esta ação não confere o código de segurança dos formulários (CSRF). O
    Django troca esse código a cada login, então qualquer página aberta antes
    da última troca de perfil teria o botão de entrar recusado. Como os perfis
    são públicos, fictícios e sem senha, o código não protegeria nada aqui.
    Todas as ações que alteram dados continuam conferindo o código.

    Signs in as a demo profile, with no password.

    Only works for fictional profiles (demo=True) that are not administrators.
    This is the ready-made test access required by the rules (item 9.2-A, d).

    This action does not check the form security token (CSRF). Django rotates
    that token on every login, so any page opened before the last profile
    switch would have its sign-in button refused. Since the profiles are
    public, fictional and password-free, the token would protect nothing
    here. Every action that changes data still checks the token.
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

    # Guarda quem estava antes, para o painel avisar da troca uma única vez.
    # Keeps who was there before, so the dashboard announces the switch only once.
    anterior = request.session.get("perfil_anterior", "")
    if request.user.is_authenticated and request.user.pk != usuario.pk:
        anterior = request.user.rotulo

    login(request, usuario, backend="django.contrib.auth.backends.ModelBackend")
    request.session.pop("perfil_anterior", None)
    request.session["perfil_trocado"] = {"anterior": anterior if anterior != usuario.rotulo else ""}
    return redirect("painel")


@csrf_exempt
@require_POST
def sair(request):
    """Sai do perfil atual e volta para a escolha de perfis.

    Como entrar_como, não confere o código de segurança: sair de um perfil
    fictício a partir de uma página antiga não pode dar erro.

    Signs out of the current profile and goes back to the profile picker.

    Like entrar_como, it does not check the security token: leaving a
    fictional profile from an old page must not fail.
    """
    anterior = request.user.rotulo if request.user.is_authenticated else ""
    logout(request)
    # A sessão antiga foi apagada. Na nova, fica só o nome de quem saiu, para o aviso de troca.
    # The old session was erased. The new one keeps only the name of who left, for the switch notice.
    if anterior:
        request.session["perfil_anterior"] = anterior
    return redirect("inicio")


@login_required
def painel(request):
    """Painel do perfil que entrou: os avisos recebidos e as ações do papel.

    Dashboard of the signed-in profile: the notices received and the role's actions.
    """
    contexto = {
        # Só existe logo depois de entrar: sai da sessão ao ser mostrado.
        # Only present right after signing in: it leaves the session once shown.
        "troca": request.session.pop("perfil_trocado", None),
        "avisos": Mensagem.objects.filter(destinatario=request.user).select_related("caso"),
        "aguardando_resposta": casos_aguardando_resposta(request.user),
        "aguardando_revisao": (
            pedidos_aguardando_revisao() if request.user.papel == Usuario.Papel.ANALISTA else []),
        "aguardando_decisao": (
            pedidos_aguardando_decisao() if request.user.papel == Usuario.Papel.ANALISTA else []),
        "da_equipe": request.user.papel in EQUIPE,
        "pode_comunicar": papeis.pode(request.user.papel, estados.COMUNICAR_EVENTO),
        # RF14: pedidos parados em parecer à espera do representante. O assessor faz o cadastro.
        # RF14: requests stopped at the opinion stage waiting for the representative. The advisor registers it.
        "aguardando_representante": (
            pedidos_aguardando_representante() if request.user.papel == Usuario.Papel.ASSESSOR else []),
        # RF13: casos em que as pessoas de confiança já não bastam para confirmar. A analista decide o cancelamento.
        # RF13: cases in which the trusted people are no longer enough to confirm. The analyst decides on the cancellation.
        "sem_confirmacao": (
            casos_sem_confirmacao_possivel() if request.user.papel == Usuario.Papel.ANALISTA else []),
        # RF12: o titular com caso aberto em seu nome vê o alerta e o caminho da prova de vida.
        # RF12: a holder with a case open in their name sees the alert and the way to the proof of life.
        "em_meu_nome": _caso_em_nome_de(request.user),
    }
    return render(request, "cartorio/painel.html", contexto)


def _ainda_seguem(caso, ids_parados):
    """Pedidos em andamento do caso que não estão parados por falta de confirmação.

    O cancelamento do caso encerra também esses pedidos, e a tela avisa disso.

    Ongoing requests of the case that are not stopped for lack of confirmation.

    Cancelling the case closes these requests too, and the screen warns about it.
    """
    return [
        pedido for pedido in caso.pedidos.select_related("beneficiario").order_by("id")
        if not pedido.finalizado and pedido.pk not in ids_parados
    ]


def _caso_em_nome_de(usuario):
    """Para o titular: o caso aberto em nome dele e a situação dos pedidos. Para os demais, None.

    For a holder: the case open in their name and the situation of its requests. For everyone else, None.
    """
    if usuario.papel != Usuario.Papel.TITULAR:
        return None
    registro = caso_aberto_do_titular(usuario)
    if registro is None:
        return None
    return {"caso": registro, **situacao_dos_pedidos(registro)}


# ---------------------------------------------------------------------------
# RF1: cadastro de beneficiários, com histórico.
# RF1: beneficiary registration, with history.
# ---------------------------------------------------------------------------

@acao_exigida(trilha.ALTERAR_CADASTRO)
def cadastro(request):
    """Mostra a versão vigente do cadastro do titular e o histórico de versões.

    Shows the current version of the holder's registration and the version history.
    """
    contexto = {
        "vigente": versao_vigente(request.user),
        # RF12: cada linha do histórico diz quem teve a indicação revogada naquela versão.
        # RF12: each history row says whose nomination was revoked in that version.
        "historico": historico_do_cadastro(request.user),
        "posicao": getattr(request.user, "posicao", None),
        "em_meu_nome": _caso_em_nome_de(request.user),
    }
    return render(request, "cartorio/cadastro.html", contexto)


@acao_exigida(trilha.ALTERAR_CADASTRO)
def cadastro_versao(request, numero):
    """Mostra uma versão antiga do cadastro, só para leitura.

    Shows an old version of the registration, read-only.
    """
    versao = get_object_or_404(VersaoCadastro, titular=request.user, numero=numero)
    vigente = versao_vigente(request.user)
    mudancas = next(
        (linha for linha in historico_do_cadastro(request.user) if linha["versao"].pk == versao.pk), {})
    contexto = {
        "versao": versao,
        "vigente": vigente,
        "revogadas": mudancas.get("revogadas", []),
        # RF13: quem entrou e quem saiu das pessoas de confiança nesta versão.
        # RF13: who came in and who left among the trusted people in this version.
        "entraram": mudancas.get("entraram", []),
        "sairam": mudancas.get("sairam", []),
    }
    return render(request, "cartorio/cadastro_versao.html", contexto)


@acao_exigida(trilha.ALTERAR_CADASTRO)
def cadastro_editar(request):
    """Formulário de alteração: salvar sempre cria uma versão nova.

    Change form: saving always creates a new version.
    """
    vigente = versao_vigente(request.user)
    erros = []
    # RF12: o link "Revogar a indicação" abre este formulário já sem a linha daquela pessoa.
    # RF12: the "Revogar a indicação" link opens this form already without that person's row.
    revogando = _beneficiario_a_revogar(vigente, request.GET.get("revogar", ""))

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
        linhas, ids_confianca, instrucoes = _valores_iniciais(vigente, sem=revogando)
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
        "tamanho_do_motivo": TAMANHO_DO_MOTIVO_DO_CADASTRO,
        "revogando": revogando,
        "em_meu_nome": _caso_em_nome_de(request.user),
        "paises": list(PAISES.items()),
        "opcoes_usuario": _opcoes(Usuario.Papel.BENEFICIARIO),
        "opcoes_representante": _opcoes(Usuario.Papel.REPRESENTANTE),
        "opcoes_confianca": _opcoes(Usuario.Papel.PESSOA_CONFIANCA),
    }
    return render(request, "cartorio/cadastro_editar.html", contexto)


@acao_exigida(trilha.ALTERAR_CADASTRO)
def cadastro_confianca(request):
    """RF13: troca de pessoas de confiança sem refazer o cadastro. Salvar cria uma versão nova.

    A tela só pede as três pessoas e o motivo. Beneficiários, percentuais e
    instruções são copiados da versão vigente.

    RF13: replacement of trusted people without redoing the registration. Saving creates a new version.

    The screen only asks for the three people and the reason. Beneficiaries,
    percentages and instructions are copied from the current version.
    """
    vigente = versao_vigente(request.user)
    if vigente is None:
        # Sem cadastro ainda, o caminho é o formulário completo.
        # With no registration yet, the way is the full form.
        return redirect("cadastro_editar")

    atuais = [str(indicada.usuario_id) for indicada in vigente.pessoas_confianca.all()]
    erros = []
    if request.method == "POST":
        ids_confianca = [request.POST.get(f"confianca_{i}", "") for i in range(TOTAL_PESSOAS_CONFIANCA)]
        motivo = request.POST.get("motivo", "").strip()
        encontradas = {
            str(usuario.pk): usuario
            for usuario in Usuario.objects.filter(pk__in=[i for i in ids_confianca if i.isdigit()])
        }
        pessoas = [encontradas[i] for i in ids_confianca if i in encontradas]
        try:
            trocar_pessoas_de_confianca(request.user, request.user, pessoas, motivo)
            return redirect("cadastro")
        except CadastroInvalido as invalido:
            erros = invalido.erros
    else:
        ids_confianca = (atuais + [""] * TOTAL_PESSOAS_CONFIANCA)[:TOTAL_PESSOAS_CONFIANCA]
        motivo = ""

    contexto = {
        "vigente": vigente,
        "erros": erros,
        "confianca": [
            {"indice": i, "numero": i + 1, "valor": ids_confianca[i]}
            for i in range(TOTAL_PESSOAS_CONFIANCA)
        ],
        "motivo": motivo,
        "tamanho_do_motivo": TAMANHO_DO_MOTIVO_DO_CADASTRO,
        "opcoes_confianca": _opcoes(Usuario.Papel.PESSOA_CONFIANCA),
        "em_meu_nome": _caso_em_nome_de(request.user),
    }
    return render(request, "cartorio/cadastro_confianca.html", contexto)


def _opcoes(papel):
    """Perfis de um papel, prontos para um campo de seleção.

    Profiles of one role, ready for a select field.
    """
    usuarios = Usuario.objects.filter(papel=papel, is_active=True).order_by("first_name", "last_name")
    return [{"id": str(usuario.pk), "nome": usuario.get_full_name() or usuario.username} for usuario in usuarios]


def _linha_vazia(indice):
    return {"indice": indice, "numero": indice + 1, "nome": "", "pais": "", "nascimento": "",
            "percentual": "", "usuario": "", "representante": ""}


def _beneficiario_a_revogar(vigente, valor):
    """Beneficiário da versão vigente escolhido no link "Revogar a indicação", ou None.

    Beneficiary of the current version picked on the "Revogar a indicação" link, or None.
    """
    if vigente is None or not valor.isdigit():
        return None
    return vigente.beneficiarios.filter(pk=int(valor)).first()


def _valores_iniciais(vigente, sem=None):
    """Preenche o formulário com a versão vigente, ou em branco se não houver.

    Com "sem", deixa de fora o beneficiário cuja indicação está sendo revogada.

    Fills the form with the current version, or blank when there is none.

    With "sem", it leaves out the beneficiary whose nomination is being revoked.
    """
    linhas = [_linha_vazia(i) for i in range(LINHAS_BENEFICIARIOS)]
    ids_confianca = [""] * TOTAL_PESSOAS_CONFIANCA
    instrucoes = ""
    if vigente is not None:
        mantidos = [b for b in vigente.beneficiarios.all() if sem is None or b.pk != sem.pk]
        for linha, b in zip(linhas, mantidos):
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


# ---------------------------------------------------------------------------
# RF2: comunicação do evento, caixa de saída simulada e "Recebi um aviso".
# RF2: event report, simulated outbox and the "Recebi um aviso" page.
# ---------------------------------------------------------------------------

# A mesma frase para todo motivo de recusa: a tela não revela se o titular
# existe nem se a pessoa foi indicada por ele.
# The same sentence for every refusal reason: the screen does not reveal
# whether the holder exists or whether the person was named by them.
TITULAR_NAO_LOCALIZADO = (
    "Não encontramos um cadastro em que você possa comunicar este evento. "
    "Confira o nome completo ou procure o assessor."
)

AVISO_NAO_LOCALIZADO = (
    "Não encontramos um aviso com este código para o seu perfil. "
    "Confira o código ou fale com o assessor."
)

# O que a pessoa responsável pelo pedido lê em cada estado.
# What the person answering for the request reads in each state.
PROXIMO_PASSO = {
    estados.EVENTO_COMUNICADO: "O primeiro passo é provar a sua identidade. Comece quando se sentir à vontade.",
    estados.EM_VERIFICACAO: "Agora envie os documentos pedidos e faça a prova facial. Tudo aqui é simulado.",
    estados.AGUARDANDO_CONFIRMACOES: "Recebemos os documentos. Agora as pessoas de confiança precisam confirmar o evento.",
    estados.EM_PARECER: "O pedido foi analisado conforme as regras e tem pendências. Veja o parecer abaixo.",
    estados.PRAZO_CONTESTACAO: "O pedido foi aprovado pelas regras e está no prazo em que pode ser contestado.",
    estados.REVISAO_HUMANA: "O pedido foi contestado dentro do prazo e está em revisão por uma analista da equipe.",
    estados.AGUARDANDO_ESCOLHA: "O pedido está liberado. Falta escolher a saída: veja as contas antes de decidir.",
    estados.EXECUTADO: "O pedido foi concluído. A saída escolhida está abaixo, com a conta.",
    estados.ENCERRADO: "O pedido foi encerrado.",
}

# RF12: o que a pessoa lê quando o pedido foi encerrado pelo cancelamento do caso. O motivo não aparece.
# RF12: what the person reads when the request was closed by the case's cancellation. The reason is not shown.
PEDIDO_ENCERRADO_PELO_CANCELAMENTO = (
    "O caso foi cancelado, e este pedido foi encerrado. Nada foi liberado por ele, "
    "e você não precisa fazer mais nada."
)


@acao_exigida(estados.COMUNICAR_EVENTO)
def comunicar_evento(request):
    """Abre o caso de um titular (transição 1).

    O assessor escolhe o titular em uma lista. Beneficiário e representante
    digitam o nome completo, e a tela nunca mostra quem os indicou.

    Opens a holder's case (transition 1).

    The advisor picks the holder from a list. Beneficiaries and representatives
    type the full name, and the screen never shows who named them.
    """
    eh_assessor = request.user.papel == Usuario.Papel.ASSESSOR
    erro = ""
    nome = ""
    relato = ""

    if request.method == "POST":
        nome = request.POST.get("nome", "").strip()
        relato = request.POST.get("relato", "").strip()
        if eh_assessor:
            escolhido = request.POST.get("titular", "")
            titular = titulares_sem_caso_aberto().filter(pk=escolhido).first() if escolhido.isdigit() else None
        else:
            titular = localizar_titular(nome, request.user)

        if request.POST.get("ciente") != "sim":
            erro = "Marque a declaração para continuar."
        elif titular is None:
            erro = "Escolha o titular." if eh_assessor else TITULAR_NAO_LOCALIZADO
        else:
            try:
                aberto = abrir_caso(titular, comunicado_por=request.user, relato=relato)
                return redirect("caso", codigo=aberto.codigo)
            except CondicaoNaoAtendida as recusa:
                erro = str(recusa)
            except PermissionDenied:
                registrar_negado(request)
                erro = TITULAR_NAO_LOCALIZADO

    contexto = {
        "eh_assessor": eh_assessor,
        "titulares": titulares_sem_caso_aberto() if eh_assessor else [],
        "erro": erro,
        "nome": nome,
        "relato": relato,
    }
    return render(request, "cartorio/comunicar.html", contexto)


@acao_exigida(papeis.VER_CASOS)
def casos(request):
    """Lista de todos os casos, para a equipe da estrutura.

    List of every case, for the structure's staff.
    """
    lista = Caso.objects.select_related("titular", "comunicado_por").prefetch_related("pedidos__beneficiario")
    return render(request, "cartorio/casos.html", {"casos": lista})


@login_required
def caso(request, codigo):
    """Página do caso. A equipe vê tudo; o beneficiário vê só o próprio pedido.

    Quem não tem vínculo com o caso recebe "não encontrado", para a página não
    confirmar que o caso existe.

    Case page. Staff see everything; a beneficiary sees only their own request.

    Anyone with no link to the case gets "not found", so the page does not
    confirm that the case exists.
    """
    registro = get_object_or_404(
        Caso.objects.select_related("titular", "versao", "comunicado_por", "cancelado_por"),
        codigo=codigo.upper())
    # RF12: o titular não vê os pedidos. A página dele no caso é a da prova de vida.
    # RF12: the holder does not see the requests. Their page in the case is the proof-of-life one.
    if registro.titular_id == request.user.pk and request.user.papel == Usuario.Papel.TITULAR:
        return redirect("prova_de_vida", codigo=registro.codigo)
    da_equipe = request.user.papel in EQUIPE
    confirmacoes = situacao_das_confirmacoes(registro)
    positivas = sum(1 for linha in confirmacoes if linha["resposta"] and linha["resposta"].confirma)
    negativas = sum(1 for linha in confirmacoes if linha["resposta"] and not linha["resposta"].confirma)

    hoje = relogio.hoje(registro)
    eh_analista = request.user.papel == Usuario.Papel.ANALISTA
    # RF13: pedidos que não têm mais como reunir as confirmações exigidas.
    # RF13: requests that can no longer gather the required confirmations.
    parados = pedidos_sem_confirmacao_possivel(registro)
    ids_parados = {pedido.pk for pedido in parados}
    cartoes = []
    # Pedidos de outros beneficiários do caso: a pessoa não vê o cartão, só o que pode contestar ou já contestou.
    # Requests of the case's other beneficiaries: the person does not see the card, only what they may contest or already contested.
    outros = []
    for pedido in registro.pedidos.select_related("beneficiario", "caso"):
        responde = estados.RESPONSAVEL in vinculos(pedido, request.user)
        contestacao = Contestacao.objects.filter(pedido=pedido).select_related("autor").first()
        decisao = (
            DecisaoContestacao.objects.filter(contestacao=contestacao).select_related("analista").first()
            if contestacao else None)
        saida = Saida.objects.filter(pedido=pedido).first()
        no_prazo = pedido.estado == estados.PRAZO_CONTESTACAO
        prazo = prazo_do_pedido(pedido, hoje) if no_prazo else None
        contestavel = no_prazo and pode_contestar(pedido, request.user)
        if not (da_equipe or responde):
            minha = contestacao is not None and contestacao.autor_id == request.user.pk
            if contestavel or minha:
                outros.append({
                    "pedido": pedido,
                    "prazo": prazo,
                    "pode_contestar": contestavel,
                    "contestacao": contestacao if minha else None,
                    "decisao": decisao if minha else None,
                })
            continue
        minimo = minimo_de_confirmacoes(pedido)
        proximo_passo = PROXIMO_PASSO.get(pedido.estado, "")
        if pedido.estado == estados.ENCERRADO and pedido.transicoes.filter(acao=estados.CANCELAR_CASO).exists():
            proximo_passo = PEDIDO_ENCERRADO_PELO_CANCELAMENTO
        cartoes.append({
            "pedido": pedido,
            "responde": responde,
            "pode_iniciar": responde and pedido.estado == estados.EVENTO_COMUNICADO,
            "pode_enviar": responde and pedido.estado == estados.EM_VERIFICACAO,
            "proximo_passo": proximo_passo,
            # Trilho de etapas do pedido e a frase que resume a posição nele.
            # Step track of the request and the sentence that sums up the position on it.
            "etapas": etapas_do_pedido(pedido.estado),
            "etapas_resumo": resumo_das_etapas(pedido.estado),
            # O beneficiário vê só a contagem das confirmações, nunca quem respondeu.
            # The beneficiary sees only the confirmation count, never who answered.
            "aguarda_confirmacoes": pedido.estado == estados.AGUARDANDO_CONFIRMACOES,
            "confirmacoes_exigidas": minimo[0] if minimo else None,
            "sem_confirmacao": pedido.pk in ids_parados,
            "documentos": pedido.documentos.all(),
            # O percentual só aparece para o beneficiário depois da prova de identidade.
            # The percentage is only shown to the beneficiary after the identity check.
            "mostrar_percentual": da_equipe or identidade_provada(pedido),
            "parecer": apresentar(ultimo_parecer(pedido)),
            "pode_revisar": request.user.papel == Usuario.Papel.ANALISTA and aguarda_revisao(pedido),
            "revisoes": pedido.revisoes.select_related("analista") if da_equipe else [],
            # RF10: o prazo de contestação, a contestação e a decisão do analista.
            # RF10: the contestation deadline, the contestation and the analyst's decision.
            "prazo": prazo,
            "pode_contestar": contestavel,
            "contestacao": contestacao,
            # O motivo é lido pela equipe e por quem contestou. Quem responde pelo pedido vê só que houve contestação.
            # The reason is read by the staff and by whoever contested. The person answering for the request only sees that there was one.
            "ver_motivo": contestacao is not None and (da_equipe or contestacao.autor_id == request.user.pk),
            "decisao": decisao,
            "pode_decidir": eh_analista and pedido.estado == estados.REVISAO_HUMANA and decisao is None,
            # RF11: quem responde pelo pedido escolhe a saída; depois de executada, todos veem a conta gravada.
            # RF11: the person answering for the request chooses the exit; once executed, everyone sees the stored calculation.
            "pode_escolher": responde and pedido.estado == estados.AGUARDANDO_ESCOLHA,
            "saida": apresentar_executada(saida) if saida else None,
            # RF14: o representante cadastrado no pedido, o cadastro pelo assessor e quem recebe a posição.
            # RF14: the representative registered on the request, the registration by the advisor and who receives the position.
            "representante_cadastrado": (
                RepresentanteDoPedido.objects.filter(pedido=pedido).select_related("representante", "cadastrado_por").first()),
            "pode_cadastrar_representante": pode_cadastrar(pedido, request.user),
            "recebe": quem_recebe(pedido) if saida else None,
            "historico": pedido.transicoes.select_related("autor"),
        })
    if not cartoes:
        # A pessoa recebe "não encontrado", mas a tentativa fica na trilha de auditoria.
        # The person gets "not found", but the attempt goes into the audit trail.
        registrar_negado(request, caso=registro)
        raise Http404("Caso não encontrado.")
    maior_exigencia = max((cartao["confirmacoes_exigidas"] or 0 for cartao in cartoes), default=0)

    contexto = {
        "caso": registro,
        "cartoes": cartoes,
        "da_equipe": da_equipe,
        "mensagens": registro.mensagens.all() if da_equipe else [],
        "confirmacoes": confirmacoes if da_equipe else [],
        "confirmacoes_positivas": positivas,
        "confirmacoes_negativas": negativas,
        # O texto do topo muda quando o caso já reuniu as confirmações que a regra exige.
        # The text at the top changes once the case has gathered the confirmations the rule requires.
        "evento_confirmado": maior_exigencia > 0 and positivas >= maior_exigencia,
        # RF13: se as pessoas que ainda podem confirmar não bastam, a equipe vê quais pedidos pararam
        # e quais ainda seguem, e a analista decide o cancelamento.
        # RF13: if the people who can still confirm are not enough, the staff see which requests
        # stopped and which still go on, and the analyst decides on the cancellation.
        "sem_confirmacao": parados if da_equipe else [],
        "ainda_seguem": _ainda_seguem(registro, ids_parados) if da_equipe and parados else [],
        "outros": outros,
        # Relógio de teste do caso: quem pode adiantar vê o formulário; os demais, só o aviso de que foi adiantado.
        # The case's test clock: whoever may move it sees the form; everyone else, only the notice that it was moved.
        "relogio": {
            "hoje": hoje,
            "adiantados": registro.dias_adiantados,
            "pode_adiantar": pode_adiantar(registro, request.user),
            "sugestao": sugestao_de_dias(registro) or 1,
            "maximo": MAXIMO_DE_DIAS_POR_VEZ,
        },
        "tamanho_maximo": TAMANHO_MAXIMO_DO_TEXTO,
        # RF12: a analista cancela o caso; a equipe vê a prova de vida e se o cadastro mudou depois da comunicação.
        # RF12: the analyst cancels the case; the staff see the proof of life and whether the registration changed after the report.
        "pode_cancelar": eh_analista and pode_cancelar(registro, request.user),
        "prova_de_vida": ProvaDeVida.objects.filter(caso=registro).first() if da_equipe else None,
        "versao_atual": versao_vigente(registro.titular) if da_equipe else None,
    }
    return render(request, "cartorio/caso.html", contexto)


@require_POST
@login_required
def pedido_iniciar(request, codigo, pedido_id):
    """Transição 2: o responsável começa a prova de identidade do pedido.

    Transition 2: the person answering for the request starts its identity check.
    """
    pedido = get_object_or_404(Pedido, pk=pedido_id, caso__codigo=codigo.upper())
    try:
        executar(pedido, estados.INICIAR_VERIFICACAO, request.user)
    except PermissionDenied:
        registrar_negado(request, pedido=pedido)
        raise Http404("Pedido não encontrado.")
    except estados.TransicaoInvalida:
        # Dois cliques no botão: o pedido já saiu deste estado, e a página só é recarregada.
        # Double click on the button: the request already left this state, so the page just reloads.
        pass
    return redirect("caso", codigo=codigo.upper())


@acao_exigida(papeis.VER_CAIXA_DE_SAIDA)
def caixa_saida(request):
    """Caixa de saída simulada: tudo o que o sistema teria enviado.

    Simulated outbox: everything the system would have sent.
    """
    mensagens = Mensagem.objects.select_related("caso", "destinatario")
    return render(request, "cartorio/caixa_saida.html", {"mensagens": mensagens})


@acao_exigida(papeis.VER_TRILHA)
def trilha_auditoria(request):
    """Trilha de auditoria, para o auditor: o resultado da conferência e os registros (RF6).

    A conferência roda a cada abertura da página, sobre a trilha inteira.

    Audit trail, for the auditor: the check result and the records (RF6).

    The check runs every time the page opens, over the whole trail.
    """
    registros = (
        RegistroAuditoria.objects.select_related("caso", "pedido__beneficiario", "ator")
        .order_by("-sequencia")[:REGISTROS_NA_TELA]
    )
    contexto = {"resultado": verificar(), "registros": registros, "limite": REGISTROS_NA_TELA}
    return render(request, "cartorio/trilha.html", contexto)


def recebi_aviso(request):
    """Página "Recebi um aviso": explica o que está acontecendo e recebe o código.

    A explicação é aberta. Para seguir com o código, a pessoa precisa ter
    entrado com o próprio perfil e responder por um pedido daquele caso.

    The "Recebi um aviso" page: explains what is going on and takes the code.

    The explanation is open. To go on with the code, the person must be signed
    in with their own profile and answer for a request in that case.
    """
    codigo = (request.POST.get("codigo") or request.GET.get("codigo") or "").strip().upper()
    erro = ""
    if codigo and not request.user.is_authenticated:
        erro = "Para continuar, entre com o seu perfil na página inicial e volte a esta página."
    elif codigo:
        registro = Caso.objects.filter(codigo=codigo).first()
        if registro is not None and any(
            estados.RESPONSAVEL in vinculos(pedido, request.user) for pedido in registro.pedidos.all()
        ):
            return redirect("caso", codigo=registro.codigo)
        # A pessoa de confiança que digita o código vai para a tela de confirmação.
        # A trusted person who types the code goes to the confirmation screen.
        if registro is not None and e_pessoa_de_confianca(registro, request.user):
            return redirect("confirmacao", codigo=registro.codigo)
        if registro is not None:
            # O código existe, mas a pessoa não tem vínculo com o caso: a resposta é a mesma de um código errado.
            # The code exists, but the person has no link to the case: the answer is the same as for a wrong code.
            registrar_negado(request, caso=registro)
        erro = AVISO_NAO_LOCALIZADO
    return render(request, "cartorio/recebi_aviso.html", {"codigo": codigo, "erro": erro})


# ---------------------------------------------------------------------------
# RF3: verificação do beneficiário, com documentos e prova facial simulados.
# RF3: beneficiary verification, with simulated documents and face check.
# ---------------------------------------------------------------------------

def _pedido_do_responsavel(request, codigo, pedido_id):
    """Pedido da página, se quem entrou responde por ele. Senão, "não encontrado".

    The page's request, if the signed-in user answers for it. Otherwise, "not found".
    """
    pedido = get_object_or_404(Pedido.objects.select_related("caso", "beneficiario"),
                               pk=pedido_id, caso__codigo=codigo.upper())
    if estados.RESPONSAVEL not in vinculos(pedido, request.user):
        registrar_negado(request, pedido=pedido)
        raise Http404("Pedido não encontrado.")
    return pedido


@login_required
def verificacao(request, codigo, pedido_id):
    """Lista os documentos que o pedido precisa e o que já foi enviado.

    Lists the documents the request needs and what was already submitted.
    """
    pedido = _pedido_do_responsavel(request, codigo, pedido_id)
    documentos = documentos_exigidos(pedido)
    enviados = sum(1 for item in documentos if item["enviado"])
    contexto = {
        "caso": pedido.caso,
        "pedido": pedido,
        "documentos": documentos,
        "em_verificacao": pedido.estado == estados.EM_VERIFICACAO,
        "enviados": enviados,
        "faltam": len(documentos) - enviados,
    }
    return render(request, "cartorio/verificacao.html", contexto)


@require_POST
@login_required
def documento_enviar(request, codigo, pedido_id):
    """Registra um documento simulado e volta para a verificação.

    Records one simulated document and goes back to the verification page.
    """
    pedido = _pedido_do_responsavel(request, codigo, pedido_id)
    try:
        enviar_documento(pedido, request.POST.get("tipo", ""), request.user)
    except CondicaoNaoAtendida:
        # Pedido fora da verificação ou documento que a regra não pede: nada é gravado.
        # Request outside verification or a document the rule does not ask for: nothing is stored.
        pass
    return redirect("verificacao", codigo=pedido.caso.codigo, pedido_id=pedido.pk)


@require_POST
@login_required
def verificacao_concluir(request, codigo, pedido_id):
    """Transição 3: conclui o envio e volta para a página do caso.

    Transition 3: finishes the submission and goes back to the case page.
    """
    pedido = _pedido_do_responsavel(request, codigo, pedido_id)
    try:
        concluir_envio(pedido, request.user)
    except (CondicaoNaoAtendida, estados.TransicaoInvalida):
        # Nenhum documento enviado, ou o pedido já saiu da verificação.
        # No document submitted, or the request already left verification.
        return redirect("verificacao", codigo=pedido.caso.codigo, pedido_id=pedido.pk)
    return redirect("caso", codigo=pedido.caso.codigo)


# ---------------------------------------------------------------------------
# RF4: confirmação do evento por duas de três pessoas de confiança.
# RF4: confirmation of the event by two out of three trusted people.
# ---------------------------------------------------------------------------

@login_required
def confirmacao(request, codigo):
    """Tela em que a pessoa de confiança confirma ou não o evento. Responde uma vez só.

    Quem não foi indicado no caso recebe "não encontrado". A tela mostra só a
    resposta da própria pessoa, nunca a das outras.

    Screen where the trusted person confirms the event or not. They answer only once.

    Anyone not named in the case gets "not found". The screen shows only the
    person's own answer, never the others'.
    """
    registro = get_object_or_404(Caso.objects.select_related("titular", "versao"), codigo=codigo.upper())
    if not e_pessoa_de_confianca(registro, request.user):
        registrar_negado(request, caso=registro)
        raise Http404("Caso não encontrado.")

    erro = ""
    if request.method == "POST":
        escolha = request.POST.get("resposta", "")
        if escolha not in ("sim", "nao"):
            erro = "Escolha uma das duas respostas."
        else:
            try:
                responder(registro, request.user, confirma=(escolha == "sim"),
                          observacao=request.POST.get("observacao", ""))
                return redirect("confirmacao", codigo=registro.codigo)
            except CondicaoNaoAtendida as recusa:
                erro = str(recusa)
            except PermissionDenied:
                # Separação de funções: quem comunicou ou tem a receber no caso não confirma.
                # Separation of duties: whoever reported or stands to receive in the case does not confirm.
                registrar_negado(request, caso=registro)
                raise

    contexto = {
        "caso": registro,
        "minha_resposta": Confirmacao.objects.filter(caso=registro, pessoa=request.user).first(),
        "erro": erro,
    }
    return render(request, "cartorio/confirmacao.html", contexto)


# ---------------------------------------------------------------------------
# Parecer do motor de regras e revisão do analista.
# Rules engine opinion and analyst review.
# ---------------------------------------------------------------------------

@require_POST
@acao_exigida(estados.REGISTRAR_REVISAO)
def revisao_registrar(request, codigo, pedido_id):
    """Transição 6: a analista registra a revisão e o motor avalia o pedido de novo.

    Transition 6: the analyst records the review and the engine evaluates the request again.
    """
    pedido = get_object_or_404(Pedido, pk=pedido_id, caso__codigo=codigo.upper())
    escolha = request.POST.get("resultado", "")
    if escolha in ("aprovar", "reprovar"):
        try:
            registrar_revisao(pedido, request.user, aprovada=(escolha == "aprovar"),
                              justificativa=request.POST.get("justificativa", ""))
        except CondicaoNaoAtendida:
            # Sem justificativa ou sem revisão pendente: nada é gravado.
            # No justification or no pending review: nothing is stored.
            pass
    return redirect("caso", codigo=codigo.upper())


# ---------------------------------------------------------------------------
# RF10: prazo de contestação, contestação e decisão do analista.
# RF10: contestation deadline, contestation and the analyst's decision.
# ---------------------------------------------------------------------------

# Linha da tabela que diz quem contesta: outro beneficiário do caso ou o assessor.
# Table row that says who contests: another beneficiary of the case or the advisor.
_QUEM_CONTESTA = set(estados.transicao(estados.PRAZO_CONTESTACAO, estados.CONTESTAR).quem)


@login_required
def contestar_pedido(request, codigo, pedido_id):
    """Transição 9: tela em que outro beneficiário do caso ou o assessor contesta um pedido aprovado.

    Quem não tem o papel e o vínculo para contestar recebe "não encontrado".
    Fora do prazo, ou com o pedido já em outro estado, a pessoa volta para o caso.

    Transition 9: screen where another beneficiary of the case or the advisor
    contests an approved request.

    Anyone without the role and link to contest gets "not found". Outside the
    deadline, or with the request already in another state, the person goes
    back to the case.
    """
    pedido = get_object_or_404(Pedido.objects.select_related("caso", "beneficiario"),
                               pk=pedido_id, caso__codigo=codigo.upper())
    meus = vinculos(pedido, request.user)
    if (not papeis.pode(request.user.papel, estados.CONTESTAR)
            or not meus & _QUEM_CONTESTA or estados.RESPONSAVEL in meus):
        registrar_negado(request, pedido=pedido)
        raise Http404("Pedido não encontrado.")
    if not pode_contestar(pedido, request.user):
        return redirect("caso", codigo=pedido.caso.codigo)

    erro = ""
    motivo = ""
    if request.method == "POST":
        motivo = request.POST.get("motivo", "").strip()
        if request.POST.get("ciente") != "sim":
            erro = "Marque a declaração para continuar."
        else:
            try:
                contestar(pedido, request.user, motivo)
                return redirect("caso", codigo=pedido.caso.codigo)
            except CondicaoNaoAtendida as recusa:
                erro = str(recusa)
            except estados.TransicaoInvalida:
                # Outra pessoa contestou primeiro, ou o prazo venceu enquanto a tela estava aberta.
                # Someone else contested first, or the deadline expired while the screen was open.
                return redirect("caso", codigo=pedido.caso.codigo)
            except PermissionDenied:
                registrar_negado(request, pedido=pedido)
                raise Http404("Pedido não encontrado.")

    contexto = {
        "caso": pedido.caso,
        "pedido": pedido,
        "prazo": prazo_do_pedido(pedido),
        "erro": erro,
        "motivo": motivo,
        "tamanho_maximo": TAMANHO_MAXIMO_DO_TEXTO,
    }
    return render(request, "cartorio/contestar.html", contexto)


@require_POST
@acao_exigida(estados.REJEITAR_CONTESTACAO)
def contestacao_decidir(request, codigo, pedido_id):
    """Transições 11 e 12: a analista aceita ou rejeita a contestação, com justificativa.

    Transitions 11 and 12: the analyst accepts or rejects the contestation, with a justification.
    """
    pedido = get_object_or_404(Pedido, pk=pedido_id, caso__codigo=codigo.upper())
    escolha = request.POST.get("decisao", "")
    if escolha in ("aceitar", "rejeitar"):
        try:
            decidir(pedido, request.user, aceita=(escolha == "aceitar"),
                    justificativa=request.POST.get("justificativa", ""))
        except (CondicaoNaoAtendida, estados.TransicaoInvalida):
            # Sem justificativa, ou o pedido já saiu da revisão humana: nada é gravado.
            # No justification, or the request already left human review: nothing is stored.
            pass
    return redirect("caso", codigo=codigo.upper())


@require_POST
@acao_exigida(trilha.ADIANTAR_RELOGIO)
def relogio_adiantar(request, codigo):
    """Adianta o relógio de teste de um caso. Só existe em modo de demonstração.

    Moves a case's test clock forward. It only exists in demo mode.
    """
    if not relogio.modo_demonstracao():
        raise Http404("Página não encontrada.")
    registro = get_object_or_404(Caso, codigo=codigo.upper())
    try:
        dias = int(request.POST.get("dias", ""))
    except ValueError:
        dias = 0
    try:
        adiantar_relogio(registro, dias, request.user)
    except CondicaoNaoAtendida:
        # Número de dias fora do limite, ou caso cancelado: nada é gravado.
        # Number of days out of range, or cancelled case: nothing is stored.
        pass
    except PermissionDenied:
        registrar_negado(request, caso=registro)
        raise
    return redirect("caso", codigo=registro.codigo)


# ---------------------------------------------------------------------------
# RF11: escolha entre portabilidade e resgate, com a conta, e execução única.
# RF11: choice between portability and redemption, with the calculation, and single execution.
# ---------------------------------------------------------------------------

@login_required
def saida_escolher(request, codigo, pedido_id):
    """Transição 13: o responsável pelo pedido vê a conta das saídas permitidas e escolhe uma.

    A escolha é feita em dois passos na mesma tela: marcar a saída e a
    declaração, e depois confirmar. Depois de confirmada, não muda.

    Transition 13: the person answering for the request sees the calculation
    of the allowed exits and picks one.

    The choice takes two steps on the same screen: ticking the exit and the
    statement, and then confirming. Once confirmed, it does not change.
    """
    pedido = _pedido_do_responsavel(request, codigo, pedido_id)
    contas = apresentar_saidas(pedido) if pedido.estado == estados.AGUARDANDO_ESCOLHA else None
    if contas is None:
        return redirect("caso", codigo=pedido.caso.codigo)

    erro = ""
    escolhida = ""
    if request.method == "POST":
        escolhida = request.POST.get("saida", "")
        if escolhida not in contas["permitidas"]:
            erro = "Escolha uma das saídas disponíveis para este pedido."
        elif request.POST.get("ciente") != "sim":
            erro = "Marque a declaração para continuar."
        elif request.POST.get("referencia") != contas["referencia"]:
            # A página ficou aberta e a data mudou: a faixa da penalidade pode ser outra.
            # The page stayed open and the date changed: the penalty bracket may be different.
            erro = "A data mudou desde que esta página foi aberta. Confira as contas de novo antes de confirmar."
        else:
            try:
                escolher_saida(pedido, request.user, escolhida)
                return redirect("caso", codigo=pedido.caso.codigo)
            except CondicaoNaoAtendida as recusa:
                erro = str(recusa)
            except estados.TransicaoInvalida:
                # Dois cliques no botão: a saída já foi executada.
                # Double click on the button: the exit was already executed.
                return redirect("caso", codigo=pedido.caso.codigo)
            except PermissionDenied:
                # Separação de funções: quem respondeu sobre o falecimento não executa a saída.
                # Separation of duties: whoever answered about the death does not execute the exit.
                registrar_negado(request, pedido=pedido)
                raise

    contexto = {
        "caso": pedido.caso,
        "pedido": pedido,
        "contas": contas,
        "escolhida": escolhida,
        "erro": erro,
        # RF14: quem recebe a posição e a regra que diz isso.
        # RF14: who receives the position and the rule that says so.
        "recebe": quem_recebe(pedido),
    }
    return render(request, "cartorio/saida.html", contexto)


# ---------------------------------------------------------------------------
# RF14: cadastro do representante do pedido, pelo assessor.
# RF14: registration of the request's representative, by the advisor.
# ---------------------------------------------------------------------------

@acao_exigida(trilha.CADASTRAR_REPRESENTANTE)
def representante_cadastrar(request, codigo, pedido_id):
    """Tela em que o assessor cadastra o representante local ou legal de um pedido parado em parecer.

    Depois do cadastro, o motor de regras avalia o pedido de novo. Se o pedido
    não tem mais essa pendência, a pessoa volta para o caso.

    Screen where the advisor registers the local or legal representative of a
    request stopped at the opinion stage.

    After the registration, the rules engine evaluates the request again. If
    the request no longer has this pending item, the person goes back to the case.
    """
    pedido = get_object_or_404(Pedido.objects.select_related("caso__titular", "beneficiario"),
                               pk=pedido_id, caso__codigo=codigo.upper())
    falta = o_que_falta(pedido)
    if falta is None:
        return redirect("caso", codigo=pedido.caso.codigo)

    opcoes = list(representantes_disponiveis(pedido))
    erro = ""
    escolhido = ""
    if request.method == "POST":
        escolhido = request.POST.get("representante", "")
        representante = next((opcao for opcao in opcoes if str(opcao.pk) == escolhido), None)
        if representante is None:
            erro = "Escolha quem vai ser o representante."
        elif request.POST.get("ciente") != "sim":
            erro = "Marque a declaração para continuar."
        else:
            try:
                cadastrar_representante(pedido, request.user, representante)
                return redirect("caso", codigo=pedido.caso.codigo)
            except CondicaoNaoAtendida:
                # Outro assessor cadastrou primeiro, ou o pedido saiu de parecer com a tela aberta.
                # Another advisor registered first, or the request left the opinion stage while the screen was open.
                return redirect("caso", codigo=pedido.caso.codigo)

    contexto = {
        "caso": pedido.caso,
        "pedido": pedido,
        "falta": falta,
        "opcoes": opcoes,
        "escolhido": escolhido,
        "erro": erro,
    }
    return render(request, "cartorio/representante.html", contexto)


# ---------------------------------------------------------------------------
# RF12: prova de vida do titular e cancelamento do caso.
# RF12: the holder's proof of life and the cancellation of the case.
# ---------------------------------------------------------------------------

@login_required
def prova_de_vida(request, codigo):
    """Página do titular no caso aberto em nome dele: prova de vida (simulada) e cancelamento.

    A prova e o cancelamento são feitos juntos, em um passo só: enquanto a
    prova não vale, o caso segue; quando vale, o caso para. Quem não é o
    titular do caso recebe "não encontrado".

    The holder's page in the case opened in their name: proof of life (simulated) and cancellation.

    The proof and the cancellation happen together, in a single step: while
    the proof does not count, the case goes on; once it counts, the case
    stops. Anyone who is not the holder of the case gets "not found".
    """
    registro = get_object_or_404(
        Caso.objects.select_related("titular", "versao", "comunicado_por", "cancelado_por"),
        codigo=codigo.upper())
    if registro.titular_id != request.user.pk or not papeis.pode(request.user.papel, trilha.PROVA_DE_VIDA):
        registrar_negado(request, caso=registro)
        raise Http404("Caso não encontrado.")

    erro = ""
    motivo = ""
    if request.method == "POST" and registro.cancelado_em is None:
        motivo = request.POST.get("motivo", "").strip()
        if request.POST.get("prova") != "sim":
            erro = "Marque a prova de vida para continuar."
        else:
            try:
                cancelar_com_prova_de_vida(registro, request.user, motivo)
                return redirect("prova_de_vida", codigo=registro.codigo)
            except CondicaoNaoAtendida as recusa:
                # Dois cliques no botão, ou a analista cancelou primeiro: a página mostra o caso cancelado.
                # Double click on the button, or the analyst cancelled first: the page shows the cancelled case.
                if Caso.objects.filter(pk=registro.pk, cancelado_em__isnull=False).exists():
                    return redirect("prova_de_vida", codigo=registro.codigo)
                erro = str(recusa)

    contexto = {
        "caso": registro,
        **situacao_dos_pedidos(registro),
        "prova": ProvaDeVida.objects.filter(caso=registro).first(),
        "cancelado_por_mim": registro.cancelado_por_id == request.user.pk,
        "vigente": versao_vigente(request.user),
        "erro": erro,
        "motivo": motivo,
        "tamanho_maximo": TAMANHO_DO_MOTIVO_DO_CANCELAMENTO,
    }
    return render(request, "cartorio/prova_de_vida.html", contexto)


@acao_exigida(estados.CANCELAR_CASO)
def caso_cancelar(request, codigo):
    """Transição 14 pela analista: tela que mostra o que o cancelamento faz e pede o motivo.

    O titular cancela pela página da prova de vida, então esta tela o manda
    para lá. Titular de outro caso recebe "não encontrado".

    Transition 14 by the analyst: screen that shows what the cancellation does and asks for the reason.

    The holder cancels through the proof-of-life page, so this screen sends
    them there. The holder of another case gets "not found".
    """
    registro = get_object_or_404(Caso.objects.select_related("titular", "versao"), codigo=codigo.upper())
    if request.user.papel != Usuario.Papel.ANALISTA:
        if registro.titular_id == request.user.pk:
            return redirect("prova_de_vida", codigo=registro.codigo)
        registrar_negado(request, caso=registro)
        raise Http404("Caso não encontrado.")
    if not pode_cancelar(registro, request.user):
        return redirect("caso", codigo=registro.codigo)

    erro = ""
    motivo = ""
    if request.method == "POST":
        motivo = request.POST.get("motivo", "").strip()
        if request.POST.get("ciente") != "sim":
            erro = "Marque a declaração para continuar."
        else:
            try:
                cancelar_caso(registro, request.user, motivo)
                return redirect("caso", codigo=registro.codigo)
            except CondicaoNaoAtendida as recusa:
                # O titular cancelou primeiro, ou os pedidos terminaram enquanto a tela estava aberta.
                # The holder cancelled first, or the requests finished while the screen was open.
                if not pode_cancelar(Caso.objects.get(pk=registro.pk), request.user):
                    return redirect("caso", codigo=registro.codigo)
                erro = str(recusa)

    parados = pedidos_sem_confirmacao_possivel(registro)
    contexto = {
        "caso": registro,
        **situacao_dos_pedidos(registro),
        # RF13: quando o cancelamento vem da falta de confirmação, a tela diz quais pedidos pararam e quais seguem.
        # RF13: when the cancellation comes from the lack of confirmation, the screen says which requests stopped and which go on.
        "sem_confirmacao": parados,
        "ainda_seguem": _ainda_seguem(registro, {pedido.pk for pedido in parados}) if parados else [],
        "erro": erro,
        "motivo": motivo,
        "tamanho_maximo": TAMANHO_DO_MOTIVO_DO_CANCELAMENTO,
    }
    return render(request, "cartorio/cancelar.html", contexto)


# ---------------------------------------------------------------------------
# Reinício da demonstração.
# Demo reset.
# ---------------------------------------------------------------------------

def reiniciar_demonstracao(request):
    """Tela que confirma e executa o reinício dos dados fictícios.

    É aberta a qualquer visitante, como a tela de entrada, porque o link
    público é um banco só e não tem contas. Só existe em modo de demonstração
    (ver cartorio/demonstracao.py).

    Screen that confirms and runs the reset of the fictional data.

    It is open to any visitor, like the entry screen, because the public link
    is a single database with no accounts. It only exists in demo mode (see
    cartorio/demonstracao.py).
    """
    if not relogio.modo_demonstracao():
        raise Http404("Página não encontrada.")
    erro = ""
    if request.method == "POST":
        if request.POST.get("ciente") != "sim":
            erro = "Marque a declaração para continuar."
        else:
            reiniciar(ator=request.user if request.user.is_authenticated else None)
            return redirect(reverse("inicio") + "?reiniciada=1")
    return render(request, "cartorio/reiniciar.html", {"erro": erro})

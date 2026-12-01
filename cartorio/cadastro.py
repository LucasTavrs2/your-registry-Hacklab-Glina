"""Regras do cadastro de beneficiários (RF1) e revogação de indicações (RF12).

Toda alteração passa por criar_versao(): valida as regras e grava uma versão
nova, sem tocar nas anteriores. Retirar um beneficiário é revogar a indicação
dele, e a versão nova só é gravada com o motivo.

Alterar o cadastro não muda um caso já aberto: o caso guarda a versão que
valia quando o evento foi comunicado (ver Caso.versao).

Rules of the beneficiary registration (RF1) and revocation of nominations (RF12).

Every change goes through criar_versao(): it validates the rules and writes a
new version, leaving the previous ones untouched. Removing a beneficiary
revokes their nomination, and the new version is only written with the reason.

Changing the registration does not change a case already open: the case keeps
the version in force when the event was reported (see Caso.versao).
"""
from decimal import Decimal

from django.core.exceptions import PermissionDenied
from django.db import transaction

from cartorio import papeis, revogacao, trilha
from cartorio.auditoria import registrar
from cartorio.models import Beneficiario, PessoaConfianca, Usuario, VersaoCadastro

TOTAL_PESSOAS_CONFIANCA = 3

# Tamanho do campo "motivo" de uma versão (ver VersaoCadastro.motivo).
# Size of a version's "motivo" field (see VersaoCadastro.motivo).
TAMANHO_MAXIMO_DO_MOTIVO = 200


class CadastroInvalido(Exception):
    """O cadastro enviado descumpre uma ou mais regras. Ver .erros.

    The submitted registration breaks one or more rules. See .erros.
    """

    def __init__(self, erros):
        super().__init__("; ".join(erros))
        self.erros = erros


def versao_vigente(titular):
    """Versão mais recente do cadastro do titular, ou None.

    Latest version of the holder's registration, or None.
    """
    return VersaoCadastro.objects.filter(titular=titular).order_by("-numero").first()


def validar(titular, beneficiarios, pessoas_confianca):
    """Confere as regras do cadastro e devolve a lista de erros (vazia se estiver certo).

    beneficiarios: lista de dicionários com nome, pais, data_nascimento,
    percentual e, opcionalmente, usuario e representante.
    pessoas_confianca: lista de usuários.

    Checks the registration rules and returns the list of errors (empty when valid).

    beneficiarios: list of dicts with nome, pais, data_nascimento, percentual
    and, optionally, usuario and representante.
    pessoas_confianca: list of users.
    """
    erros = []

    if not beneficiarios:
        erros.append("Indique pelo menos um beneficiário.")

    # Os percentuais são positivos e somam exatamente 100.
    # Percentages are positive and add up to exactly 100.
    if any(Decimal(b["percentual"]) <= 0 for b in beneficiarios):
        erros.append("Todo percentual precisa ser maior que zero.")
    soma = sum((Decimal(b["percentual"]) for b in beneficiarios), Decimal("0"))
    if beneficiarios and soma != Decimal("100"):
        erros.append(f"Os percentuais somam {soma.normalize():f}%; precisam somar 100%.")

    # O mesmo beneficiário não aparece duas vezes.
    # The same beneficiary does not appear twice.
    vistos = set()
    perfis_vistos = set()
    for b in beneficiarios:
        chave = revogacao.chave(b["nome"], b["data_nascimento"])
        if chave in vistos:
            erros.append(f"O beneficiário {b['nome']} aparece mais de uma vez.")
        vistos.add(chave)
        usuario = b.get("usuario")
        if usuario is not None:
            if usuario.pk in perfis_vistos:
                erros.append(f"O perfil de {usuario.get_full_name()} está ligado a mais de um beneficiário.")
            perfis_vistos.add(usuario.pk)
            if usuario.pk == titular.pk:
                erros.append("O titular não pode ser beneficiário do próprio cadastro.")

    # São três pessoas de confiança, distintas, e nenhuma é parte interessada.
    # There are three trusted people, all distinct, and none is an interested party.
    ids_confianca = [pessoa.pk for pessoa in pessoas_confianca]
    if len(ids_confianca) != TOTAL_PESSOAS_CONFIANCA or len(set(ids_confianca)) != TOTAL_PESSOAS_CONFIANCA:
        erros.append("Indique três pessoas de confiança diferentes.")
    for pessoa in pessoas_confianca:
        if pessoa.papel != Usuario.Papel.PESSOA_CONFIANCA:
            erros.append(f"{pessoa.get_full_name()} não tem o papel de pessoa de confiança.")
        if pessoa.pk == titular.pk:
            erros.append("O titular não pode ser pessoa de confiança do próprio cadastro.")
        if pessoa.pk in perfis_vistos:
            erros.append(f"{pessoa.get_full_name()} é beneficiário e não pode ser pessoa de confiança.")

    return erros


def indicacoes_revogadas(vigente, beneficiarios):
    """Nomes dos beneficiários da versão vigente que não estão na lista nova.

    Names of the beneficiaries in the current version that are not in the new list.
    """
    if vigente is None:
        return []
    anteriores = [(b.nome, b.data_nascimento) for b in vigente.beneficiarios.all()]
    novos = [(b["nome"], b["data_nascimento"]) for b in beneficiarios]
    return revogacao.revogados(anteriores, novos)


def historico_com_revogacoes(titular):
    """Versões do cadastro do titular, da mais nova para a mais antiga, com quem foi revogado em cada uma.

    Devolve dicionários com "versao" e "revogadas" (os nomes que estavam na
    versão anterior e saíram nesta).

    The holder's registration versions, newest first, with who was revoked in each one.

    Returns dicts with "versao" and "revogadas" (the names that were in the
    previous version and left in this one).
    """
    versoes = VersaoCadastro.objects.filter(titular=titular).prefetch_related("beneficiarios").order_by("numero")
    linhas = []
    anteriores = None
    for versao in versoes:
        atuais = [(b.nome, b.data_nascimento) for b in versao.beneficiarios.all()]
        linhas.append({
            "versao": versao,
            "revogadas": revogacao.revogados(anteriores, atuais) if anteriores is not None else [],
        })
        anteriores = atuais
    linhas.reverse()
    return linhas


@transaction.atomic
def criar_versao(titular, criada_por, beneficiarios, pessoas_confianca, instrucoes="", motivo=""):
    """Grava uma versão nova do cadastro e devolve essa versão.

    Só o próprio titular altera o cadastro. Se a versão nova retira um
    beneficiário da vigente, o motivo é obrigatório: é a revogação da
    indicação. Se alguma regra falhar, levanta CadastroInvalido e nada é gravado.

    Writes a new version of the registration and returns it.

    Only the holder changes the registration. If the new version removes a
    beneficiary of the current one, the reason is mandatory: that is the
    revocation of the nomination. If any rule fails, raises CadastroInvalido
    and nothing is written.
    """
    if criada_por.pk != titular.pk or not papeis.pode(criada_por.papel, trilha.ALTERAR_CADASTRO):
        raise PermissionDenied("Só o titular pode alterar o próprio cadastro.")

    # Trava a linha do titular para duas alterações simultâneas não usarem o mesmo número
    # e para a comparação com a versão vigente não ficar desatualizada.
    # Locks the holder's row so two simultaneous changes cannot take the same number
    # and the comparison with the current version does not go stale.
    Usuario.objects.select_for_update().get(pk=titular.pk)
    vigente = versao_vigente(titular)

    motivo = motivo.strip()
    erros = validar(titular, beneficiarios, pessoas_confianca)
    revogadas = indicacoes_revogadas(vigente, beneficiarios)
    if revogadas and not motivo:
        erros.append(f"Informe o motivo da revogação da indicação de {revogacao.em_texto(revogadas)}.")
    if len(motivo) > TAMANHO_MAXIMO_DO_MOTIVO:
        erros.append(f"O motivo pode ter até {TAMANHO_MAXIMO_DO_MOTIVO} caracteres.")
    if erros:
        raise CadastroInvalido(erros)

    versao = VersaoCadastro.objects.create(
        titular=titular,
        numero=(vigente.numero if vigente else 0) + 1,
        criada_por=criada_por,
        instrucoes=instrucoes,
        motivo=motivo,
    )
    for b in beneficiarios:
        Beneficiario.objects.create(
            versao=versao,
            nome=b["nome"].strip(),
            pais=b["pais"],
            data_nascimento=b["data_nascimento"],
            percentual=Decimal(b["percentual"]),
            usuario=b.get("usuario"),
            representante=b.get("representante"),
        )
    for pessoa in pessoas_confianca:
        PessoaConfianca.objects.create(versao=versao, usuario=pessoa)
    # A trilha guarda só o número da versão. Os nomes e percentuais ficam na própria versão.
    # The trail keeps only the version number. Names and percentages stay in the version itself.
    registrar(trilha.ALTERAR_CADASTRO, ator=criada_por, dados={"versao_cadastro": versao.numero})
    return versao

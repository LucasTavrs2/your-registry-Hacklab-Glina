"""Modelos do núcleo do Cartório Digital.

Models of the Digital Registry core.
"""
import secrets

from django.contrib.auth.models import AbstractUser
from django.db import models

from cartorio import estados, trilha
from cartorio.demo import grupo_do_perfil
from cartorio.documentos import nome_do_documento
from cartorio.etapas import tom_do_estado
from cartorio.paises import nome_do_pais


class Usuario(AbstractUser):
    """Usuário do sistema, com um papel no cartório.

    O papel define o que a pessoa pode fazer. Os perfis de demonstração
    (demo=True) são fictícios e podem ser usados sem senha na página inicial.

    System user, with a role in the registry.

    The role defines what the person can do. Demo profiles (demo=True) are
    fictional and can be used without a password from the home page.
    """

    class Papel(models.TextChoices):
        TITULAR = "titular", "Titular"
        BENEFICIARIO = "beneficiario", "Beneficiário"
        REPRESENTANTE = "representante", "Representante legal"
        PESSOA_CONFIANCA = "pessoa_confianca", "Pessoa de confiança"
        ASSESSOR = "assessor", "Assessor"
        ANALISTA = "analista", "Analista"
        AUDITOR = "auditor", "Auditor"

    # Em branco só para contas administrativas, que não atuam nos casos.
    # Blank only for administrative accounts, which do not act on cases.
    papel = models.CharField(max_length=20, choices=Papel.choices, blank=True)

    # Marca os perfis fictícios criados para a demonstração.
    # Marks the fictional profiles created for the demo.
    demo = models.BooleanField(default=False)

    @property
    def grupo_demo(self):
        # Família ou equipe do perfil fictício, para a faixa que mostra quem está usando o sistema.
        # Family or staff group of the fictional profile, for the band that shows who is using the system.
        return grupo_do_perfil(self.username) if self.demo else ""

    @property
    def rotulo(self):
        # Nome e papel juntos, como "Renato Lima (Assessor)".
        # Name and role together, such as "Renato Lima (Assessor)".
        return str(self)

    def __str__(self):
        nome = self.get_full_name() or self.username
        if self.papel:
            return f"{nome} ({self.get_papel_display()})"
        return nome


class Posicao(models.Model):
    """Posição do titular na estrutura de investimento fictícia.

    Holder's position in the fictional investment structure.
    """

    titular = models.OneToOneField(Usuario, on_delete=models.PROTECT, related_name="posicao")
    pais_estrutura = models.CharField(max_length=3, default="ALV")
    cotas = models.PositiveIntegerField()
    valor_cota = models.DecimalField(max_digits=12, decimal_places=2)
    data_aporte = models.DateField()

    @property
    def nome_pais_estrutura(self):
        return nome_do_pais(self.pais_estrutura)

    def __str__(self):
        return f"{self.cotas} cotas de {self.titular.get_full_name()}"


class RegistroImutavel(models.Model):
    """Base dos registros que nunca são editados nem apagados.

    Para mudar o cadastro, cria-se uma versão nova. É isso que mantém o histórico.

    Base for records that are never edited or deleted.

    To change the registration, a new version is created. That keeps the history.
    """

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise RuntimeError("Registro imutável: crie uma nova versão do cadastro.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise RuntimeError("Registro imutável: não pode ser apagado.")


class VersaoCadastro(RegistroImutavel):
    """Uma versão do cadastro de beneficiários de um titular.

    A versão vigente é a de maior número. As anteriores formam o histórico.

    One version of a holder's beneficiary registration.

    The current version is the one with the highest number. Older ones are the history.
    """

    titular = models.ForeignKey(Usuario, on_delete=models.PROTECT, related_name="versoes_cadastro")
    numero = models.PositiveIntegerField()
    criada_em = models.DateTimeField(auto_now_add=True)
    criada_por = models.ForeignKey(Usuario, on_delete=models.PROTECT, related_name="+")
    instrucoes = models.TextField(blank=True)
    motivo = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["-numero"]
        constraints = [
            models.UniqueConstraint(fields=["titular", "numero"], name="versao_unica_por_titular"),
        ]

    def __str__(self):
        return f"Versão {self.numero} do cadastro de {self.titular.get_full_name()}"


class Beneficiario(RegistroImutavel):
    """Beneficiário indicado em uma versão do cadastro.

    É um registro, não um login: pode existir sem perfil de acesso, como no caso
    de um menor de idade, que age por meio do representante.

    Beneficiary named in one version of the registration.

    It is a record, not a login: it can exist with no access profile, as with
    a minor, who acts through the representative.
    """

    versao = models.ForeignKey(VersaoCadastro, on_delete=models.CASCADE, related_name="beneficiarios")
    nome = models.CharField(max_length=120)
    pais = models.CharField(max_length=3)
    data_nascimento = models.DateField()
    percentual = models.DecimalField(max_digits=5, decimal_places=2)
    usuario = models.ForeignKey(
        Usuario, on_delete=models.PROTECT, related_name="+", null=True, blank=True)
    representante = models.ForeignKey(
        Usuario, on_delete=models.PROTECT, related_name="+", null=True, blank=True)

    class Meta:
        ordering = ["id"]

    @property
    def nome_pais(self):
        return nome_do_pais(self.pais)

    def idade_em(self, data):
        """Idade completa na data informada. O motor recebe a idade, não o relógio.

        Full age on the given date. The engine receives the age, not the clock.
        """
        anos = data.year - self.data_nascimento.year
        if (data.month, data.day) < (self.data_nascimento.month, self.data_nascimento.day):
            anos -= 1
        return anos

    def __str__(self):
        return f"{self.nome} ({self.percentual}%)"


class PessoaConfianca(RegistroImutavel):
    """Pessoa de confiança indicada em uma versão do cadastro.

    Trusted person named in one version of the registration.
    """

    versao = models.ForeignKey(VersaoCadastro, on_delete=models.CASCADE, related_name="pessoas_confianca")
    usuario = models.ForeignKey(Usuario, on_delete=models.PROTECT, related_name="+")

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.usuario.get_full_name()


# Letras e números fáceis de ler e de ditar: sem 0, O, 1 e I.
# Letters and digits that are easy to read and to say aloud: no 0, O, 1 or I.
ALFABETO_DO_CODIGO = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def gerar_codigo_do_caso():
    """Código sorteado do caso, como CASO-7QM2XP. Não dá para adivinhar pela ordem.

    Random case code, such as CASO-7QM2XP. It cannot be guessed from the order.
    """
    return "CASO-" + "".join(secrets.choice(ALFABETO_DO_CODIGO) for _ in range(6))


class Caso(models.Model):
    """Caso de sucessão aberto quando o evento é comunicado.

    Guarda o que é comum a todos os beneficiários: quem comunicou, a versão do
    cadastro que valia naquele momento e o cancelamento. O andamento fica em
    cada Pedido.

    Succession case opened when the event is reported.

    It keeps what is common to every beneficiary: who reported it, the
    registration version in force at that moment and the cancellation. The
    progress lives in each Pedido.
    """

    # É o código que vai no aviso e que o beneficiário digita em "Recebi um aviso".
    # This is the code sent in the notice and typed by the beneficiary on "Recebi um aviso".
    codigo = models.CharField(max_length=12, unique=True, default=gerar_codigo_do_caso, editable=False)
    titular = models.ForeignKey(Usuario, on_delete=models.PROTECT, related_name="casos")
    # A versão fica congelada: alterar o cadastro depois não muda o caso.
    # The version is frozen: changing the registration later does not change the case.
    versao = models.ForeignKey(VersaoCadastro, on_delete=models.PROTECT, related_name="casos")
    comunicado_por = models.ForeignKey(Usuario, on_delete=models.PROTECT, related_name="+")
    comunicado_em = models.DateTimeField(auto_now_add=True)
    # O que a pessoa declarou ao comunicar o evento.
    # What the person stated when reporting the event.
    relato = models.TextField(blank=True)
    cancelado_em = models.DateTimeField(null=True, blank=True)
    cancelado_por = models.ForeignKey(
        Usuario, on_delete=models.PROTECT, related_name="+", null=True, blank=True)
    motivo_cancelamento = models.TextField(blank=True)
    # Dias adiantados no relógio de teste deste caso. Fica em zero fora do modo
    # de demonstração (ver cartorio/relogio.py).
    # Days moved forward on this case's test clock. It stays at zero outside
    # demo mode (see cartorio/relogio.py).
    dias_adiantados = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-id"]
        constraints = [
            # O banco garante um só caso em aberto por titular, mesmo com dois cliques ao mesmo tempo.
            # The database guarantees a single open case per holder, even with two clicks at once.
            models.UniqueConstraint(
                fields=["titular"],
                condition=models.Q(cancelado_em__isnull=True),
                name="um_caso_aberto_por_titular",
            ),
        ]

    def __str__(self):
        return f"{self.codigo} de {self.titular.get_full_name()}"


class Pedido(models.Model):
    """Pedido de um beneficiário dentro de um caso. É aqui que vive o estado.

    Há um pedido por beneficiário, e um não trava o outro. O estado só muda por
    cartorio/pedidos.py, que confere a tabela de cartorio/estados.py.

    One beneficiary's request inside a case. This is where the state lives.

    There is one request per beneficiary, and one does not block another. The
    state only changes through cartorio/pedidos.py, which checks the table in
    cartorio/estados.py.
    """

    caso = models.ForeignKey(Caso, on_delete=models.PROTECT, related_name="pedidos")
    beneficiario = models.ForeignKey(Beneficiario, on_delete=models.PROTECT, related_name="pedidos")
    estado = models.CharField(max_length=30, choices=estados.ESTADOS)
    # Último dia em que o pedido pode ser contestado. É gravado quando o parecer
    # aprova o pedido, com o prazo em dias que a regra efetiva define (RF10).
    # Last day on which the request can be contested. It is stored when the
    # opinion approves the request, with the number of days set by the effective rule (RF10).
    contestacao_ate = models.DateField(null=True, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(fields=["caso", "beneficiario"], name="um_pedido_por_beneficiario"),
        ]

    @property
    def finalizado(self):
        return self.estado in estados.ESTADOS_FINAIS

    @property
    def tom(self):
        # Tom do selo que mostra o estado na tela: andamento, ok ou neutro.
        # Tone of the badge that shows the state on screen: andamento (ongoing), ok or neutro (neutral).
        return tom_do_estado(self.estado)

    def __str__(self):
        return f"Pedido de {self.beneficiario.nome} no {self.caso.codigo}: {self.get_estado_display()}"


class RegistroTransicao(RegistroImutavel):
    """Histórico do pedido: uma linha para cada transição que aconteceu.

    Nunca é editado nem apagado. Autor em branco significa que foi o sistema.

    Request history: one row for each transition that happened.

    It is never edited or deleted. A blank author means the system did it.
    """

    pedido = models.ForeignKey(Pedido, on_delete=models.PROTECT, related_name="transicoes")
    # Número da linha na tabela de transições (1 a 14).
    # Row number in the transition table (1 to 14).
    numero = models.PositiveSmallIntegerField()
    de = models.CharField(max_length=30, blank=True)
    para = models.CharField(max_length=30)
    acao = models.CharField(max_length=30)
    autor = models.ForeignKey(
        Usuario, on_delete=models.PROTECT, related_name="+", null=True, blank=True)
    detalhe = models.TextField(blank=True)
    ocorrida_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    @property
    def nome_de(self):
        return estados.nome_do_estado(self.de)

    @property
    def nome_para(self):
        return estados.nome_do_estado(self.para)

    @property
    def nome_acao(self):
        return dict(estados.ACOES).get(self.acao, self.acao)

    @property
    def nome_autor(self):
        return self.autor.get_full_name() if self.autor else "Sistema"

    @property
    def papel_autor(self):
        # Para quem não é da equipe, o histórico mostra o papel, e não o nome de quem agiu.
        # For people outside the staff, the history shows the role, not the name of who acted.
        return self.autor.get_papel_display() if self.autor else "Sistema"

    def __str__(self):
        return f"{self.nome_de} -> {self.nome_para} ({self.nome_acao})"


class Mensagem(RegistroImutavel):
    """Mensagem da caixa de saída simulada (RF2).

    Nada é enviado de verdade: o aviso fica guardado aqui e aparece na tela de
    quem o receberia. Como todo registro imutável, não é editado nem apagado.

    Message in the simulated outbox (RF2).

    Nothing is really sent: the notice is stored here and shown on the screen
    of whoever would receive it. Like every immutable record, it is never
    edited or deleted.
    """

    class Tipo(models.TextChoices):
        AVISO_BENEFICIARIO = "aviso_beneficiario", "Aviso ao beneficiário"
        PEDIDO_CONFIRMACAO = "pedido_confirmacao", "Pedido de confirmação"
        CASO_CANCELADO = "caso_cancelado", "Aviso de caso cancelado"
        AVISO_REPRESENTANTE = "aviso_representante", "Aviso ao representante cadastrado"

    caso = models.ForeignKey(Caso, on_delete=models.PROTECT, related_name="mensagens")
    pedido = models.ForeignKey(
        Pedido, on_delete=models.PROTECT, related_name="mensagens", null=True, blank=True)
    tipo = models.CharField(max_length=30, choices=Tipo.choices)
    # Em branco quando a pessoa não tem perfil de acesso: o contato é feito pelo assessor.
    # Blank when the person has no access profile: the advisor makes the contact.
    destinatario = models.ForeignKey(
        Usuario, on_delete=models.PROTECT, related_name="mensagens", null=True, blank=True)
    nome_destinatario = models.CharField(max_length=120)
    assunto = models.CharField(max_length=160)
    corpo = models.TextField()
    criada_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]

    def __str__(self):
        return f"{self.get_tipo_display()} para {self.nome_destinatario} ({self.caso.codigo})"


class DocumentoEnviado(RegistroImutavel):
    """Documento simulado apresentado em um pedido (RF3).

    Guarda só o tipo, quem apresentou e quando. Nenhum arquivo é recebido.
    Cada tipo entra uma única vez por pedido.

    Simulated document presented in a request (RF3).

    It keeps only the type, who presented it and when. No file is received.
    Each type is recorded only once per request.
    """

    pedido = models.ForeignKey(Pedido, on_delete=models.PROTECT, related_name="documentos")
    # Mesmo código usado nos arquivos de regra, como "atestado_obito".
    # Same code used in the rule files, such as "atestado_obito".
    tipo = models.CharField(max_length=40)
    enviado_por = models.ForeignKey(Usuario, on_delete=models.PROTECT, related_name="+")
    enviado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(fields=["pedido", "tipo"], name="um_documento_de_cada_tipo_por_pedido"),
        ]

    @property
    def nome(self):
        return nome_do_documento(self.tipo)

    def __str__(self):
        return f"{self.nome} de {self.pedido.beneficiario.nome}"


class Confirmacao(RegistroImutavel):
    """Resposta de uma pessoa de confiança sobre o evento comunicado (RF4).

    Cada pessoa responde uma única vez por caso, e a resposta não muda depois.
    "Não confirmo" também é resposta, e fica registrada.

    A trusted person's answer about the reported event (RF4).

    Each person answers only once per case, and the answer never changes.
    "Não confirmo" is also an answer, and it is recorded.
    """

    caso = models.ForeignKey(Caso, on_delete=models.PROTECT, related_name="confirmacoes")
    pessoa = models.ForeignKey(Usuario, on_delete=models.PROTECT, related_name="+")
    confirma = models.BooleanField()
    observacao = models.TextField(blank=True)
    respondida_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            # Mesmo com dois cliques ao mesmo tempo, o banco guarda uma resposta por pessoa.
            # Even with two clicks at once, the database keeps one answer per person.
            models.UniqueConstraint(fields=["caso", "pessoa"], name="uma_resposta_por_pessoa_de_confianca"),
        ]

    def __str__(self):
        resposta = "confirmou" if self.confirma else "não confirmou"
        return f"{self.pessoa.get_full_name()} {resposta} ({self.caso.codigo})"


class RevisaoAnalista(RegistroImutavel):
    """Revisão de um analista sobre um pedido, quando a regra do país exige.

    O analista não decide o pedido: a revisão entra como um dado do caso, e o
    motor de regras avalia de novo. Vale a revisão mais recente.

    An analyst's review of a request, when the country's rule requires one.

    The analyst does not decide the request: the review goes in as case data,
    and the rules engine evaluates again. The latest review is the one that counts.
    """

    pedido = models.ForeignKey(Pedido, on_delete=models.PROTECT, related_name="revisoes")
    analista = models.ForeignKey(Usuario, on_delete=models.PROTECT, related_name="+")
    aprovada = models.BooleanField()
    justificativa = models.TextField()
    registrada_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        resultado = "aprovada" if self.aprovada else "reprovada"
        return f"Revisão {resultado} de {self.pedido.beneficiario.nome}"


class Contestacao(RegistroImutavel):
    """Contestação de um pedido aprovado, feita dentro do prazo (RF10).

    Quem contesta é outro beneficiário do mesmo caso (ou o representante dele)
    ou o assessor. Cada pedido recebe no máximo uma contestação, porque ela
    tira o pedido do prazo e o leva à revisão humana. O motivo fica aqui, e
    não na trilha de auditoria, que não guarda texto livre.

    Contestation of an approved request, filed within the deadline (RF10).

    It is filed by another beneficiary of the same case (or their
    representative) or by the advisor. Each request gets at most one
    contestation, because it takes the request out of the deadline and into
    human review. The reason is kept here, not in the audit trail, which
    stores no free text.
    """

    pedido = models.OneToOneField(Pedido, on_delete=models.PROTECT, related_name="contestacao")
    autor = models.ForeignKey(Usuario, on_delete=models.PROTECT, related_name="+")
    motivo = models.TextField()
    registrada_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"Contestação do pedido de {self.pedido.beneficiario.nome}"


class DecisaoContestacao(RegistroImutavel):
    """Decisão do analista sobre uma contestação, sempre com justificativa (RF10).

    Aceitar encerra o pedido; rejeitar libera o pedido para a escolha da
    saída. Como a contestação não pode ser editada, a decisão é um registro à parte.

    The analyst's decision on a contestation, always with a justification (RF10).

    Accepting closes the request; rejecting releases the request for the
    choice of exit. Since the contestation cannot be edited, the decision is
    a separate record.
    """

    contestacao = models.OneToOneField(Contestacao, on_delete=models.PROTECT, related_name="decisao")
    analista = models.ForeignKey(Usuario, on_delete=models.PROTECT, related_name="+")
    aceita = models.BooleanField()
    justificativa = models.TextField()
    registrada_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        resultado = "aceita" if self.aceita else "rejeitada"
        return f"Contestação {resultado}: pedido de {self.contestacao.pedido.beneficiario.nome}"


class ProvaDeVida(RegistroImutavel):
    """Prova de vida do titular em um caso aberto em nome dele (RF12).

    É SIMULADA: o protótipo não confere rosto nem documento. O registro guarda
    só quem fez a prova, em qual caso e quando. Sem ele, o titular não cancela
    o caso (ver cartorio/pedidos.py). Cada caso recebe no máximo uma prova.

    The holder's proof of life in a case opened in their name (RF12).

    It is SIMULATED: the prototype checks no face and no document. The record
    keeps only who gave the proof, in which case and when. Without it, the
    holder cannot cancel the case (see cartorio/pedidos.py). Each case gets
    at most one proof.
    """

    caso = models.OneToOneField(Caso, on_delete=models.PROTECT, related_name="prova_de_vida")
    titular = models.ForeignKey(Usuario, on_delete=models.PROTECT, related_name="+")
    registrada_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"Prova de vida de {self.titular.get_full_name()} no {self.caso.codigo}"


class RepresentanteDoPedido(RegistroImutavel):
    """Representante cadastrado em um pedido, quando a regra exige um e o cadastro do titular não traz (RF14).

    São dois casos: o recebimento indireto, em que a posição fica com um
    representante local, e o beneficiário menor de idade indicado sem
    representante legal. O cadastro do titular fica congelado no caso, então
    o representante é ligado ao pedido. Quem cadastra é o assessor. Cada
    pedido tem no máximo um, e o registro não muda depois de gravado.

    Representative registered on a request, when the rule requires one and
    the holder's registration has none (RF14).

    There are two cases: indirect receipt, where the position stays with a
    local representative, and an underage beneficiary named without a legal
    representative. The holder's registration is frozen in the case, so the
    representative is attached to the request. The advisor registers it. Each
    request has at most one, and the record does not change once stored.
    """

    pedido = models.OneToOneField(Pedido, on_delete=models.PROTECT, related_name="representante_cadastrado")
    representante = models.ForeignKey(Usuario, on_delete=models.PROTECT, related_name="+")
    # Citação da regra que exigiu o representante, como "BRI v1.0 item 5".
    # Citation of the rule that required the representative, such as "BRI v1.0 item 5".
    regra = models.CharField(max_length=60)
    cadastrado_por = models.ForeignKey(Usuario, on_delete=models.PROTECT, related_name="+")
    registrado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.representante.get_full_name()} representa {self.pedido.beneficiario.nome}"


def gerar_protocolo_da_saida():
    """Protocolo sorteado da liquidação simulada, como SIM-7QM2XPK4.

    Random protocol of the simulated settlement, such as SIM-7QM2XPK4.
    """
    return "SIM-" + "".join(secrets.choice(ALFABETO_DO_CODIGO) for _ in range(8))


class Saida(RegistroImutavel):
    """Saída escolhida pelo beneficiário e executada uma única vez (RF11).

    Guarda a escolha, o que foi enviado ao motor e a conta que ele devolveu,
    do jeito que estavam na hora da execução. Há no máximo uma saída por
    pedido, e ela não pode ser editada nem apagada. A liquidação é simulada:
    nenhuma cota e nenhum valor mudam de mãos de verdade.

    Exit chosen by the beneficiary and executed only once (RF11).

    It keeps the choice, what was sent to the engine and the calculation it
    returned, exactly as they were at execution time. There is at most one
    exit per request, and it can be neither edited nor deleted. The
    settlement is simulated: no share and no amount really change hands.
    """

    class Tipo(models.TextChoices):
        PORTABILIDADE = "portabilidade", "Portabilidade"
        RESGATE = "resgate", "Resgate"

    pedido = models.OneToOneField(Pedido, on_delete=models.PROTECT, related_name="saida")
    tipo = models.CharField(max_length=20, choices=Tipo.choices)
    escolhida_por = models.ForeignKey(Usuario, on_delete=models.PROTECT, related_name="+")
    # A entrada e a conta do motor, para a saída poder ser conferida depois.
    # The engine's input and calculation, so the exit can be checked later.
    entrada = models.JSONField()
    calculo = models.JSONField()
    protocolo = models.CharField(max_length=12, unique=True, default=gerar_protocolo_da_saida, editable=False)
    registrada_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.get_tipo_display()} do pedido de {self.pedido.beneficiario.nome} ({self.protocolo})"


class Parecer(RegistroImutavel):
    """Parecer emitido pelo motor de regras para um pedido.

    Guarda o que foi enviado ao motor e o que ele devolveu, do jeito que
    chegou. Com isso qualquer parecer pode ser conferido depois: a mesma
    entrada, com as mesmas regras, dá o mesmo resultado.

    Opinion issued by the rules engine for a request.

    It keeps what was sent to the engine and what it returned, exactly as
    received. So any opinion can be checked later: the same input, with the
    same rules, gives the same result.
    """

    pedido = models.ForeignKey(Pedido, on_delete=models.PROTECT, related_name="pareceres")
    # Ordem do parecer dentro do pedido: 1, 2, 3...
    # Order of the opinion within the request: 1, 2, 3...
    numero = models.PositiveIntegerField()
    decisao = models.CharField(max_length=20)
    entrada = models.JSONField()
    resultado = models.JSONField()
    emitido_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(fields=["pedido", "numero"], name="numero_de_parecer_unico_por_pedido"),
        ]

    def __str__(self):
        return f"Parecer {self.numero} de {self.pedido.beneficiario.nome}: {self.decisao}"


# Decisão do motor de regras em palavras, para o detalhe do registro de auditoria.
# The rules engine's decision in words, for the audit record's detail.
_DECISOES_DO_PARECER = {
    "aprova": "aprovado",
    "nega": "negado",
    "pede_documentos": "com pendências",
}


class ConsultaSoDeAcrescimo(models.QuerySet):
    """Consulta que recusa alterar ou apagar várias linhas de uma vez.

    RegistroImutavel já impede salvar e apagar um registro por vez. Esta
    consulta fecha o outro caminho que o Django oferece.

    Query that refuses to change or delete several rows at once.

    RegistroImutavel already blocks saving and deleting one record at a time.
    This query closes the other path Django offers.
    """

    def update(self, **kwargs):
        raise RuntimeError("A trilha de auditoria só aceita acréscimo: os registros não são alterados.")

    def bulk_update(self, objs, fields, batch_size=None):
        raise RuntimeError("A trilha de auditoria só aceita acréscimo: os registros não são alterados.")

    def delete(self):
        raise RuntimeError("A trilha de auditoria só aceita acréscimo: os registros não são apagados.")


class RegistroAuditoria(RegistroImutavel):
    """Um registro da trilha de auditoria, com hash encadeado (RF6).

    Há uma única cadeia para o sistema inteiro: cada registro guarda o hash
    do registro anterior e o próprio hash (ver cartorio/trilha.py). Não tem
    campo de texto livre, nem nome de pessoa: só códigos e identificadores.
    Quem grava é cartorio/auditoria.py, e mais ninguém.

    One record of the audit trail, with a chained hash (RF6).

    There is a single chain for the whole system: each record keeps the hash
    of the previous record and its own hash (see cartorio/trilha.py). It has
    no free-text field and no person's name: only codes and identifiers.
    cartorio/auditoria.py writes it, and nothing else does.
    """

    # Posição na cadeia: 1, 2, 3... Um número pulado mostra que um registro sumiu.
    # Position in the chain: 1, 2, 3... A skipped number shows that a record is gone.
    sequencia = models.PositiveBigIntegerField(unique=True)
    # Vem de quem grava, e não do banco, porque o instante entra no hash.
    # It comes from the writer, not from the database, because the instant goes into the hash.
    ocorrido_em = models.DateTimeField()
    caso = models.ForeignKey(
        Caso, on_delete=models.PROTECT, related_name="auditoria", null=True, blank=True)
    pedido = models.ForeignKey(
        Pedido, on_delete=models.PROTECT, related_name="auditoria", null=True, blank=True)
    # Em branco quando quem age é o sistema.
    # Blank when the system is acting.
    ator = models.ForeignKey(
        Usuario, on_delete=models.PROTECT, related_name="+", null=True, blank=True)
    # Papel do ator naquele momento, ou "sistema".
    # The actor's role at that moment, or "sistema".
    papel = models.CharField(max_length=20)
    acao = models.CharField(max_length=40)
    estado_anterior = models.CharField(max_length=30, blank=True)
    estado_novo = models.CharField(max_length=30, blank=True)
    # Regras que valiam para o pedido, como "ALV v1.0, BRI v1.0".
    # Rules that applied to the request, such as "ALV v1.0, BRI v1.0".
    versao_regra = models.CharField(max_length=60, blank=True)
    # Só as chaves listadas em cartorio/trilha.py (CHAVES_PERMITIDAS).
    # Only the keys listed in cartorio/trilha.py (CHAVES_PERMITIDAS).
    dados = models.JSONField(default=dict, blank=True)
    hash_anterior = models.CharField(max_length=64)
    hash_registro = models.CharField(max_length=64, unique=True)

    objects = ConsultaSoDeAcrescimo.as_manager()

    class Meta:
        ordering = ["sequencia"]

    def conteudo(self):
        """O que entra no hash deste registro (ver cartorio/trilha.py).

        What goes into this record's hash (see cartorio/trilha.py).
        """
        return trilha.montar_conteudo(
            sequencia=self.sequencia,
            instante=self.ocorrido_em,
            caso=self.caso_id,
            pedido=self.pedido_id,
            ator=self.ator_id,
            papel=self.papel,
            acao=self.acao,
            estado_anterior=self.estado_anterior,
            estado_novo=self.estado_novo,
            versao_regra=self.versao_regra,
            dados=self.dados,
        )

    @property
    def nome_acao(self):
        nomes = {**dict(estados.ACOES), **dict(trilha.EVENTOS)}
        return nomes.get(self.acao, self.acao)

    @property
    def nome_papel(self):
        if self.papel == trilha.SISTEMA:
            return "Sistema"
        return dict(Usuario.Papel.choices).get(self.papel, "Sem papel")

    @property
    def nome_ator(self):
        return self.ator.get_full_name() if self.ator else "Sistema"

    @property
    def nome_estado_anterior(self):
        return estados.nome_do_estado(self.estado_anterior)

    @property
    def nome_estado_novo(self):
        return estados.nome_do_estado(self.estado_novo)

    @property
    def detalhe(self):
        # Os dados extras em uma frase curta, para a tela do auditor.
        # The extra data as a short phrase, for the auditor's screen.
        dados = self.dados
        if "documento" in dados:
            return nome_do_documento(dados["documento"])
        if "confirma" in dados:
            return "Confirmou o falecimento" if dados["confirma"] else "Não confirmou"
        if "parecer" in dados:
            decisao = _DECISOES_DO_PARECER.get(dados.get("decisao"), dados.get("decisao"))
            return f"Parecer {dados['parecer']}: {decisao}"
        if "versao_cadastro" in dados:
            return f"Versão {dados['versao_cadastro']} do cadastro"
        if "linha" in dados:
            return f"Transição {dados['linha']} da tabela de estados"
        if "rota" in dados:
            return f"Tentou: {dados['rota']}"
        if "dias" in dados:
            return f"Relógio adiantado em {dados['dias']} dia(s), como simulação"
        if "saida" in dados:
            nome = {"portabilidade": "Portabilidade", "resgate": "Resgate"}.get(dados["saida"], dados["saida"])
            return f"{nome}, com liquidação simulada"
        return ""

    @property
    def hash_curto(self):
        # Começo do hash, para caber na tabela da tela. O hash inteiro continua no registro.
        # Start of the hash, to fit the on-screen table. The full hash stays in the record.
        return self.hash_registro[:12]

    def __str__(self):
        return f"{self.sequencia}: {self.nome_acao} ({self.nome_papel})"

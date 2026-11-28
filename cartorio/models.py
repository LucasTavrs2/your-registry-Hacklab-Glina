"""Modelos do núcleo do Cartório Digital.

Models of the Digital Registry core.
"""
from django.contrib.auth.models import AbstractUser
from django.db import models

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

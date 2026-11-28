"""Modelos do núcleo do Cartório Digital.

Models of the Digital Registry core.
"""
from django.contrib.auth.models import AbstractUser
from django.db import models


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

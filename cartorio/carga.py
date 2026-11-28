"""Carga dos dados fictícios de demonstração (ver docs/familias.md).

Pode rodar várias vezes: só cria o que ainda não existe.

Loading of the fictional demo data (see docs/familias.md).

Safe to run many times: it only creates what does not exist yet.
"""
from datetime import date
from decimal import Decimal

from cartorio.cadastro import criar_versao
from cartorio.demo import PERFIS_DEMO
from cartorio.models import Posicao, Usuario, VersaoCadastro


def criar_perfis_demo():
    """Cria ou atualiza os perfis fictícios e devolve quantos são.

    Creates or updates the fictional profiles and returns how many there are.
    """
    for perfil in PERFIS_DEMO:
        usuario, _ = Usuario.objects.update_or_create(
            username=perfil["username"],
            defaults={
                "first_name": perfil["first_name"],
                "last_name": perfil["last_name"],
                "papel": perfil["papel"],
                "demo": True,
                "is_active": True,
                "is_staff": False,
                "is_superuser": False,
            },
        )
        # Perfil de demonstração não tem senha: só entra pelo botão da página inicial.
        # A demo profile has no password: it only signs in through the home page button.
        if usuario.has_usable_password():
            usuario.set_unusable_password()
            usuario.save(update_fields=["password"])
    return len(PERFIS_DEMO)


def criar_cadastros_demo():
    """Cria as posições e os cadastros das duas famílias, se ainda não existirem.

    Creates the positions and registrations of the two families, if missing.
    """
    perfis = {usuario.username: usuario for usuario in Usuario.objects.filter(demo=True)}
    helena, alvaro = perfis["helena"], perfis["alvaro"]

    # Família 1: 1.000 cotas, aporte há 8 meses da data de referência (28/11/2026).
    # Family 1: 1,000 shares, deposit 8 months before the reference date (2026-11-28).
    Posicao.objects.get_or_create(
        titular=helena,
        defaults={"pais_estrutura": "ALV", "cotas": 1000, "valor_cota": Decimal("10.00"),
                  "data_aporte": date(2026, 3, 28)},
    )
    # Família 2: 2.000 cotas, aporte há 30 meses.
    # Family 2: 2,000 shares, deposit 30 months before.
    Posicao.objects.get_or_create(
        titular=alvaro,
        defaults={"pais_estrutura": "ALV", "cotas": 2000, "valor_cota": Decimal("10.00"),
                  "data_aporte": date(2024, 5, 28)},
    )

    if not VersaoCadastro.objects.filter(titular=helena).exists():
        confianca = [perfis["otavio"], perfis["livia"], perfis["sergio"]]
        # Versão 1: um ex-sócio com 100%. Depois Helena revoga essa indicação.
        # Version 1: a former partner with 100%. Helena later revokes it.
        criar_versao(
            titular=helena,
            criada_por=helena,
            beneficiarios=[
                {"nome": "Paulo Antunes", "pais": "ALV", "data_nascimento": date(1976, 1, 12),
                 "percentual": Decimal("100")},
            ],
            pessoas_confianca=confianca,
            motivo="Primeira indicação",
        )
        # Versão 2: os dois filhos. Caio é menor e age pelo representante.
        # Version 2: the two children. Caio is a minor and acts through the representative.
        criar_versao(
            titular=helena,
            criada_por=helena,
            beneficiarios=[
                {"nome": "Marina Duarte", "pais": "ALV", "data_nascimento": date(1992, 5, 10),
                 "percentual": Decimal("60"), "usuario": perfis["marina"]},
                {"nome": "Caio Duarte", "pais": "ALV", "data_nascimento": date(2011, 8, 20),
                 "percentual": Decimal("40"), "representante": perfis["bruno"]},
            ],
            pessoas_confianca=confianca,
            instrucoes="Marina não sabe do investimento. Avisar com cuidado.",
            motivo="Revogação da indicação anterior; passam a valer os filhos",
        )

    if not VersaoCadastro.objects.filter(titular=alvaro).exists():
        criar_versao(
            titular=alvaro,
            criada_por=alvaro,
            beneficiarios=[
                {"nome": "Clara Mendes", "pais": "BRI", "data_nascimento": date(1968, 3, 2),
                 "percentual": Decimal("50"), "usuario": perfis["clara"]},
                {"nome": "Tiago Mendes", "pais": "ALV", "data_nascimento": date(1997, 7, 15),
                 "percentual": Decimal("30"), "usuario": perfis["tiago"]},
                {"nome": "Sofia Mendes", "pais": "CNV", "data_nascimento": date(2001, 9, 30),
                 "percentual": Decimal("20"), "usuario": perfis["sofia"]},
            ],
            pessoas_confianca=[perfis["ivo"], perfis["nadia"], perfis["raul"]],
            motivo="Primeira indicação",
        )

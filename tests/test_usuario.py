"""Testes do modelo de usuário e dos papéis.

Tests of the user model and its roles.
"""
import pytest

from cartorio.models import Usuario


def test_existem_os_sete_papeis():
    assert set(Usuario.Papel.values) == {
        "titular",
        "beneficiario",
        "representante",
        "pessoa_confianca",
        "assessor",
        "analista",
        "auditor",
    }


@pytest.mark.django_db
def test_usuario_guarda_papel_e_marca_de_demonstracao():
    # Este teste grava no banco: prova que o PostgreSQL está configurado.
    # This test writes to the database: it proves PostgreSQL is configured.
    usuario = Usuario.objects.create_user(
        username="helena",
        first_name="Helena",
        last_name="Duarte",
        papel=Usuario.Papel.TITULAR,
        demo=True,
    )
    salvo = Usuario.objects.get(pk=usuario.pk)
    assert salvo.papel == "titular"
    assert salvo.demo is True
    assert str(salvo) == "Helena Duarte (Titular)"

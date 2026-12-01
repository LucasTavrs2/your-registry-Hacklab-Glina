"""Teste de que toda trava de linha do sistema usa no_key=True (RF16), sem banco.

Gravar na trilha faz o PostgreSQL conferir se o caso, o pedido e quem agiu
existem. Essa conferência espera por uma trava de linha comum, e duas
operações podiam ficar uma esperando a outra. Com no_key=True ela passa. O
teste lê o código de cartorio/ e falha se aparecer uma trava sem no_key=True.

Test that every row lock in the system uses no_key=True (RF16), with no database.

Writing to the trail makes PostgreSQL check that the case, the request and
whoever acted exist. That check waits for a plain row lock, and two
operations could end up waiting for each other. With no_key=True it goes
through. The test reads the code in cartorio/ and fails when a lock without
no_key=True shows up.
"""
import ast
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PASTA = RAIZ / "cartorio"


def _travas(arquivo):
    """Devolve as chamadas de select_for_update() de um arquivo.

    Returns the select_for_update() calls of one file.
    """
    arvore = ast.parse(arquivo.read_text(encoding="utf-8"))
    return [
        no for no in ast.walk(arvore)
        if isinstance(no, ast.Call)
        and isinstance(no.func, ast.Attribute)
        and no.func.attr == "select_for_update"
    ]


def _usa_no_key(chamada):
    return any(
        argumento.arg == "no_key"
        and isinstance(argumento.value, ast.Constant)
        and argumento.value.value is True
        for argumento in chamada.keywords
    )


def _arquivos():
    return sorted(arquivo for arquivo in PASTA.rglob("*.py") if "migrations" not in arquivo.parts)


def test_o_sistema_tem_travas_de_linha():
    # Se este número cair para zero, o teste de baixo deixou de conferir alguma coisa.
    # If this number drops to zero, the test below has stopped checking anything.
    assert sum(len(_travas(arquivo)) for arquivo in _arquivos()) > 0


def test_toda_trava_de_linha_usa_no_key():
    sem_no_key = [
        f"{arquivo.relative_to(RAIZ).as_posix()}, linha {chamada.lineno}"
        for arquivo in _arquivos()
        for chamada in _travas(arquivo)
        if not _usa_no_key(chamada)
    ]
    assert sem_no_key == [], "Trava de linha sem no_key=True: " + "; ".join(sem_no_key)

"""Reinício da demonstração.

O link público é um banco só, usado por todos os visitantes. Um caso deixado
aberto por um visitante impede o seguinte de refazer o roteiro. O reinício
apaga os casos e os cadastros e recria as duas famílias fictícias, como no
primeiro acesso.

Só existe em modo de demonstração (ver cartorio/relogio.py). Um sistema real
não teria como apagar a trilha de auditoria: aqui ela recomeça, e o primeiro
registro da cadeia nova diz que a demonstração foi reiniciada.

Demo reset.

The public link is a single database, shared by every visitor. A case left
open by one visitor stops the next from following the script. The reset
erases the cases and registrations and recreates the two fictional families,
as on first access.

It only exists in demo mode (see cartorio/relogio.py). A real system would
have no way to erase the audit trail: here it starts over, and the first
record of the new chain says the demo was reset.
"""
from django.core.exceptions import PermissionDenied
from django.core.management.color import no_style
from django.db import connection, transaction

from cartorio import relogio, trilha
from cartorio.auditoria import registrar
from cartorio.carga import criar_cadastros_demo, criar_perfis_demo
from cartorio.models import (
    Beneficiario,
    Caso,
    Confirmacao,
    Contestacao,
    DecisaoContestacao,
    DocumentoEnviado,
    Mensagem,
    Parecer,
    Pedido,
    PessoaConfianca,
    Posicao,
    ProvaDeVida,
    RegistroAuditoria,
    RegistroTransicao,
    RepresentanteDoPedido,
    RevisaoAnalista,
    Saida,
    VersaoCadastro,
)

# Tudo o que um visitante pode ter criado ou alterado. Os perfis fictícios ficam.
# Everything a visitor may have created or changed. The fictional profiles stay.
MODELOS_APAGADOS = (
    RegistroAuditoria,
    Saida,
    ProvaDeVida,
    RepresentanteDoPedido,
    DecisaoContestacao,
    Contestacao,
    Parecer,
    RevisaoAnalista,
    Confirmacao,
    DocumentoEnviado,
    Mensagem,
    RegistroTransicao,
    Pedido,
    Caso,
    PessoaConfianca,
    Beneficiario,
    VersaoCadastro,
    Posicao,
)


@transaction.atomic
def reiniciar(ator=None):
    """Apaga os dados da demonstração e recria as famílias fictícias. Devolve quantos perfis ficaram prontos.

    Erases the demo data and recreates the fictional families. Returns how many profiles are ready.
    """
    if not relogio.modo_demonstracao():
        raise PermissionDenied("O reinício só existe em modo de demonstração.")

    # Os registros não têm função de apagar (ver RegistroImutavel), então as
    # tabelas são esvaziadas pelo mesmo caminho do comando "flush" do Django.
    # O esvaziamento trava as tabelas: espera as operações em andamento
    # terminarem, e ninguém grava nelas até o reinício acabar.
    # Antes, as conferências pendentes do banco são feitas, porque ele não
    # esvazia uma tabela com conferência em espera.
    # Records have no delete function (see RegistroImutavel), so the tables are
    # emptied through the same path as Django's "flush" command. Emptying
    # locks the tables: it waits for ongoing operations to finish, and nobody
    # writes to them until the reset is done. Before that, the database's
    # pending checks are run, because it will not empty a table with a check
    # still waiting.
    connection.check_constraints()
    tabelas = [modelo._meta.db_table for modelo in MODELOS_APAGADOS]
    comandos = connection.ops.sql_flush(no_style(), tabelas, reset_sequences=True, allow_cascade=False)
    connection.ops.execute_sql_flush(comandos)

    registrar(trilha.REINICIAR_DEMONSTRACAO, ator=ator)
    total = criar_perfis_demo()
    criar_cadastros_demo()
    return total

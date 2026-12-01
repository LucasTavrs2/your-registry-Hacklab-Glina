"""Cadastro do representante de um pedido (RF14).

Dois casos pedem um representante que o cadastro do titular pode não trazer:

- recebimento indireto: a regra do país manda a posição ficar com um
  representante local (Brisa, item 5);
- beneficiário menor de idade indicado sem representante legal (item 7).

Nos dois, o motor devolve o pedido com a pendência "representante" e o pedido
fica em parecer. O cadastro do titular está congelado no caso, então o
representante é ligado ao pedido. Quem cadastra é o assessor: quem vai
receber não se indica sozinho. Com o registro gravado, o motor avalia de
novo, e é a decisão dele que tira o pedido de "Em parecer".

Registration of a request's representative (RF14).

Two cases call for a representative the holder's registration may lack:

- indirect receipt: the country's rule makes the position stay with a local
  representative (Brisa, item 5);
- an underage beneficiary named without a legal representative (item 7).

In both, the engine returns the request with the "representante" pending
item and the request stays at the opinion stage. The holder's registration
is frozen in the case, so the representative is attached to the request. The
advisor registers it: whoever is going to receive does not name themselves.
Once the record is stored, the engine evaluates again, and its decision is
what takes the request out of "Em parecer".
"""
from django.core.exceptions import PermissionDenied
from django.db import transaction

from cartorio import papeis, trilha
from cartorio.auditoria import registrar
from cartorio.mensagens import registrar_aviso_ao_representante
from cartorio.models import Caso, Pedido, RepresentanteDoPedido, Usuario
from cartorio.parecer import (
    NOMES_DO_REPRESENTANTE,
    _pendencias_de,
    aguarda_representante,
    emitir_parecer,
    tipo_do_representante,
    ultimo_parecer,
)
from cartorio.pedidos import CondicaoNaoAtendida


def pode_cadastrar(pedido, usuario):
    """Diz se a tela mostra o cadastro do representante para esta pessoa. A conferência que vale é a de cadastrar_representante().

    Tells whether the screen shows the representative registration to this
    person. The check that counts is the one in cadastrar_representante().
    """
    return papeis.pode(usuario.papel, trilha.CADASTRAR_REPRESENTANTE) and aguarda_representante(pedido)


def o_que_falta(pedido):
    """O tipo de representante que o parecer pede e a regra citada, ou None se não há essa pendência.

    Devolve um dicionário com "tipo" ("legal" ou "local"), "nome" e "regra".

    The kind of representative the opinion asks for and the cited rule, or None when there is no such pending item.

    Returns a dict with "tipo" ("legal" or "local"), "nome" and "regra".
    """
    if not aguarda_representante(pedido):
        return None
    parecer = ultimo_parecer(pedido)
    tipo = tipo_do_representante(parecer)
    pendencia = _pendencias_de(parecer, "representante")[0]
    return {"tipo": tipo, "nome": NOMES_DO_REPRESENTANTE.get(tipo, "representante"), "regra": pendencia["regra"]}


def representantes_disponiveis(pedido):
    """Perfis que podem ser cadastrados como representante neste pedido: papel de representante e conta ativa.

    Profiles that can be registered as representative on this request: representative role and active account.
    """
    return Usuario.objects.filter(papel=Usuario.Papel.REPRESENTANTE, is_active=True).order_by(
        "first_name", "last_name")


@transaction.atomic
def cadastrar_representante(pedido, assessor, representante):
    """Cadastra o representante do pedido e chama o motor de novo. Devolve o pedido atualizado.

    Só o assessor cadastra, só quando o último parecer tem a pendência de
    representante, e só um perfil com o papel de representante. Se o parecer
    novo não tiver outra pendência, o pedido sai de "Em parecer".

    Registers the request's representative and calls the engine again. Returns the updated request.

    Only the advisor registers, only when the latest opinion has the
    representative pending item, and only a profile with the representative
    role. If the new opinion has no other pending item, the request leaves
    "Em parecer".
    """
    if assessor is None or not papeis.pode(assessor.papel, trilha.CADASTRAR_REPRESENTANTE):
        raise PermissionDenied("Só o assessor cadastra o representante de um pedido.")

    Caso.objects.select_for_update(no_key=True).get(pk=pedido.caso_id)
    travado = Pedido.objects.select_for_update(no_key=True).get(pk=pedido.pk)

    falta = o_que_falta(travado)
    if falta is None:
        raise CondicaoNaoAtendida("Este pedido não tem representante pendente.")
    if representante is None or representante.papel != Usuario.Papel.REPRESENTANTE or not representante.is_active:
        raise CondicaoNaoAtendida("Escolha um perfil com o papel de representante.")

    RepresentanteDoPedido.objects.create(
        pedido=travado, representante=representante, regra=falta["regra"], cadastrado_por=assessor)
    # A trilha guarda o fato e quem cadastrou. O nome do representante fica no registro do pedido.
    # The trail keeps the fact and who registered it. The representative's name stays in the request's record.
    registrar(trilha.CADASTRAR_REPRESENTANTE, ator=assessor, pedido=travado,
              estado_anterior=travado.estado, estado_novo=travado.estado)
    registrar_aviso_ao_representante(travado, representante, falta["nome"])
    return emitir_parecer(travado)

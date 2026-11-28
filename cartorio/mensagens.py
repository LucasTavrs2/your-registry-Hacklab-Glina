"""Textos e registro das mensagens da caixa de saída simulada (RF2).

Nenhuma mensagem sai do sistema. Cada aviso é gravado e mostrado na tela de
quem o receberia, com a etiqueta SIMULADO.

O aviso não traz valores nem percentuais: quem recebe pode não saber do
investimento, e esses dados só aparecem depois da prova de identidade.

Texts and storage of the messages in the simulated outbox (RF2).

No message leaves the system. Each notice is stored and shown on the screen of
whoever would receive it, with the SIMULADO label.

The notice carries no amounts or percentages: the recipient may not know about
the investment, and that data only appears after the identity check.
"""
from cartorio.models import Mensagem

ASSUNTO_AVISO = "Aviso importante sobre um investimento ligado a você"

CORPO_AVISO = """Olá, {primeiro_nome}.

Recebemos a comunicação de que {titular} faleceu. Se for verdade, sentimos muito pela sua perda. Essa informação ainda vai ser confirmada por pessoas que {titular_primeiro_nome} indicou.

{titular_primeiro_nome} tinha um investimento nesta estrutura e deixou registrado que parte dele deve ir para {favorecido}. É possível que você não soubesse disso.

Você não precisa decidir nada agora. Para entender o que isso significa e ver os próximos passos, abra o link desta mensagem ou informe o código {codigo} na página "Recebi um aviso".

Nunca pedimos senha, transferência ou pagamento por mensagem.

Estrutura de investimento (fictícia)"""


def texto_do_aviso(pedido, destinatario):
    """Assunto e corpo do aviso de um pedido, para quem vai recebê-lo.

    Subject and body of the notice for one request, for whoever receives it.
    """
    beneficiario = pedido.beneficiario
    titular = pedido.caso.titular

    # Quando quem recebe é o representante, o texto diz por quem ele responde.
    # When the recipient is the representative, the text says whom they answer for.
    recebe_por_outro = destinatario is not None and destinatario.pk != beneficiario.usuario_id
    if recebe_por_outro:
        primeiro_nome = destinatario.first_name
        favorecido = f"{beneficiario.nome}, de quem você é representante legal"
    else:
        primeiro_nome = beneficiario.nome.split()[0]
        favorecido = "você"

    corpo = CORPO_AVISO.format(
        primeiro_nome=primeiro_nome,
        titular=titular.get_full_name(),
        titular_primeiro_nome=titular.first_name,
        favorecido=favorecido,
        codigo=pedido.caso.codigo,
    )
    return ASSUNTO_AVISO, corpo


def registrar_avisos(caso):
    """Grava um aviso para cada pedido do caso e devolve a lista de mensagens.

    O aviso vai para o representante legal, se houver, ou para o próprio
    beneficiário. Sem perfil de acesso, fica sem destinatário e o assessor
    faz o contato.

    Stores one notice per request of the case and returns the list of messages.

    The notice goes to the legal representative, if any, or to the beneficiary.
    With no access profile, it has no recipient and the advisor makes the contact.
    """
    mensagens = []
    for pedido in caso.pedidos.select_related("beneficiario", "caso__titular"):
        beneficiario = pedido.beneficiario
        destinatario = beneficiario.representante or beneficiario.usuario
        assunto, corpo = texto_do_aviso(pedido, destinatario)
        mensagens.append(Mensagem.objects.create(
            caso=caso,
            pedido=pedido,
            tipo=Mensagem.Tipo.AVISO_BENEFICIARIO,
            destinatario=destinatario,
            nome_destinatario=destinatario.get_full_name() if destinatario else beneficiario.nome,
            assunto=assunto,
            corpo=corpo,
        ))
    return mensagens

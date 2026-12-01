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


ASSUNTO_CONFIRMACAO = "Pedido de confirmação: precisamos da sua resposta"

CORPO_CONFIRMACAO = """Olá, {primeiro_nome}.

Recebemos a comunicação de que {titular} faleceu. {titular_primeiro_nome} indicou você como pessoa de confiança para dizer se essa informação é verdadeira.

Sua resposta protege a família contra comunicações falsas: nada é liberado sem a confirmação das pessoas que {titular_primeiro_nome} indicou.

Para responder, abra o link desta mensagem. Se você não sabe ou não pode confirmar, diga isso também. É uma resposta válida.

Nunca pedimos senha, transferência ou pagamento por mensagem.

Estrutura de investimento (fictícia)"""


def registrar_pedidos_de_confirmacao(caso):
    """Grava um pedido de confirmação para cada pessoa de confiança do caso (RF4).

    O texto não fala de valores nem de quem são os beneficiários.

    Stores one confirmation request for each trusted person of the case (RF4).

    The text says nothing about amounts or about who the beneficiaries are.
    """
    titular = caso.titular
    mensagens = []
    for indicada in caso.versao.pessoas_confianca.select_related("usuario"):
        pessoa = indicada.usuario
        corpo = CORPO_CONFIRMACAO.format(
            primeiro_nome=pessoa.first_name,
            titular=titular.get_full_name(),
            titular_primeiro_nome=titular.first_name,
        )
        mensagens.append(Mensagem.objects.create(
            caso=caso,
            tipo=Mensagem.Tipo.PEDIDO_CONFIRMACAO,
            destinatario=pessoa,
            nome_destinatario=pessoa.get_full_name(),
            assunto=ASSUNTO_CONFIRMACAO,
            corpo=corpo,
        ))
    return mensagens


ASSUNTO_CANCELAMENTO = "O caso foi cancelado e o pedido foi encerrado"

# O texto não diz por que o caso foi cancelado nem quem cancelou: o motivo
# pode trazer dado pessoal do titular ou de outra pessoa da família.
# The text does not say why the case was cancelled or who cancelled it: the
# reason may carry personal data of the holder or of another family member.
CORPO_CANCELAMENTO = """Olá, {primeiro_nome}.

Você recebeu antes um aviso sobre a comunicação do falecimento de {titular}. O caso {codigo}, aberto com essa comunicação, foi cancelado.

O pedido de {favorecido} foi encerrado, e nada foi liberado por ele. Você não precisa fazer mais nada.

Esta mensagem não informa o motivo do cancelamento. Se tiver dúvidas, procure o assessor da estrutura.

Nunca pedimos senha, transferência ou pagamento por mensagem.

Estrutura de investimento (fictícia)"""


def texto_do_cancelamento(pedido, destinatario):
    """Assunto e corpo do aviso de cancelamento de um pedido, para quem vai recebê-lo.

    Subject and body of the cancellation notice for one request, for whoever receives it.
    """
    beneficiario = pedido.beneficiario
    recebe_por_outro = destinatario is not None and destinatario.pk != beneficiario.usuario_id
    if recebe_por_outro:
        primeiro_nome = destinatario.first_name
        favorecido = f"{beneficiario.nome}, de quem você é representante legal,"
    else:
        primeiro_nome = beneficiario.nome.split()[0]
        favorecido = beneficiario.nome

    corpo = CORPO_CANCELAMENTO.format(
        primeiro_nome=primeiro_nome,
        titular=pedido.caso.titular.get_full_name(),
        codigo=pedido.caso.codigo,
        favorecido=favorecido,
    )
    return ASSUNTO_CANCELAMENTO, corpo


def registrar_avisos_de_cancelamento(caso, pedidos):
    """Grava um aviso de cancelamento para cada pedido encerrado pelo cancelamento (RF12).

    Só recebe o aviso quem tinha pedido em andamento. Pedido já executado ou
    encerrado antes não muda com o cancelamento, então não gera mensagem.

    Stores one cancellation notice for each request closed by the cancellation (RF12).

    Only those with an ongoing request get the notice. A request executed or
    closed before does not change with the cancellation, so it produces no message.
    """
    mensagens = []
    for pedido in pedidos:
        beneficiario = pedido.beneficiario
        destinatario = beneficiario.representante or beneficiario.usuario
        assunto, corpo = texto_do_cancelamento(pedido, destinatario)
        mensagens.append(Mensagem.objects.create(
            caso=caso,
            pedido=pedido,
            tipo=Mensagem.Tipo.CASO_CANCELADO,
            destinatario=destinatario,
            nome_destinatario=destinatario.get_full_name() if destinatario else beneficiario.nome,
            assunto=assunto,
            corpo=corpo,
        ))
    return mensagens


ASSUNTO_REPRESENTANTE = "Você foi cadastrado como representante em um pedido"

CORPO_REPRESENTANTE = """Olá, {primeiro_nome}.

O assessor da estrutura cadastrou você como {tipo} de {beneficiario} no caso {codigo}, aberto com a comunicação do falecimento de {titular}.

A partir de agora você responde por esse pedido junto com a estrutura. Para ver o andamento e os próximos passos, abra o link desta mensagem ou informe o código {codigo} na página "Recebi um aviso".

Nunca pedimos senha, transferência ou pagamento por mensagem.

Estrutura de investimento (fictícia)"""


def registrar_aviso_ao_representante(pedido, representante, tipo):
    """Grava o aviso para o representante que acaba de ser cadastrado em um pedido (RF14).

    tipo é o texto "representante legal" ou "representante local". O aviso não
    traz valores nem percentuais, como os outros.

    Stores the notice for the representative just registered on a request (RF14).

    tipo is the text "representante legal" or "representante local". The
    notice carries no amounts or percentages, like the others.
    """
    corpo = CORPO_REPRESENTANTE.format(
        primeiro_nome=representante.first_name,
        tipo=tipo,
        beneficiario=pedido.beneficiario.nome,
        codigo=pedido.caso.codigo,
        titular=pedido.caso.titular.get_full_name(),
    )
    return Mensagem.objects.create(
        caso=pedido.caso,
        pedido=pedido,
        tipo=Mensagem.Tipo.AVISO_REPRESENTANTE,
        destinatario=representante,
        nome_destinatario=representante.get_full_name(),
        assunto=ASSUNTO_REPRESENTANTE,
        corpo=corpo,
    )

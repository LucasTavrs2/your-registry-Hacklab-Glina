"""Hash encadeado da trilha de auditoria (RF6).

Este arquivo é só a conta: não usa banco, tela nem relógio. Cada registro da
trilha guarda o hash do registro anterior e o próprio hash, calculado sobre o
conteúdo do registro. Mudar qualquer campo de um registro antigo muda o hash
dele, e o elo com o registro seguinte deixa de fechar.

Quem grava e lê os registros no banco é cartorio/auditoria.py.

Chained hash of the audit trail (RF6).

This file is only the calculation: it uses no database, screen or clock. Each
trail record keeps the hash of the previous record and its own hash, computed
over the record's content. Changing any field of an old record changes its
hash, and the link to the next record no longer closes.

cartorio/auditoria.py writes and reads the records in the database.
"""
import hashlib
import json
from collections import namedtuple
from datetime import timezone

# Hash "anterior" do primeiro registro: 64 zeros.
# "Previous" hash of the first record: 64 zeros.
GENESE = "0" * 64

# Papel gravado quando quem age é o sistema, e não uma pessoa.
# Role stored when the system is acting, not a person.
SISTEMA = "sistema"

# --- Eventos que não são transição / Events that are not transitions ---------

# As 14 ações de cartorio/estados.py entram na trilha com o próprio código.
# Estes são os outros acontecimentos que também ficam registrados.
# The 14 actions in cartorio/estados.py go into the trail under their own code.
# These are the other events that are recorded as well.
ENVIAR_DOCUMENTO = "enviar_documento"
RESPONDER_CONFIRMACAO = "responder_confirmacao"
EMITIR_PARECER = "emitir_parecer"
ALTERAR_CADASTRO = "alterar_cadastro"
# Tentativa de abrir uma tela ou fazer uma ação sem permissão (ver cartorio/permissoes.py).
# Attempt to open a screen or perform an action without permission (see cartorio/permissoes.py).
ACESSO_NEGADO = "acesso_negado"
# Liquidação simulada da saída escolhida: diz o que foi executado (ver cartorio/saidas.py).
# Simulated settlement of the chosen exit: it says what was executed (see cartorio/saidas.py).
LIQUIDAR_SAIDA = "liquidar_saida"
# Prova de vida simulada do titular, feita antes de ele cancelar o próprio caso (ver cartorio/cancelamento.py).
# The holder's simulated proof of life, done before they cancel their own case (see cartorio/cancelamento.py).
PROVA_DE_VIDA = "prova_de_vida"
# Cadastro do representante de um pedido, quando a regra exige um e o cadastro do titular não traz (ver cartorio/representantes.py).
# Registration of a request's representative, when the rule requires one and the holder's registration has none (see cartorio/representantes.py).
CADASTRAR_REPRESENTANTE = "cadastrar_representante"
# Os dois eventos abaixo só existem em modo de demonstração (ver cartorio/relogio.py).
# The two events below only exist in demo mode (see cartorio/relogio.py).
ADIANTAR_RELOGIO = "adiantar_relogio"
REINICIAR_DEMONSTRACAO = "reiniciar_demonstracao"

EVENTOS = [
    (ENVIAR_DOCUMENTO, "Enviar documento"),
    (RESPONDER_CONFIRMACAO, "Responder ao pedido de confirmação"),
    (EMITIR_PARECER, "Emitir parecer"),
    (ALTERAR_CADASTRO, "Alterar o cadastro de beneficiários"),
    (ACESSO_NEGADO, "Acesso negado"),
    (LIQUIDAR_SAIDA, "Liquidar a saída (simulado)"),
    (PROVA_DE_VIDA, "Fazer a prova de vida (simulada)"),
    (CADASTRAR_REPRESENTANTE, "Cadastrar o representante do pedido"),
    (ADIANTAR_RELOGIO, "Adiantar o relógio de teste (simulado)"),
    (REINICIAR_DEMONSTRACAO, "Reiniciar a demonstração"),
]

# --- Dados extras / Extra data -----------------------------------------------

# Únicas chaves aceitas no campo "dados" de um registro. A trilha não tem
# campo de texto livre: assim, senha, código de sessão e número de documento
# pessoal não têm onde entrar.
# The only keys accepted in a record's "dados" field. The trail has no
# free-text field: so a password, a session token or a personal document
# number has nowhere to go.
CHAVES_PERMITIDAS = frozenset({
    "linha",            # número da linha na tabela de transições / row number in the transition table
    "documento",        # tipo do documento simulado / type of the simulated document
    "confirma",         # resposta da pessoa de confiança / the trusted person's answer
    "parecer",          # número do parecer no pedido / opinion number within the request
    "decisao",          # decisão do motor de regras / decision of the rules engine
    "versao_cadastro",  # número da versão do cadastro / registration version number
    "rota",             # nome da tela ou ação tentada sem permissão / name of the screen or action attempted without permission
    "dias",             # dias adiantados no relógio de teste / days moved on the test clock
    "saida",            # saída executada: portabilidade ou resgate / exit executed: portability or redemption
})

# Um valor de texto é sempre um código curto, como "atestado_obito".
# A text value is always a short code, such as "atestado_obito".
TAMANHO_MAXIMO_DO_TEXTO = 40


def conferir_dados(dados):
    """Devolve os dados extras, ou levanta ValueError se algo ali não pode ir para a trilha.

    Returns the extra data, or raises ValueError if something in it cannot go into the trail.
    """
    for chave, valor in dados.items():
        if chave not in CHAVES_PERMITIDAS:
            raise ValueError(f"A trilha de auditoria não aceita o dado '{chave}'.")
        if isinstance(valor, bool) or valor is None:
            continue
        if isinstance(valor, int):
            continue
        if isinstance(valor, str) and len(valor) <= TAMANHO_MAXIMO_DO_TEXTO:
            continue
        raise ValueError(f"O dado '{chave}' da trilha precisa ser um número, sim/não ou um código curto.")
    return dict(dados)


# --- Hash --------------------------------------------------------------------

def formatar_instante(instante):
    """Instante em texto, sempre em UTC e com microssegundos, como 2026-11-28T23:12:05.123456Z.

    O texto precisa sair igual na hora de gravar e na hora de conferir, em
    qualquer fuso em que o servidor esteja.

    Instant as text, always in UTC and with microseconds, such as 2026-11-28T23:12:05.123456Z.

    The text must come out the same when writing and when checking, whatever
    time zone the server is in.
    """
    if instante.tzinfo is not None:
        instante = instante.astimezone(timezone.utc)
    return instante.strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def montar_conteudo(sequencia, instante, caso, pedido, ator, papel, acao,
                    estado_anterior, estado_novo, versao_regra, dados):
    """Conteúdo de um registro, no formato que entra no hash.

    caso, pedido e ator são os números de identificação (ou None). Nenhum
    nome de pessoa entra aqui.

    Content of a record, in the format that goes into the hash.

    caso, pedido and ator are the identification numbers (or None). No
    person's name goes in here.
    """
    return {
        "sequencia": sequencia,
        "instante": formatar_instante(instante),
        "caso": caso,
        "pedido": pedido,
        "ator": ator,
        "papel": papel,
        "acao": acao,
        "estado_anterior": estado_anterior,
        "estado_novo": estado_novo,
        "versao_regra": versao_regra,
        "dados": dados,
    }


def serializar(conteudo):
    """Texto único para um conteúdo: chaves em ordem e sem espaços.

    Dois conteúdos iguais dão sempre o mesmo texto, e por isso o mesmo hash.

    A single text for a content: keys in order and no spaces.

    Two equal contents always give the same text, and therefore the same hash.
    """
    return json.dumps(conteudo, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def calcular_hash(hash_anterior, conteudo):
    """SHA-256 do hash anterior seguido do conteúdo do registro.

    SHA-256 of the previous hash followed by the record's content.
    """
    texto = hash_anterior + "\n" + serializar(conteudo)
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


# --- Verificação / Verification ----------------------------------------------

# sequencia é o número do registro com problema, ou None quando o problema não é de um registro só.
# sequencia is the number of the record with the problem, or None when the problem is not about a single record.
Problema = namedtuple("Problema", "sequencia texto")


def verificar_cadeia(registros):
    """Percorre a cadeia do primeiro ao último registro e devolve a lista de problemas.

    registros: em ordem de sequência, cada um com "sequencia", "hash_anterior",
    "hash" e "conteudo" (ver montar_conteudo). Lista vazia significa cadeia íntegra.

    Aponta três coisas: conteúdo alterado depois de gravado, elo que não
    fecha com o registro anterior e registro que sumiu do meio ou do começo.

    Walks the chain from the first to the last record and returns the list of problems.

    registros: in sequence order, each with "sequencia", "hash_anterior",
    "hash" and "conteudo" (see montar_conteudo). An empty list means an intact chain.

    It points out three things: content changed after being written, a link
    that does not close with the previous record, and a record missing from
    the middle or the beginning.
    """
    problemas = []
    sequencia_esperada = 1
    hash_esperado = GENESE

    for registro in registros:
        sequencia = registro["sequencia"]

        if sequencia != sequencia_esperada:
            problemas.append(Problema(
                sequencia,
                f"Faltam registros: depois do {sequencia_esperada - 1} deveria vir o "
                f"{sequencia_esperada}, e veio o {sequencia}."))
        elif registro["hash_anterior"] != hash_esperado:
            # Com um registro faltando não há como conferir o elo, e o aviso acima já basta.
            # With a record missing the link cannot be checked, and the notice above is enough.
            problemas.append(Problema(
                sequencia,
                "O elo não fecha: o registro não guarda o hash do registro anterior."))

        if calcular_hash(registro["hash_anterior"], registro["conteudo"]) != registro["hash"]:
            problemas.append(Problema(
                sequencia,
                "O conteúdo foi alterado depois de gravado: o hash não confere."))

        sequencia_esperada = sequencia + 1
        hash_esperado = registro["hash"]

    return problemas

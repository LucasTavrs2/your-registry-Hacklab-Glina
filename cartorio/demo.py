"""Perfis fictícios de demonstração (ver docs/familias.md).

O avaliador entra com qualquer um deles pela página inicial, sem criar conta.
Todas as pessoas são inventadas.

Fictional demo profiles (see docs/familias.md).

The evaluator signs in as any of them from the home page, with no account
creation. Every person here is made up.
"""

GRUPO_DUARTE = "Família Duarte (Alvor)"
GRUPO_MENDES = "Família Mendes (Brisa, Alvor e Costa Nova)"
GRUPO_ESTRUTURA = "Estrutura de investimento"

# Ordem em que os grupos aparecem na página inicial.
# Order in which the groups are shown on the home page.
GRUPOS = [GRUPO_DUARTE, GRUPO_MENDES, GRUPO_ESTRUTURA]

# Os sete papéis, na ordem da tela de entrada, com o que cada um faz no cartório.
# The seven roles, in the order of the entry screen, with what each one does in the registry.
PAPEIS_DEMO = [
    ("titular", "Dono das cotas. Indica os beneficiários, os percentuais e as pessoas de confiança."),
    ("beneficiario", "Recebe o aviso, prova quem é, envia os documentos e acompanha o próprio pedido."),
    ("representante", "Age em nome de um beneficiário menor de idade, ou recebe por quem mora em país de recebimento indireto."),
    ("pessoa_confianca", "Confirma ou não o falecimento. O titular indica três, e pelo menos duas precisam confirmar."),
    ("assessor", "Comunica o falecimento e acompanha todos os casos."),
    ("analista", "Revisa os pedidos quando a regra do país exige."),
    ("auditor", "Consulta os casos e o histórico, sem alterar nada."),
]

PERFIS_DEMO = [
    # Família 1: tudo em Alvor.
    # Family 1: everyone in Alvor.
    {"username": "helena", "first_name": "Helena", "last_name": "Duarte", "papel": "titular",
     "grupo": GRUPO_DUARTE, "descricao": "Titular das cotas. Indica os filhos como beneficiários."},
    {"username": "marina", "first_name": "Marina", "last_name": "Duarte", "papel": "beneficiario",
     "grupo": GRUPO_DUARTE, "descricao": "Filha, 34 anos, 60%. Não sabia do investimento."},
    {"username": "bruno", "first_name": "Bruno", "last_name": "Duarte", "papel": "representante",
     "grupo": GRUPO_DUARTE, "descricao": "Tio e representante legal do Caio, de 15 anos, que tem 40%."},
    {"username": "otavio", "first_name": "Otávio", "last_name": "Reis", "papel": "pessoa_confianca",
     "grupo": GRUPO_DUARTE, "descricao": "Pessoa de confiança indicada pela Helena."},
    {"username": "livia", "first_name": "Lívia", "last_name": "Duarte", "papel": "pessoa_confianca",
     "grupo": GRUPO_DUARTE, "descricao": "Pessoa de confiança indicada pela Helena."},
    {"username": "sergio", "first_name": "Sérgio", "last_name": "Pires", "papel": "pessoa_confianca",
     "grupo": GRUPO_DUARTE, "descricao": "Pessoa de confiança indicada pela Helena."},

    # Família 2: beneficiários em três países.
    # Family 2: beneficiaries in three countries.
    {"username": "alvaro", "first_name": "Álvaro", "last_name": "Mendes", "papel": "titular",
     "grupo": GRUPO_MENDES, "descricao": "Titular das cotas. Tem beneficiários em três países."},
    {"username": "clara", "first_name": "Clara", "last_name": "Mendes", "papel": "beneficiario",
     "grupo": GRUPO_MENDES, "descricao": "Esposa, 58 anos, 50%. Mora em Brisa."},
    {"username": "tiago", "first_name": "Tiago", "last_name": "Mendes", "papel": "beneficiario",
     "grupo": GRUPO_MENDES, "descricao": "Filho do primeiro casamento, 29 anos, 30%. Mora em Alvor."},
    {"username": "sofia", "first_name": "Sofia", "last_name": "Mendes", "papel": "beneficiario",
     "grupo": GRUPO_MENDES, "descricao": "Neta, 25 anos, 20%. Mora em Costa Nova."},
    {"username": "ivo", "first_name": "Ivo", "last_name": "Braga", "papel": "pessoa_confianca",
     "grupo": GRUPO_MENDES, "descricao": "Pessoa de confiança indicada pelo Álvaro."},
    {"username": "nadia", "first_name": "Nádia", "last_name": "Sales", "papel": "pessoa_confianca",
     "grupo": GRUPO_MENDES, "descricao": "Pessoa de confiança indicada pelo Álvaro."},
    {"username": "raul", "first_name": "Raul", "last_name": "Mendes", "papel": "pessoa_confianca",
     "grupo": GRUPO_MENDES, "descricao": "Pessoa de confiança indicada pelo Álvaro."},
    # Brisa exige recebimento indireto: o assessor cadastra a Estela no pedido da Clara (RF14).
    # Brisa requires indirect receipt: the advisor registers Estela on Clara's request (RF14).
    {"username": "estela", "first_name": "Estela", "last_name": "Rocha", "papel": "representante",
     "grupo": GRUPO_MENDES, "descricao": "Representante local em Brisa. Pode receber em nome da Clara."},

    # Equipe da estrutura de investimento.
    # Staff of the investment structure.
    {"username": "renato", "first_name": "Renato", "last_name": "Lima", "papel": "assessor",
     "grupo": GRUPO_ESTRUTURA, "descricao": "Assessor. Comunica o evento e acompanha os casos."},
    {"username": "julia", "first_name": "Júlia", "last_name": "Prado", "papel": "analista",
     "grupo": GRUPO_ESTRUTURA, "descricao": "Analista de compliance. Revisa pareceres e contestações."},
    {"username": "marcos", "first_name": "Marcos", "last_name": "Vidal", "papel": "auditor",
     "grupo": GRUPO_ESTRUTURA, "descricao": "Auditor. Lê a trilha de auditoria completa."},
]


def grupo_do_perfil(username):
    """Família ou equipe de um perfil de demonstração, ou texto vazio se não for um deles.

    Family or staff group of a demo profile, or an empty string if it is not one of them.
    """
    for perfil in PERFIS_DEMO:
        if perfil["username"] == username:
            return perfil["grupo"]
    return ""

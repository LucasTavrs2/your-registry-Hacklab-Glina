# Arquitetura

Como o Your Registry é organizado por dentro: as partes, o caminho de uma
ação, os estados de um pedido, os dados guardados e a publicação. Os
diagramas são texto, em Mermaid, e o GitHub desenha cada um ao abrir esta
página. As pessoas, os países e as regras são fictícios.

As telas estão em [telas.md](telas.md) e a jornada das pessoas em
[jornada.md](jornada.md).

## As partes

O sistema tem três partes, e cada uma conhece só a de baixo:

- **Telas** (Django): recebem o clique, conferem quem entrou e mostram a resposta.
- **Núcleo** (`cartorio/`): guarda os casos e decide se uma ação pode acontecer agora.
- **Motor de regras** (`motor/`): Python puro. Recebe um caso e devolve um parecer. Não usa Django, não acessa o banco e não lê o relógio.

As regras de cada país ficam fora do código, em um arquivo por país na pasta
`regras/`. Um país novo entra só com o arquivo dele (ver [regras.md](../regras.md)).

```mermaid
flowchart TB
    pessoa(["Pessoa no navegador"])

    subgraph telasFaixa ["Telas: Django"]
        rotas["Endereços e telas<br/>cartorio/urls.py, views.py e templates/"]
        entrada["Conferência de papel na entrada<br/>cartorio/permissoes.py"]
    end

    subgraph nucleoFaixa ["Núcleo: cartorio/"]
        operacoes["Operações<br/>cadastro, verificacao, confirmacoes, parecer,<br/>contestacao, saidas, cancelamento, representantes"]
        andamento["Andamento do pedido<br/>pedidos.py: o único lugar que muda o estado"]
        tabelas["Tabelas de decisão, sem banco<br/>estados.py e papeis.py"]
        trilhaNo["Trilha de auditoria<br/>auditoria.py: o único lugar que grava a trilha"]
        mensagensNo["Caixa de saída simulada<br/>mensagens.py"]
    end

    subgraph motorFaixa ["Motor de regras: motor/, Python puro"]
        avaliacao["Parecer<br/>avaliacao.py"]
        conflito["Conflito entre países<br/>conflito.py"]
        saidaNo["Conta das saídas<br/>saida.py"]
        leitura["Leitura das regras<br/>regras.py"]
    end

    arquivos[("regras/<br/>ALV.yaml, BRI.yaml, CNV.yaml")]
    banco[("PostgreSQL")]

    pessoa --> rotas
    rotas --> entrada
    entrada --> operacoes
    operacoes --> andamento
    andamento --> tabelas
    andamento --> trilhaNo
    andamento --> mensagensNo
    operacoes -->|"pede o parecer"| avaliacao
    operacoes -->|"pede a conta da saída"| saidaNo
    avaliacao --> conflito
    avaliacao --> leitura
    saidaNo --> leitura
    leitura --> arquivos
    andamento --> banco
    trilhaNo --> banco
    mensagensNo --> banco

    classDef tela fill:#C2E5FF,stroke:#3DADFF,color:#1E1E1E
    classDef nucleo fill:#D9D9D9,stroke:#8C8C8C,color:#1E1E1E
    classDef regra fill:#FFECBD,stroke:#E8A302,color:#1E1E1E
    classDef dado fill:#FFFFFF,stroke:#8C8C8C,color:#1E1E1E
    class rotas,entrada tela
    class operacoes,andamento,tabelas,trilhaNo,mensagensNo nucleo
    class avaliacao,conflito,saidaNo,leitura,arquivos regra
    class banco,pessoa dado
    style telasFaixa fill:#F5F5F5,stroke:#B3B3B3,color:#1E1E1E
    style nucleoFaixa fill:#F5F5F5,stroke:#B3B3B3,color:#1E1E1E
    style motorFaixa fill:#F5F5F5,stroke:#B3B3B3,color:#1E1E1E
```

| Pasta | O que tem |
| --- | --- |
| `motor/` | O motor de regras. Só depende da biblioteca que lê YAML. |
| `regras/` | Um arquivo por país: Alvor, Brisa e Costa Nova. |
| `casos/` | Casos de teste do motor: o caso que entra e o parecer esperado. |
| `cartorio/` | O núcleo e as telas. |
| `config/` | Configuração do Django, lida de variáveis de ambiente. |
| `tests/` | Os testes. Os do motor e das tabelas de decisão rodam sem banco. |
| `docs/` | A documentação. |

## O caminho de uma ação

O exemplo é a Marina escolhendo o resgate. Toda ação que grava segue o mesmo
caminho: trava o caso e o pedido, confere, grava, registra na trilha e só
então confirma tudo de uma vez. Se qualquer conferência falha, nada é gravado.

```mermaid
sequenceDiagram
    autonumber
    actor marina as Marina
    participant tela as Tela (views.py)
    participant operacao as Operação (saidas.py)
    participant andamento as Andamento (pedidos.py)
    participant motor as Motor de regras
    participant trilha as Trilha (auditoria.py)
    participant banco as PostgreSQL

    marina->>tela: Escolhe o resgate e confirma
    tela->>operacao: escolher_saida(pedido, Marina, resgate)
    operacao->>banco: Abre a operação e trava o caso e o pedido
    operacao->>andamento: A ação pode acontecer agora?
    Note over andamento: Confere, nesta ordem: a tabela de estados,<br/>o papel e o vínculo de quem age,<br/>a separação de funções e as condições
    andamento-->>operacao: Pode
    operacao->>motor: Conta do resgate, com a regra do país
    motor-->>operacao: Valor bruto, penalidade e valor líquido
    operacao->>banco: Grava a saída escolhida, com a conta
    operacao->>andamento: Executa a transição 13
    andamento->>trilha: Registra a transição
    trilha->>banco: Trava a trilha e grava o registro com o hash do anterior
    andamento->>banco: Muda o estado para Executado
    operacao->>banco: Confirma a operação inteira
    tela-->>marina: Mostra o pedido executado
```

A ordem das travas é sempre a mesma: o caso, depois os pedidos e, por último,
a trilha. Os testes de concorrência e o que eles encontraram estão em
[estados.md](../estados.md#duas-ações-ao-mesmo-tempo).

## Os estados de um pedido

Cada beneficiário tem o próprio pedido, e é o pedido que muda de estado. O
desenho abaixo é a mesma tabela de `cartorio/estados.py`, explicada linha por
linha em [estados.md](../estados.md). O número em cada seta é o da transição.

```mermaid
stateDiagram-v2
    direction TB
    state "Evento comunicado" as comunicado
    state "Em verificação" as verificacao
    state "Aguardando confirmações" as confirmacoes
    state "Em parecer" as parecer
    state "Prazo de contestação" as prazo
    state "Revisão humana" as revisao
    state "Aguardando escolha" as escolha
    state "Executado" as executado
    state "Encerrado" as encerrado

    [*] --> comunicado: 1. Assessor ou beneficiário comunica o evento
    comunicado --> verificacao: 2. Responsável começa a prova de identidade
    verificacao --> confirmacoes: 3. Responsável conclui o envio de documentos
    confirmacoes --> parecer: 4. Pessoas de confiança confirmam o evento
    parecer --> verificacao: 5. Parecer pede documentos
    parecer --> parecer: 6. Analista registra a revisão
    parecer --> prazo: 7. Parecer aprova
    parecer --> encerrado: 8. Parecer nega
    prazo --> revisao: 9. Outro beneficiário ou o assessor contesta
    prazo --> escolha: 10. Prazo vence
    revisao --> escolha: 11. Analista rejeita a contestação
    revisao --> encerrado: 12. Analista aceita a contestação
    escolha --> executado: 13. Responsável escolhe portabilidade ou resgate
    executado --> [*]
    encerrado --> [*]
```

A transição 14 não cabe em uma seta só: de qualquer estado em andamento, o
pedido vai para Encerrado quando o caso é cancelado pelo titular, depois da
prova de vida, ou pela analista. Um pedido já executado ou encerrado não muda.

## Os dados

O cadastro do titular é guardado em versões. O caso aponta para a versão que
valia no dia da comunicação, e por isso uma alteração posterior do cadastro
não muda um caso aberto. Quase tudo é só de acréscimo: versões, respostas,
documentos, pareceres, contestações, saídas e registros da trilha nunca são
editados nem apagados. Dos registros de um caso, só o caso e o pedido mudam, e
cada mudança deles deixa um registro.

```mermaid
erDiagram
    USUARIO ||--o| POSICAO : "tem, se for titular"
    USUARIO ||--o{ VERSAO_CADASTRO : "titular de"
    VERSAO_CADASTRO ||--|{ BENEFICIARIO : "indica"
    VERSAO_CADASTRO ||--|{ PESSOA_CONFIANCA : "indica"
    VERSAO_CADASTRO ||--o{ CASO : "vale no dia da comunicação"
    USUARIO ||--o{ CASO : "titular de"
    CASO ||--|{ PEDIDO : "um por beneficiário"
    BENEFICIARIO ||--o{ PEDIDO : "é o dono de"
    CASO ||--o{ CONFIRMACAO : "recebe"
    CASO ||--o| PROVA_DE_VIDA : "pode ter"
    CASO ||--o{ MENSAGEM : "gera"
    PEDIDO ||--o{ DOCUMENTO_ENVIADO : "recebe"
    PEDIDO ||--o{ PARECER : "recebe"
    PEDIDO ||--o{ REVISAO_ANALISTA : "recebe"
    PEDIDO ||--o| REPRESENTANTE_DO_PEDIDO : "pode ter"
    PEDIDO ||--o| CONTESTACAO : "pode ter"
    CONTESTACAO ||--o| DECISAO_CONTESTACAO : "recebe"
    PEDIDO ||--o| SAIDA : "termina em"
    PEDIDO ||--|{ REGISTRO_TRANSICAO : "histórico"
    CASO ||--o{ REGISTRO_AUDITORIA : "trilha"
    PEDIDO ||--o{ REGISTRO_AUDITORIA : "trilha"
```

Os nomes são os de `cartorio/models.py`. As ligações de cada registro com a
pessoa que o criou (quem enviou, quem respondeu, quem decidiu) ficaram fora do
desenho para ele continuar legível.

## Publicação e verificações

O sistema publicado roda no Render, com um banco PostgreSQL do próprio
Render. O endereço do banco e a chave do Django chegam por variáveis de
ambiente e não estão no repositório. Os arquivos estáticos são entregues pelo
próprio Django, com o WhiteNoise.

```mermaid
flowchart LR
    codigo["Repositório no GitHub<br/>branch main"]

    subgraph verificacoesFaixa ["Verificações automáticas: GitHub Actions"]
        testes["Testes<br/>pytest com PostgreSQL 18"]
        seguranca["Segurança<br/>pip-audit, Bandit e a conferência<br/>de produção do Django"]
    end

    subgraph renderFaixa ["Render"]
        servico["Serviço web<br/>Django e WhiteNoise"]
        bancoRender[("PostgreSQL")]
    end

    visitante(["Navegador, por HTTPS"])

    codigo --> testes
    codigo --> seguranca
    codigo -->|"publica a main"| servico
    servico --> bancoRender
    visitante --> servico

    classDef tela fill:#C2E5FF,stroke:#3DADFF,color:#1E1E1E
    classDef nucleo fill:#D9D9D9,stroke:#8C8C8C,color:#1E1E1E
    classDef dado fill:#FFFFFF,stroke:#8C8C8C,color:#1E1E1E
    class servico tela
    class testes,seguranca,codigo nucleo
    class bancoRender,visitante dado
    style verificacoesFaixa fill:#F5F5F5,stroke:#B3B3B3,color:#1E1E1E
    style renderFaixa fill:#F5F5F5,stroke:#B3B3B3,color:#1E1E1E
```

As verificações rodam a cada push e a cada pull request, e estão descritas em
[seguranca.md](../seguranca.md).

## Onde cada garantia mora

| Garantia | No código | Nos testes | Explicação |
| --- | --- | --- | --- |
| Só acontece a transição que a tabela prevê | `cartorio/estados.py` e `cartorio/pedidos.py` | `tests/test_estados.py` e `tests/test_pedidos.py` | [estados.md](../estados.md) |
| Cada ação tem papel e vínculo certos, e uma recusa fica registrada | `cartorio/papeis.py` e `cartorio/permissoes.py` | `tests/test_papeis.py` e `tests/test_permissoes.py` | [permissoes.md](../permissoes.md) |
| A trilha é encadeada por hash e acusa alteração | `cartorio/trilha.py` e `cartorio/auditoria.py` | `tests/test_trilha.py` e `tests/test_auditoria.py` | [auditoria.md](../auditoria.md) |
| A regra de cada país fica fora do código | `regras/` e `motor/` | `tests/test_casos.py`, `tests/test_regra_nova.py` e `tests/test_pais_novo.py` | [regras.md](../regras.md) |
| Entre dois países vale a exigência mais restritiva | `motor/conflito.py` | `tests/test_conflito.py` | [regras.md](../regras.md) |
| Duas ações ao mesmo tempo não deixam o caso em um estado que a tabela não prevê | `select_for_update(no_key=True)` em `cartorio/` | `tests/test_concorrencia.py` e `tests/test_travas.py` | [estados.md](../estados.md#duas-ações-ao-mesmo-tempo) |
| Registro guardado não é editado nem apagado | `RegistroImutavel`, em `cartorio/models.py` | `tests/test_cadastro.py` e `tests/test_auditoria.py` | [auditoria.md](../auditoria.md) |

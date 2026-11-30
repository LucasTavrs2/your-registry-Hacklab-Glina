# Jornada do aviso à escolha final

Este mapa mostra o caminho de cada pessoa no Your Registry, do aviso do
falecimento até a escolha do que fazer com a parte que cabe a cada
beneficiário. As pessoas, os países e as regras são fictícios.

O arquivo é editável: os dois diagramas abaixo são texto, em Mermaid, e o
GitHub desenha os dois ao abrir esta página. Depois de mudar o texto, gere as
imagens de novo com:

```
npx @mermaid-js/mermaid-cli -i docs/design/jornada.md -o docs/design/jornada.png -b white
```

O comando cria `jornada-1.png` (a jornada) e `jornada-2.png` (os dois países).

## Quem aparece

- **Titular:** indica os beneficiários, os percentuais e três pessoas de confiança.
- **Assessor:** comunica o falecimento e acompanha os casos.
- **Beneficiário ou representante legal:** recebe o aviso, prova quem é, envia os documentos e escolhe a saída.
- **Pessoas de confiança:** confirmam ou não o falecimento, cada uma em separado.
- **Estrutura de investimento:** o sistema, o motor de regras e o analista.

## Como ler as cores e as formas

- **Azul, com cantos arredondados:** decisão de uma pessoa.
- **Cinza, retângulo:** automático, o sistema faz sozinho.
- **Amarelo, hexágono:** depende da regra do país. A linha pontilhada mostra o passo que a regra define.
- **Rosa:** o momento em que alguém descobre que é beneficiário. Essa pessoa pode nunca ter ouvido falar do investimento, e por isso o aviso não pede nada e a página "Recebi um aviso" explica o que está acontecendo antes de qualquer pedido.

## A jornada

```mermaid
flowchart TB
    subgraph titularFaixa ["Titular"]
        indica("Indica beneficiários, percentuais e três pessoas de confiança")
    end

    subgraph assessorFaixa ["Assessor"]
        comunica("Comunica o falecimento")
    end

    subgraph beneficiarioFaixa ["Beneficiário ou representante legal"]
        recebeAviso("Recebe um aviso sem saber que era beneficiário")
        entende("Informa o código e lê o que está acontecendo")
        provaIdentidade("Prova a identidade")
        enviaDocumentos("Envia os documentos")
        leParecer("Lê o parecer, com a regra citada")
        escolheSaida("Escolhe portabilidade ou resgate")
    end

    subgraph confiancaFaixa ["Pessoas de confiança"]
        recebePedido("Recebem o pedido de confirmação")
        respondem("Confirmam ou não, em separado")
    end

    subgraph estruturaFaixa ["Estrutura de investimento: sistema, motor de regras e analista"]
        abreCaso["Abre o caso com a versão vigente do cadastro"]
        registraAvisos["Registra os avisos e os pedidos de confirmação"]
        contaConfirmacoes["Conta as confirmações"]
        emiteParecer["Motor de regras emite o parecer"]
        revisa("Analista revisa o pedido")
        contaPrazo["Conta o prazo de contestação"]
        julga("Analista julga a contestação")
        executa["Executa a saída escolhida"]
    end

    subgraph regrasFaixa ["Regras do país"]
        regraDocumentos{{"Quais documentos"}}
        regraConfirmacoes{{"Quantas confirmações"}}
        regraRevisao{{"Se exige revisão de analista"}}
        regraPrazo{{"Quantos dias de prazo"}}
        regraRecebimento{{"Recebimento direto ou por representante"}}
        regraSaidas{{"Saídas permitidas e penalidade"}}
    end

    subgraph legenda ["Legenda"]
        legHumano("Decisão de uma pessoa")
        legAuto["Automático: o sistema faz sozinho"]
        legLei{{"Depende da regra do país"}}
        legDestaque("Quem não sabia que era beneficiário")
    end

    encerrado(["Pedido encerrado"])
    executado(["Pedido executado"])

    indica -.->|"Tempo depois"| comunica
    comunica --> abreCaso
    abreCaso --> registraAvisos
    registraAvisos --> recebeAviso
    registraAvisos --> recebePedido
    recebeAviso --> entende
    entende --> provaIdentidade
    provaIdentidade --> enviaDocumentos
    enviaDocumentos --> contaConfirmacoes
    recebePedido --> respondem
    respondem --> contaConfirmacoes
    contaConfirmacoes --> emiteParecer
    emiteParecer -->|"Falta documento"| enviaDocumentos
    emiteParecer -->|"Falta revisão"| revisa
    revisa --> emiteParecer
    emiteParecer -->|"Nega"| encerrado
    emiteParecer ==>|"Aprova"| leParecer
    leParecer --> contaPrazo
    contaPrazo -->|"Prazo vence"| escolheSaida
    contaPrazo -.->|"Outro beneficiário ou o assessor contesta"| julga
    julga -->|"Rejeita"| escolheSaida
    julga -->|"Aceita"| encerrado
    escolheSaida --> executa
    executa --> executado

    regraDocumentos -.-> enviaDocumentos
    regraConfirmacoes -.-> contaConfirmacoes
    regraRevisao -.-> revisa
    regraRecebimento -.-> emiteParecer
    regraPrazo -.-> contaPrazo
    regraSaidas -.-> escolheSaida

    classDef humano fill:#C2E5FF,stroke:#3DADFF,color:#1E1E1E
    classDef automatico fill:#D9D9D9,stroke:#8C8C8C,color:#1E1E1E
    classDef lei fill:#FFECBD,stroke:#E8A302,color:#1E1E1E
    classDef destaque fill:#FFC2EC,stroke:#F849C1,color:#1E1E1E
    class indica,comunica,entende,provaIdentidade,enviaDocumentos,leParecer,escolheSaida,recebePedido,respondem,revisa,julga humano
    class abreCaso,registraAvisos,contaConfirmacoes,emiteParecer,contaPrazo,executa automatico
    class regraDocumentos,regraConfirmacoes,regraRevisao,regraPrazo,regraRecebimento,regraSaidas lei
    class recebeAviso,legDestaque destaque
    class legHumano humano
    class legAuto automatico
    class legLei lei
    style titularFaixa fill:#F5F5F5,stroke:#B3B3B3
    style assessorFaixa fill:#F5F5F5,stroke:#B3B3B3
    style beneficiarioFaixa fill:#F5F5F5,stroke:#B3B3B3
    style confiancaFaixa fill:#F5F5F5,stroke:#B3B3B3
    style estruturaFaixa fill:#F5F5F5,stroke:#B3B3B3
    style regrasFaixa fill:#F5F5F5,stroke:#B3B3B3
    style legenda fill:#FFFFFF,stroke:#B3B3B3
    style encerrado fill:#FFCDC2,stroke:#FF7556,color:#1E1E1E
    style executado fill:#CDF4D3,stroke:#66D575,color:#1E1E1E
```

![Jornada do aviso à escolha final, por papel](jornada-1.png)

## O que muda entre Alvor e Brisa

O exemplo usa a família Mendes: o Tiago mora em Alvor e a Clara mora em
Brisa. A estrutura de investimento fica em Alvor. Em amarelo está o que é
diferente para a Clara.

```mermaid
flowchart TB
    subgraph alvor ["Alvor: Tiago, 29 anos, 30% do investimento"]
        direction LR
        alvDocs["3 documentos: atestado de óbito, identidade e prova facial"]
        alvConf["2 de 3 confirmações"]
        alvRevisao["Sem revisão de analista"]
        alvPrazo["Prazo de contestação de 30 dias"]
        alvReceb["Recebe direto"]
        alvDocs --> alvConf --> alvRevisao --> alvPrazo --> alvReceb
    end

    subgraph brisa ["Brisa: Clara, 58 anos, 50% do investimento"]
        direction LR
        briDocs["4 documentos: os de Alvor e o comprovante de vínculo"]
        briConf["2 de 3 confirmações"]
        briRevisao["Revisão de analista obrigatória"]
        briPrazo["Prazo de contestação de 45 dias"]
        briReceb["Recebe por um representante local"]
        briDocs --> briConf --> briRevisao --> briPrazo --> briReceb
    end

    alvor ~~~ brisa

    classDef igual fill:#D9D9D9,stroke:#8C8C8C,color:#1E1E1E
    classDef diferente fill:#FFECBD,stroke:#E8A302,color:#1E1E1E
    class alvDocs,alvConf,alvRevisao,alvPrazo,alvReceb,briConf igual
    class briDocs,briRevisao,briPrazo,briReceb diferente
    style alvor fill:#F5F5F5,stroke:#B3B3B3
    style brisa fill:#F5F5F5,stroke:#B3B3B3
```

![Diferenças entre Alvor e Brisa](jornada-2.png)

| Item da regra | Alvor | Brisa |
|---|---|---|
| Documentos | Atestado de óbito, documento de identidade e prova facial | Os três de Alvor e o comprovante de vínculo |
| Confirmações das pessoas de confiança | 2 de 3 | 2 de 3 |
| Revisão de analista | Não exige | Exige |
| Prazo de contestação | 30 dias | 45 dias |
| Recebimento | Direto ao beneficiário | Indireto, por um representante local |
| Maioridade | 18 anos | 21 anos |
| Beneficiário menor | Precisa de representante e só pode pedir portabilidade | Precisa de representante e só pode pedir portabilidade |
| Saídas para adulto | Portabilidade ou resgate | Portabilidade ou resgate |
| Penalidade de resgate | 5% até 12 meses do aporte, 2% até 24 meses, depois zero | 8% até 12 meses do aporte, 3% até 24 meses, depois zero |

Quando a estrutura e o beneficiário estão em países diferentes, vale a
exigência mais restritiva, item por item: os documentos se somam, e só ficam
as saídas que os dois países permitem. A penalidade de resgate segue o país
da estrutura. Os valores vêm de `regras/ALV.yaml` e `regras/BRI.yaml`.

## O que o protótipo já faz

Já existem as telas e as regras para o cadastro do titular, a comunicação do
falecimento, os avisos, a prova de identidade com envio de documentos, as
confirmações, o parecer do motor de regras e a revisão do analista.

Ainda entram: o relógio do prazo de contestação, a contestação julgada pelo
analista, a escolha entre portabilidade e resgate, o recebimento por
representante local e as regras de um terceiro país.

# Jornada do aviso à escolha final

Este mapa mostra o caminho de cada pessoa no Your Registry, do aviso do
falecimento até a escolha do que fazer com a parte que cabe a cada
beneficiário. As pessoas, os países e as regras são fictícios.

As telas de cada passo estão em [telas.md](telas.md) e a organização do
código em [arquitetura.md](arquitetura.md).

O arquivo é editável: os dois diagramas abaixo são texto, em Mermaid, e o
GitHub desenha os dois ao abrir esta página. Depois de mudar o texto, gere as
imagens de novo com:

```
npx @mermaid-js/mermaid-cli -i docs/design/jornada.md -o docs/design/jornada.png -b white -s 3
```

O comando cria `jornada-1.png` (a jornada), `jornada-2.png` (os desvios) e
`jornada-3.png` (os três países).

## Quem aparece

- **Titular:** indica os beneficiários, os percentuais e três pessoas de confiança. Se a comunicação estiver errada, faz a prova de vida e cancela o caso.
- **Assessor:** comunica o falecimento, acompanha os casos e cadastra o representante quando a regra exige.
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

## Quando o caminho desvia

A jornada acima é o caminho em que tudo dá certo. Estes são os três desvios
que o sistema trata, cada um com as telas próprias.

```mermaid
flowchart TB
    subgraph desvioErrada ["A comunicação estava errada"]
        direction LR
        errAviso["O painel do titular avisa do caso aberto em seu nome"]
        errProva("Titular faz a prova de vida e informa o motivo")
        errFim(["Caso cancelado: pedidos em andamento encerrados"])
        errAviso --> errProva --> errFim
    end

    subgraph desvioConfirmacao ["As pessoas de confiança não confirmam"]
        direction LR
        conConta["O sistema percebe que a confirmação ficou impossível"]
        conAlerta["O painel da analista lista o caso"]
        conCancela("Analista cancela o caso, com motivo")
        conFim(["Caso cancelado: pedidos em andamento encerrados"])
        conConta --> conAlerta --> conCancela --> conFim
    end

    subgraph desvioRepresentante ["O parecer pede um representante"]
        direction LR
        repParecer["O parecer aponta a falta e cita a regra"]
        repLei{{"Menor de idade ou país de recebimento indireto"}}
        repCadastra("Assessor cadastra o representante")
        repNovo["O motor de regras avalia o pedido de novo"]
        repLei -.-> repParecer
        repParecer --> repCadastra --> repNovo
    end

    desvioErrada ~~~ desvioConfirmacao
    desvioConfirmacao ~~~ desvioRepresentante

    classDef humano fill:#C2E5FF,stroke:#3DADFF,color:#1E1E1E
    classDef automatico fill:#D9D9D9,stroke:#8C8C8C,color:#1E1E1E
    classDef lei fill:#FFECBD,stroke:#E8A302,color:#1E1E1E
    classDef fim fill:#FFCDC2,stroke:#FF7556,color:#1E1E1E
    class errProva,conCancela,repCadastra humano
    class errAviso,conConta,conAlerta,repParecer,repNovo automatico
    class repLei lei
    class errFim,conFim fim
    style desvioErrada fill:#F5F5F5,stroke:#B3B3B3
    style desvioConfirmacao fill:#F5F5F5,stroke:#B3B3B3
    style desvioRepresentante fill:#F5F5F5,stroke:#B3B3B3
```

![Os três desvios da jornada](jornada-2.png)

- **A comunicação estava errada.** O titular está vivo: ele mesmo cancela o
  caso depois da prova de vida. Quem já tinha um pedido em andamento recebe um
  aviso do cancelamento, sem o motivo. Um pedido já executado não muda.
- **As pessoas de confiança não confirmam.** Quando as respostas negativas
  tornam a confirmação impossível, a analista cancela o caso com motivo. A
  equipe nunca indica outras pessoas de confiança no lugar das do titular.
- **O parecer pede um representante.** O representante legal do menor ou o
  representante local do recebimento indireto é cadastrado pelo assessor, e o
  parecer novo diz quem recebe.

Antes do evento, o titular também pode revogar uma indicação ou trocar uma
pessoa de confiança, sempre com motivo. Isso cria uma versão nova do
cadastro, e um caso já aberto continua com a versão do dia da comunicação.
As regras de cada desvio estão em [estados.md](../estados.md).

## O que muda entre os três países

O exemplo usa a família Mendes: o Tiago mora em Alvor, a Clara mora em Brisa
e a Sofia mora em Costa Nova. A estrutura de investimento fica em Alvor. Em
amarelo está o que é diferente do Tiago.

```mermaid
flowchart TB
    subgraph alvor ["Alvor: Tiago, 29 anos, 30% do investimento"]
        direction LR
        alvDocs["3 documentos: atestado de óbito, identidade e prova facial"]
        alvConf["2 de 3 confirmações"]
        alvRevisao["Sem revisão de analista"]
        alvPrazo["Prazo de contestação de 30 dias"]
        alvReceb["Recebe direto"]
        alvSaidas["Portabilidade ou resgate"]
        alvDocs --> alvConf --> alvRevisao --> alvPrazo --> alvReceb --> alvSaidas
    end

    subgraph brisa ["Brisa: Clara, 58 anos, 50% do investimento"]
        direction LR
        briDocs["4 documentos: os de Alvor e o comprovante de vínculo"]
        briConf["2 de 3 confirmações"]
        briRevisao["Revisão de analista obrigatória"]
        briPrazo["Prazo de contestação de 45 dias"]
        briReceb["Recebe por um representante local"]
        briSaidas["Portabilidade ou resgate"]
        briDocs --> briConf --> briRevisao --> briPrazo --> briReceb --> briSaidas
    end

    subgraph costaNova ["Costa Nova: Sofia, 25 anos, 20% do investimento"]
        direction LR
        cnvDocs["3 documentos: os de Alvor"]
        cnvConf["3 de 3 confirmações"]
        cnvRevisao["Sem revisão de analista"]
        cnvPrazo["Prazo de contestação de 60 dias"]
        cnvReceb["Recebe direto"]
        cnvSaidas["Só portabilidade"]
        cnvDocs --> cnvConf --> cnvRevisao --> cnvPrazo --> cnvReceb --> cnvSaidas
    end

    alvor ~~~ brisa
    brisa ~~~ costaNova

    classDef igual fill:#D9D9D9,stroke:#8C8C8C,color:#1E1E1E
    classDef diferente fill:#FFECBD,stroke:#E8A302,color:#1E1E1E
    class alvDocs,alvConf,alvRevisao,alvPrazo,alvReceb,alvSaidas,briConf,briSaidas,cnvDocs,cnvRevisao,cnvReceb igual
    class briDocs,briRevisao,briPrazo,briReceb,cnvConf,cnvPrazo,cnvSaidas diferente
    style alvor fill:#F5F5F5,stroke:#B3B3B3
    style brisa fill:#F5F5F5,stroke:#B3B3B3
    style costaNova fill:#F5F5F5,stroke:#B3B3B3
```

![Diferenças entre Alvor, Brisa e Costa Nova](jornada-3.png)

| Item da regra | Alvor | Brisa | Costa Nova |
|---|---|---|---|
| Documentos | Atestado de óbito, documento de identidade e prova facial | Os três de Alvor e o comprovante de vínculo | Os três de Alvor |
| Confirmações das pessoas de confiança | 2 de 3 | 2 de 3 | 3 de 3 |
| Revisão de analista | Não exige | Exige | Não exige |
| Prazo de contestação | 30 dias | 45 dias | 60 dias |
| Recebimento | Direto ao beneficiário | Indireto, por um representante local | Direto ao beneficiário |
| Maioridade | 18 anos | 21 anos | 21 anos |
| Beneficiário menor | Precisa de representante e só pode pedir portabilidade | Precisa de representante e só pode pedir portabilidade | Precisa de representante e só pode pedir portabilidade |
| Saídas para adulto | Portabilidade ou resgate | Portabilidade ou resgate | Só portabilidade |
| Penalidade de resgate | 5% com menos de 12 meses do aporte, 2% de 12 a menos de 24 meses, depois zero | 8% e 3% nas mesmas faixas, depois zero | 10% e 4% nas mesmas faixas, depois zero |

Quando a estrutura e o beneficiário estão em países diferentes, vale a
exigência mais restritiva, item por item: os documentos se somam, e só ficam
as saídas que os dois países permitem. A penalidade de resgate segue o país
da estrutura. Os valores vêm de `regras/ALV.yaml`, `regras/BRI.yaml` e
`regras/CNV.yaml`.

Costa Nova entrou depois de o sistema estar pronto, só com o arquivo de regra
e sem mudar código (ver [regras.md](../regras.md)).

## O que o protótipo faz

Todos os passos do mapa têm tela e regra no sistema publicado: o cadastro do
titular em versões, a comunicação do falecimento, os avisos, a prova de
identidade com envio de documentos, as confirmações, o parecer do motor de
regras, a revisão do analista, o prazo de contestação com relógio de teste,
a contestação julgada pelo analista, a escolha entre portabilidade e resgate,
o representante legal e o representante local, a prova de vida com o
cancelamento do caso e as regras de três países.

Os envios de documento, a prova facial, a prova de vida, as mensagens e a
liquidação são simulados, e cada tela diz isso.

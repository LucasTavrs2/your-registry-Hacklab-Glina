# Famílias de teste

> FICTÍCIO. Pessoas, países, valores e eventos foram inventados para os testes.

A estrutura fica em Alvor nos dois casos. A data de referência dos testes é
28/11/2026.

## Família 1, Duarte (tudo em Alvor)

- **Titular:** Helena Duarte, 1.000 cotas a 10,00, aporte em 28/03/2026 (8 meses).
- **Beneficiários:** Marina, filha, 34 anos, 60%. Caio, filho, 15 anos, 40%.
- **Representante legal do Caio:** Bruno, tio.
- **Pessoas de confiança:** Otávio, Lívia e Sérgio.
- **Histórico:** a versão 1 do cadastro indicava um ex-sócio com 100%. Helena
  revogou e criou a versão 2, com os filhos.
- **Detalhe:** Marina não sabia do investimento e entra pelo aviso.

## Família 2, Mendes (três países)

- **Titular:** Álvaro Mendes, 2.000 cotas a 10,00, aporte em 28/05/2024 (30 meses).
- **Beneficiários:** Clara, esposa, 58 anos, em Brisa, 50%. Tiago, filho do
  primeiro casamento, 29 anos, em Alvor, 30%. Sofia, neta, 25 anos, em Costa
  Nova, 20%.
- **Pessoas de confiança:** Ivo, Nádia e Raul. Clara e Tiago precisam de duas
  confirmações. Sofia precisa das três, pela regra de Costa Nova.
- **Representante local da Clara:** Estela, em Brisa, cadastrada pelo assessor.
- **Costa Nova:** entrou depois, só com o arquivo `regras/CNV.yaml`. Antes
  dele, o pedido da Sofia era negado por falta de regra.
- **Conflito:** Tiago contesta o pedido de Clara.
- **Evento falso:** antes do caso real, alguém comunica o evento com Álvaro
  internado e vivo.

## Pareceres esperados (testes do motor)

Cada linha tem um arquivo em `casos/`.

| # | Arquivo | Pedido | Situação enviada | Parecer esperado |
| --- | --- | --- | --- | --- |
| 1 | `01-marina-completo.json` | Marina | Documentos completos, 2 confirmações | Aprova; 30 dias; recebimento direto; portabilidade ou resgate |
| 2 | `02-marina-sem-prova-facial.json` | Marina | Sem prova facial | Pede documentos: prova facial (ALV item 1) |
| 3 | `03-caio-sem-representante.json` | Caio | Sem representante | Pede documentos: representante (ALV item 7) |
| 4 | `04-caio-com-representante.json` | Caio | Com Bruno como representante | Aprova; 30 dias; só portabilidade |
| 5 | `05-clara-so-documentos-de-alvor.json` | Clara | Só os documentos de Alvor | Pede documentos: comprovante de vínculo, analista e representante local (BRI itens 1, 3 e 5) |
| 6 | `06-clara-completo.json` | Clara | Tudo completo, analista aprovou | Aprova; 45 dias; recebimento indireto; portabilidade ou resgate |
| 7 | `07-clara-analista-reprovou.json` | Clara | Analista reprovou | Nega (BRI item 3) |
| 8 | `08-tiago-completo.json` | Tiago | Documentos completos | Aprova; 30 dias; recebimento direto |
| 9 | `09-pais-sem-regra.json` | Beneficiário em um país inventado, sem arquivo em `regras/` | País sem arquivo de regra | Nega: país sem regra cadastrada |
| 10 | `10-sofia-costa-nova.json` | Sofia | Depois do arquivo de Costa Nova: documentos completos, 3 confirmações | Aprova; 60 dias; recebimento direto; só portabilidade |
| 11 | `11-sofia-duas-confirmacoes.json` | Sofia | Só 2 confirmações | Pede documentos: confirmações (CNV item 2) |

O caso 9 usava a Sofia enquanto Costa Nova não tinha regra. Com o arquivo
`regras/CNV.yaml`, ele passou a usar um país inventado, e a Sofia ganhou os
casos 10 e 11.

## Resgates esperados

| Pedido | Cotas | Valor bruto | Meses desde o aporte | Faixa | Penalidade | Valor líquido |
| --- | --- | --- | --- | --- | --- | --- |
| Marina | 600 | 6.000,00 | 8 | 5% | 300,00 | 5.700,00 |
| Tiago | 600 | 6.000,00 | 30 | 0% | 0,00 | 6.000,00 |

A faixa de 2% não aparece nas famílias; fica coberta por um teste só com datas.

## Casos do núcleo (testes de estado)

- **Revogação:** o ex-sócio da versão 1 não consegue abrir pedido.
- **Titular vivo:** o evento falso de Álvaro é cancelado e nada é executado.
- **Contestação:** o pedido de Clara vai para revisão humana.
- **País novo:** um caso novo da família Mendes avalia a Sofia pela regra de
  Costa Nova. O pedido antigo dela, negado e encerrado, não reabre.
- **Confirmação repetida:** Otávio confirma duas vezes e conta como uma.
- **Percentuais:** cadastro que não soma 100% é rejeitado.

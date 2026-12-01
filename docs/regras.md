# Regras por jurisdição

> FICTÍCIO. Alvor, Brisa e Costa Nova não existem. Estas regras são hipóteses do
> laboratório e não descrevem a lei de nenhum país real.

Alvor é o país da estrutura. Os arquivos que o motor lê estão em `regras/`,
um por país: `ALV.yaml`, `BRI.yaml` e `CNV.yaml`.

| Item | Regra | Alvor (ALV v1.0) | Brisa (BRI v1.0) | Costa Nova (CNV v1.0) |
| --- | --- | --- | --- | --- |
| 1 | Documentos exigidos | Atestado de óbito, documento de identidade e prova facial | Os de Alvor mais comprovante de vínculo com o titular | Os de Alvor |
| 2 | Confirmações de pessoas de confiança | 2 de 3 | 2 de 3 | 3 de 3 |
| 3 | Revisão de analista | Não exige | Sempre exige | Não exige |
| 4 | Prazo de contestação | 30 dias | 45 dias | 60 dias |
| 5 | Recebimento | Direto | Indireto: exige um representante local cadastrado | Direto |
| 6 | Maioridade | 18 anos | 21 anos | 21 anos |
| 7 | Beneficiário menor | Posição fica com o representante legal; só portabilidade, sem resgate | Igual a Alvor | Igual a Alvor |
| 8 | Saídas para adulto | Portabilidade ou resgate | Portabilidade ou resgate | Só portabilidade |
| 9 | Penalidade de resgate | 5% com menos de 12 meses do aporte, 2% de 12 a menos de 24 meses, 0% a partir de 24 | 8%, 3% e 0% nas mesmas faixas | 10%, 4% e 0% nas mesmas faixas |

## País novo só com arquivo de regra

Costa Nova entrou depois de o sistema estar pronto, e entrou só com o arquivo
`regras/CNV.yaml`. Nenhuma linha de código foi alterada para isso: o commit que
adiciona o país só tem arquivos em `regras/`, `casos/` e `docs/`.

- **O que o motor faz sozinho.** Ele lê todos os arquivos `.yaml` da pasta a
  cada avaliação. Com o arquivo novo, o beneficiário de Costa Nova deixa de
  ser negado por falta de regra e passa a ser avaliado pelos nove itens.
- **O que muda para a Sofia.** A estrutura fica em Alvor e ela mora em Costa
  Nova, então vale o mais restritivo dos dois: três confirmações, 60 dias de
  prazo e só a portabilidade. O parecer cita "CNV v1.0" nos itens que vêm da
  regra nova.
- **Pedido antigo não reabre.** Um pedido negado antes de o arquivo existir
  continua encerrado, com o parecer da época. A Sofia só é avaliada pela
  regra nova em um caso novo, aberto com outra comunicação.
- **Como adicionar outro país.** Copie um dos arquivos, troque o código, o
  nome e os nove itens, e mantenha `ficticio: true` e o aviso no começo. Se
  faltar um item, o motor recusa o arquivo e diz qual falta.
- **Limites.** O arquivo só usa os tipos de documento que o sistema já
  conhece. Um tipo de documento novo, ou um décimo item, pede código. O nome
  do país nas telas vem de uma lista do sistema, onde Costa Nova já estava
  porque a Sofia já morava lá.

Os testes de `tests/test_regra_nova.py` fazem o mesmo com um país inventado
em uma pasta temporária, e os de `tests/test_pais_novo.py` levam a Sofia pelo
sistema inteiro.

## Como o motor decide

- **Pede documentos** quando falta um documento do item 1, as confirmações do
  item 2, a revisão do analista (item 3) ou o representante (itens 5 e 7).
- **Nega** quando o país do beneficiário não tem regra cadastrada ou quando o
  analista reprova a revisão.
- **Aprova** nos demais casos, devolvendo o prazo de contestação, o tipo de
  recebimento e as saídas permitidas.

## Conflito entre países

Quando a estrutura e o beneficiário estão em países diferentes, vale a exigência
mais restritiva, item por item:

| Item | Como combina |
| --- | --- |
| Documentos | União das duas listas |
| Confirmações | O maior número |
| Revisão de analista | Exige se qualquer um dos dois exigir |
| Prazo de contestação | O maior prazo |
| Recebimento | Indireto se qualquer um dos dois for indireto |
| Maioridade | A maior idade |
| Saídas | Só as permitidas nos dois |

A penalidade de resgate é sempre a do país da estrutura.

## Penalidade de resgate (exemplo)

Resgate de 600 cotas a 10,00: total de 6.000,00. Aporte com 8 meses, faixa de 5%:
penalidade de 300,00 e valor líquido de 5.700,00.

# Regras por jurisdição

> FICTÍCIO. Alvor, Brisa e Costa Nova não existem. Estas regras são hipóteses do
> laboratório e não descrevem a lei de nenhum país real.

Alvor é o país da estrutura. Os arquivos que o motor lê estão em `regras/`.

| Item | Regra | Alvor (ALV v1.0) | Brisa (BRI v1.0) |
| --- | --- | --- | --- |
| 1 | Documentos exigidos | Atestado de óbito, documento de identidade e prova facial | Os de Alvor mais comprovante de vínculo com o titular |
| 2 | Confirmações de pessoas de confiança | 2 de 3 | 2 de 3 |
| 3 | Revisão de analista | Não exige | Sempre exige |
| 4 | Prazo de contestação | 30 dias | 45 dias |
| 5 | Recebimento | Direto | Indireto: exige um representante local cadastrado |
| 6 | Maioridade | 18 anos | 21 anos |
| 7 | Beneficiário menor | Posição fica com o representante legal; só portabilidade, sem resgate | Igual a Alvor |
| 8 | Saídas para adulto | Portabilidade ou resgate | Portabilidade ou resgate |
| 9 | Penalidade de resgate | 5% com menos de 12 meses do aporte, 2% de 12 a menos de 24 meses, 0% a partir de 24 | 8%, 3% e 0% nas mesmas faixas |

## Como o motor decide

- **Pede documentos** quando falta um documento do item 1, a revisão do analista
  (item 3) ou o representante (itens 5 e 7).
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

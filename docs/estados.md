# Estados do pedido

Cada beneficiário tem o próprio pedido dentro do caso, e é o pedido que muda
de estado. Um beneficiário atrasado não trava o outro. O caso guarda só o que
é comum a todos: quem comunicou o evento, a versão do cadastro que valia
naquele momento e o cancelamento.

A tabela abaixo é a mesma de `cartorio/estados.py`. Qualquer combinação de
estado e ação fora dela é rejeitada, e cada linha tem um teste em
`tests/test_estados.py` e outro, com banco de dados, em `tests/test_pedidos.py`.

| # | De | Para | Ação | Quem dispara |
| --- | --- | --- | --- | --- |
| 1 | (nada) | Evento comunicado | Comunicar o evento | Assessor, beneficiário ou representante |
| 2 | Evento comunicado | Em verificação | Começar a prova de identidade | Responsável pelo pedido |
| 3 | Em verificação | Aguardando confirmações | Concluir envio de documentos | Responsável pelo pedido |
| 4 | Aguardando confirmações | Em parecer | Confirmar o evento | Pessoa de confiança do titular |
| 5 | Em parecer | Em verificação | Parecer pede documentos | Sistema |
| 6 | Em parecer | Em parecer | Registrar revisão | Analista |
| 7 | Em parecer | Prazo de contestação | Parecer aprova | Sistema |
| 8 | Em parecer | Encerrado | Parecer nega | Sistema |
| 9 | Prazo de contestação | Revisão humana | Contestar | Outro beneficiário do caso ou assessor |
| 10 | Prazo de contestação | Aguardando escolha | Prazo vence | Sistema |
| 11 | Revisão humana | Aguardando escolha | Rejeitar a contestação | Analista |
| 12 | Revisão humana | Encerrado | Aceitar a contestação | Analista |
| 13 | Aguardando escolha | Executado | Escolher portabilidade ou resgate | Responsável pelo pedido |
| 14 | Qualquer estado em andamento | Encerrado | Cancelar o caso | Titular do caso ou analista |

## Quem é quem

- **Responsável pelo pedido:** o próprio beneficiário, ou o representante
  legal quando o beneficiário é menor de idade.
- **Outro beneficiário:** beneficiário de outro pedido do mesmo caso, ou o
  representante dele. Ninguém contesta o próprio pedido.
- **Sistema:** as linhas 5, 7, 8 e 10 não têm botão. Nenhuma pessoa aprova
  nem nega na mão: quem decide o parecer é o motor de regras.

## Garantias

- Executado e Encerrado são finais. Por isso a saída só é executada uma vez.
- A linha 4 só acontece quando o caso tem as confirmações que a regra exige,
  de pessoas diferentes. A conta é feita junto da máquina de estados, e não
  na tela.
- Cada transição fica gravada no histórico do pedido, que não pode ser
  editado nem apagado.
- O banco de dados recusa um segundo caso em aberto para o mesmo titular.
- Alterar o cadastro depois da comunicação não muda o caso, que guarda a
  versão vigente naquele momento.

## O que ainda entra

As condições que dependem de outras tarefas chegam com elas: a chamada do
motor de regras ao entrar em parecer, o prazo de contestação (RF10) e as
saídas permitidas pelo parecer (RF11).

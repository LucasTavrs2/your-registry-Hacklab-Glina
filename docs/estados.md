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

A matriz completa de papel e ação, com a separação de funções, está em
[permissoes.md](permissoes.md).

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
- As linhas 5, 7 e 8 só acontecem com um parecer do motor de regras gravado
  que tenha essa decisão. Nem o próprio sistema aprova, nega ou devolve um
  pedido sem ele.
- A linha 6 só acontece quando o parecer pede a revisão de um analista. A
  revisão entra como dado do caso, e quem decide continua sendo o motor.
- Cada transição fica gravada no histórico do pedido, que não pode ser
  editado nem apagado, e na trilha de auditoria com hash encadeado (ver
  [auditoria.md](auditoria.md)).
- O banco de dados recusa um segundo caso em aberto para o mesmo titular.
- Alterar o cadastro depois da comunicação não muda o caso, que guarda a
  versão vigente naquele momento.

## O parecer

Ao entrar em parecer, o núcleo monta o caso no formato do contrato, chama o
motor e grava o que enviou e o que recebeu. Assim qualquer parecer pode ser
conferido depois: a mesma entrada, com as mesmas regras, dá o mesmo resultado.

- Aprovado: o pedido vai para o prazo de contestação.
- Negado: o pedido é encerrado.
- Falta documento: o pedido volta para a verificação, com a regra citada.
- Falta revisão do analista ou representante: o pedido fica em parecer até a
  pendência ser resolvida.

## Etapas mostradas na tela

A tela resume os nove estados em seis etapas, para a pessoa saber em que ponto
o pedido está. A tradução fica em `cartorio/etapas.py` e não muda a tabela de
transições.

| Etapa | Estados |
|---|---|
| 1. Aviso | Evento comunicado |
| 2. Verificação | Em verificação |
| 3. Confirmações | Aguardando confirmações |
| 4. Parecer | Em parecer |
| 5. Contestação | Prazo de contestação, Revisão humana |
| 6. Escolha | Aguardando escolha |

Pedido executado mostra as seis etapas concluídas. Pedido encerrado não mostra
o trilho, só o selo com o estado.

## O que ainda entra

O prazo de contestação com relógio (RF10) e as saídas permitidas pelo parecer
(RF11) chegam com as tarefas delas.

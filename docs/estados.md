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
| 14 | Qualquer estado em andamento | Encerrado | Cancelar o caso | Titular do caso, depois da prova de vida, ou analista |

## Quem é quem

A matriz completa de papel e ação, com a separação de funções, está em
[permissoes.md](permissoes.md).

- **Responsável pelo pedido:** o próprio beneficiário, ou o representante
  legal quando o beneficiário é menor de idade.
- **Outro beneficiário:** beneficiário de outro pedido do mesmo caso, ou o
  representante dele. Ninguém contesta o próprio pedido.
- **Sistema:** as linhas 5, 7, 8 e 10 não têm botão. Nenhuma pessoa aprova
  nem nega na mão: quem decide o parecer é o motor de regras. E nenhuma
  pessoa libera um pedido antes do fim do prazo de contestação.

## Garantias

- Executado e Encerrado são finais. Por isso a saída só é executada uma vez.
- A linha 13 só acontece com a saída gravada, com a conta, e só se o parecer
  permite essa saída. Um beneficiário menor de idade não resgata, nem por uma
  chamada direta ao sistema.
- A linha 4 só acontece quando o caso tem as confirmações que a regra exige,
  de pessoas diferentes. A conta é feita junto da máquina de estados, e não
  na tela.
- As linhas 5, 7 e 8 só acontecem com um parecer do motor de regras gravado
  que tenha essa decisão. Nem o próprio sistema aprova, nega ou devolve um
  pedido sem ele.
- A linha 6 só acontece quando o parecer pede a revisão de um analista. A
  revisão entra como dado do caso, e quem decide continua sendo o motor.
- A linha 9 só acontece dentro do prazo e com o motivo gravado. A linha 10
  só acontece depois do último dia do prazo. As linhas 11 e 12 só acontecem
  com a decisão do analista gravada, com a justificativa.
- A linha 14 pede o motivo. Feita pelo titular, só acontece com a prova de
  vida gravada para aquele caso. Ela encerra todos os pedidos em andamento de
  uma vez e não muda um pedido já executado.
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

## O prazo de contestação

Um pedido aprovado não segue direto para a escolha da saída. Ele espera o
prazo de contestação da regra efetiva: 30 dias em Alvor e 45 em Brisa. Quando
o beneficiário mora em um país e a estrutura fica em outro, vale o maior prazo.

- **Data-limite.** Quando o parecer aprova, o sistema grava no pedido o último
  dia em que ele pode ser contestado. O prazo conta em dias corridos e inclui
  o último dia. A tela mostra a data, quantos dias faltam e a regra citada.
- **Contestar (linha 9).** Outro beneficiário do mesmo caso, o representante
  dele ou o assessor pode contestar, com motivo. Ninguém contesta o próprio
  pedido. Cada pedido recebe no máximo uma contestação, que não pode ser
  editada nem apagada. Fora do prazo, a contestação é recusada.
- **Revisão humana (linhas 11 e 12).** Uma analista aceita ou rejeita a
  contestação, sempre com justificativa. Aceitar encerra o pedido. Rejeitar
  libera o pedido para a escolha da saída.
- **Prazo vencido (linha 10).** Sem contestação, o sistema libera o pedido
  depois do último dia. O comando abaixo faz essa conferência, e um sistema
  real o rodaria todo dia, por um agendador:

```
python manage.py vencer_prazos
```

O outro beneficiário não vê os dados do pedido que pode contestar: só o nome
do beneficiário, o estado e a data-limite. O motivo da contestação é lido pela
equipe e por quem contestou. Quem responde pelo pedido é avisado de que houve
uma contestação e lê a decisão, com a justificativa.

As contas com datas estão em `cartorio/prazos.py`, sem banco. As operações
estão em `cartorio/contestacao.py`, e as condições de cada linha ficam junto
da máquina de estados, em `cartorio/pedidos.py`. Os testes estão em
`tests/test_prazos.py` e `tests/test_contestacao.py`.

## Modo de demonstração

Duas funções existem só para a demonstração, e somem quando a variável
`MODO_DEMONSTRACAO` vale `False`:

- **Relógio de teste.** O assessor e a analista podem adiantar a data de um
  caso, para ver um prazo vencer sem esperar os dias. Só muda o que o caso
  entende por "hoje": nenhuma data já gravada é alterada. A tela marca o
  relógio como simulado, e cada uso fica na trilha de auditoria.
- **Reiniciar a demonstração.** O link público é um banco só, usado por todos
  os visitantes. A tela de entrada tem um botão que apaga os casos e os
  cadastros e recria as duas famílias fictícias. A trilha de auditoria
  recomeça, e o primeiro registro da trilha nova diz que houve um reinício.
  Um sistema real não teria essa função.

## A escolha da saída

Com o pedido liberado, quem responde por ele escolhe entre as saídas que o
parecer permite. A tela mostra a conta das duas antes da escolha e não
recomenda nenhuma.

- **Portabilidade.** As cotas do beneficiário passam para o nome dele. Não há
  penalidade.
- **Resgate.** As cotas viram valor, com a penalidade de saída antecipada do
  país da estrutura (item 9 da regra), pela faixa de meses completos desde o
  aporte. A tela mostra a conta linha a linha: a parte do beneficiário, o
  valor bruto, a penalidade com a regra citada e o valor líquido.
- **Quem pode o quê.** O adulto escolhe entre as duas. O menor de idade só tem
  a portabilidade, feita pelo representante legal.
- **Dois passos.** A pessoa marca a saída e a declaração, e depois confirma.
  Se a data mudar entre abrir a tela e confirmar, ela confere a conta de novo.
- **Uma vez só.** A escolha fica gravada com a conta e não pode ser alterada.
  O pedido passa a Executado, que é um estado final.
- **Liquidação simulada.** Nenhuma cota e nenhum valor mudam de mãos de
  verdade. A ligação com o mercado secundário do Desafio 9 não existe: a saída
  recebe só um protocolo simulado.

A conta é do motor de regras, em `motor/saida.py`, sem banco e sem relógio. Os
resgates de [familias.md](familias.md) são conferidos em `tests/test_saida.py`,
e a execução, em `tests/test_saidas.py`.

A parte do beneficiário é arredondada para baixo, em até quatro casas de
cota, para a soma das partes nunca passar do total. A penalidade é
arredondada para o centavo mais próximo.

## Revogação de uma indicação

O titular revoga uma indicação salvando uma versão nova do cadastro sem
aquela pessoa. Nada é apagado: a versão anterior continua no histórico.

- **Com motivo.** Se a versão nova retira alguém da versão vigente, o motivo
  é obrigatório. Sem ele, nada é gravado. Mudar só o percentual, o país ou o
  representante não é revogação, e o motivo é opcional.
- **Quem é a mesma pessoa.** O beneficiário é reconhecido pelo nome e pela
  data de nascimento. Mudar um dos dois conta como revogar uma pessoa e
  indicar outra.
- **Na tela.** Cada beneficiário da versão vigente tem o link "Revogar a
  indicação", que abre o formulário já sem a linha dele. O histórico mostra,
  em cada versão, quem teve a indicação revogada.
- **Caso em andamento.** A revogação não muda um caso já aberto, que segue
  com a versão vigente quando o evento foi comunicado. A equipe vê na página
  do caso que o cadastro mudou depois da comunicação.

A comparação entre as versões está em `cartorio/revogacao.py`, sem banco, e é
conferida em `tests/test_revogacao.py`.

## Troca de pessoas de confiança

O titular troca uma ou mais pessoas de confiança sem refazer o cadastro. A
tela pede só as três pessoas e o motivo; os beneficiários, os percentuais e
as instruções são copiados da versão vigente para a versão nova.

- **Com motivo.** Toda troca de pessoa pede o motivo, também quando é feita
  pelo formulário completo do cadastro. Mudar só a ordem das mesmas pessoas
  não é troca.
- **As regras continuam.** São três pessoas, diferentes, com o papel de
  pessoa de confiança. Nenhuma pode ser beneficiária, nem o próprio titular.
  Se uma regra falha, nada é gravado.
- **Histórico.** Cada versão mostra quem entrou e quem saiu. As versões
  anteriores não mudam, então dá para ver quem valia em cada momento.
- **Caso já aberto.** O caso segue com as pessoas da versão que valia quando
  o evento foi comunicado. Quem entrou depois não responde por ele, e quem
  saiu continua respondendo. Um caso novo usa as pessoas da versão vigente.

A comparação entre as versões está em `cartorio/confianca.py`, sem banco. Os
testes estão em `tests/test_confianca.py` e `tests/test_troca_confianca.py`:
troca válida, troca inválida e caso aberto que não muda com a troca.

## Quando as pessoas de confiança não bastam

Cada pessoa de confiança responde uma única vez. Se respostas "não confirmo"
demais chegam, um pedido não tem mais como reunir as confirmações que a regra
exige. Com três pessoas e duas confirmações exigidas, isso acontece na
segunda resposta negativa. Em Costa Nova a regra pede as três, então basta
uma resposta negativa para o pedido da Sofia parar, enquanto os de Clara e
Tiago ainda podem seguir.

O que a equipe faz:

1. **O sistema aponta.** A página do caso diz quais pedidos pararam, e o
   caso entra na lista "Casos sem confirmação possível" do painel da
   analista. Assessor e auditor veem o alerta, sem o botão.
2. **A equipe não indica outras pessoas.** As pessoas de confiança são a
   proteção que o titular escolheu contra uma comunicação falsa. Trocar essas
   pessoas por decisão da equipe desfaria a proteção. Uma troca feita pelo
   titular no cadastro também não destrava um caso já aberto.
3. **A analista cancela o caso, com motivo.** É a linha 14 da tabela. Os
   pedidos em andamento são encerrados, e cada beneficiário recebe o aviso de
   cancelamento, sem o motivo.
4. **Se outro pedido do mesmo caso ainda pode seguir,** a tela avisa que o
   cancelamento também encerra esse pedido. Para preservá-lo, a analista
   espera a execução dele e cancela depois: pedido executado não muda.
5. **Depois.** Uma nova comunicação abre outro caso, com as pessoas de
   confiança da versão vigente naquele momento.

Quem responde pelo pedido lê que as respostas não bastam e que a equipe vai
analisar o caso. Ele não vê quem respondeu nem o que cada pessoa disse.

Limite conhecido: o protótipo não tem prazo para a pessoa de confiança
responder. Uma pessoa que nunca responde deixa o pedido esperando, sem
alerta. As regras fictícias não definem esse prazo.

## Beneficiário menor e recebimento indireto

Em dois casos a posição não vai direto para o beneficiário. Quem decide isso
é o motor de regras, e o parecer cita o item.

- **Menor de idade (item 7).** A posição fica com o representante legal, que
  age em nome do beneficiário, e a única saída é a portabilidade. A
  maioridade é a mais alta entre os dois países (item 6).
- **Recebimento indireto (item 5).** Em Brisa, a posição fica com um
  representante local, em nome do beneficiário. O adulto continua tendo
  portabilidade e resgate.
- **Sem representante, o pedido para em parecer.** O parecer sai com a
  pendência "representante", citando a regra. Não é pendência de documento,
  então o pedido não volta para a verificação.
- **Quem cadastra é o assessor.** O cadastro do titular está congelado no
  caso, então o representante é ligado ao pedido. O assessor escolhe um
  perfil com o papel de representante e declara que conferiu o documento de
  representação, que neste protótipo é simulado. Cada pedido tem no máximo um
  representante cadastrado, e o registro não muda.
- **O motor avalia de novo.** Logo depois do cadastro, o motor emite outro
  parecer. Sem outra pendência, o pedido sai de "Em parecer" e entra no prazo
  de contestação. Se ainda falta a revisão da analista, o pedido espera por
  ela. A ordem entre o cadastro e a revisão não importa.
- **Quem responde pelo pedido.** O representante cadastrado passa a responder
  pelo pedido, recebe um aviso e pode escolher a saída. O beneficiário adulto
  continua respondendo também.
- **O que as telas dizem.** O parecer, a tela da escolha e a saída executada
  mostram quem recebe, pelo nome, e a regra que exige isso.

O cadastro está em `cartorio/representantes.py`. Os testes estão em
`tests/test_representante.py`: os casos do Caio e da Clara de `casos/` passam
pelo sistema inteiro, e o pedido da Clara chega ao prazo de contestação.

## Prova de vida e cancelamento

Um caso aberto em nome de quem está vivo precisa parar. O cancelamento é a
linha 14 da tabela.

- **Titular.** Quem tem um caso aberto em seu nome vê o alerta no painel e no
  cadastro. Na página do caso, faz a prova de vida e informa o motivo. A
  prova e o cancelamento acontecem juntos: ou ficam os dois gravados, ou
  nenhum.
- **Prova de vida simulada.** O protótipo não confere rosto nem documento:
  marcar a caixa vale como a prova. O registro guarda quem fez, em qual caso
  e quando, e aparece como simulado na tela e na trilha de auditoria. Um
  sistema real teria aqui uma conferência de verdade.
- **Analista.** Cancela com motivo, sem prova de vida, em uma tela que
  mostra antes o que acontece com cada pedido.
- **Outros papéis.** Beneficiário, representante, pessoa de confiança,
  assessor e auditor não cancelam. O titular de outro caso também não.
- **O que o cancelamento faz.** Encerra todos os pedidos em andamento. Um
  pedido já executado não muda, e a tela avisa que ele precisa ser tratado
  pela equipe. Depois do cancelamento nada mais anda: Encerrado é um estado
  final, as pessoas de confiança não respondem mais e o relógio de teste não
  adianta.
- **O que o beneficiário lê.** Quem tinha pedido em andamento recebe um
  aviso na caixa de saída e vê o caso como cancelado. O aviso e a página não
  trazem o motivo nem quem cancelou. O motivo é lido só pela equipe.
- **Depois.** O cadastro do titular continua valendo. Um caso novo só é
  aberto com uma nova comunicação, e cada caso pede a própria prova de vida.

A condição da prova de vida fica em `cartorio/pedidos.py`, junto das outras
condições. A gravação da prova está em `cartorio/cancelamento.py`. Os testes
estão em `tests/test_cancelamento.py`: cancelamento pelo titular e pela
analista, tentativa por cada outro papel, e nada executado depois do
cancelamento.

## Duas ações ao mesmo tempo

Duas pessoas podem agir no mesmo caso no mesmo instante. O sistema nunca fica
em um estado que a tabela não prevê, porque toda operação que grava pega as
travas na mesma ordem: primeiro o caso, depois os pedidos e, por último, a
trilha de auditoria. Quem chega depois espera, e já enxerga o que o primeiro
deixou.

| Situação | O que acontece |
| --- | --- |
| Duas confirmações ao mesmo tempo | As duas contam, e o pedido avança para o parecer uma única vez |
| A mesma pessoa responde duas vezes | Vale a primeira; a segunda é recusada |
| Dois cliques para executar a saída | Uma saída executada; o segundo clique é recusado |
| Contestação no instante em que o prazo vence | Vale um dos dois, nunca os dois |
| Cancelamento enquanto o beneficiário executa a saída | Ou a saída acontece antes e fica, ou o pedido é encerrado; nada é executado depois do cancelamento |
| Várias gravações na trilha ao mesmo tempo | As sequências não repetem nem pulam, e a cadeia de hash continua íntegra |

Os testes estão em `tests/test_concorrencia.py`. Eles usam threads, cada uma
com a própria conexão, em um banco PostgreSQL de verdade, e rodam cada
situação três vezes seguidas. A verificação da trilha passa no fim de cada
teste. Uma thread que espere uma trava por mais de 20 segundos faz o teste
falhar, em vez de deixar a bateria parada.

### O que estes testes encontraram

Na primeira rodada, dois testes falharam com impasse (deadlock): o
cancelamento pela analista enquanto os beneficiários agiam, e ações
diferentes no mesmo caso ao mesmo tempo. O PostgreSQL percebia o impasse e
desfazia uma das duas operações. Nenhum dado ficava errado, mas uma das
pessoas recebia erro e precisava tentar de novo.

A causa: cada registro da trilha aponta para o caso, o pedido e quem agiu.
Ao gravar o registro, o banco confere se essas linhas existem e, para isso,
pega nelas uma trava leve. Essa trava leve esperava pela trava de linha comum
(`FOR UPDATE`) que outra operação segurava no caso. Assim, uma operação que
já estava com a trava da trilha passava a esperar pelo caso, enquanto a outra,
com o caso, esperava pela trilha. A ordem das travas escrita no código estava
certa; quem saía da ordem era essa conferência feita pelo banco.

A correção: toda trava de linha do sistema passou a ser
`select_for_update(no_key=True)` (`FOR NO KEY UPDATE`). Ela continua
impedindo duas alterações ao mesmo tempo na mesma linha, e deixa passar a
conferência de existência. Isso é seguro porque nenhuma operação do andamento
de um caso apaga linha nem muda coluna de chave (só o reinício da
demonstração esvazia as tabelas, e ele existe apenas no modo de
demonstração). O teste `tests/test_travas.py` lê o código e falha se alguém
criar uma trava de linha sem `no_key=True`.

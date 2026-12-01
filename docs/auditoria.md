# Trilha de auditoria

Tudo o que acontece em um caso vira um registro na trilha de auditoria. Os
registros só são acrescentados: nenhum é editado nem apagado pelo sistema. E
cada registro guarda o hash do registro anterior, de modo que uma alteração
feita por fora, direto no banco de dados, aparece na verificação.

O auditor consulta a trilha pela tela **Trilha de auditoria**. A conta do
hash está em `cartorio/trilha.py`, e a gravação e a verificação estão em
`cartorio/auditoria.py`.

## O que é registrado

| Acontecimento | Quem aparece como ator |
| --- | --- |
| Cada uma das 14 transições de [estados.md](estados.md) | Quem disparou, ou o sistema |
| Envio de um documento simulado | Responsável pelo pedido |
| Resposta de uma pessoa de confiança, inclusive "não confirmo" | A pessoa de confiança |
| Parecer emitido pelo motor de regras | Sistema |
| Liquidação simulada da saída escolhida: portabilidade ou resgate | Sistema |
| Nova versão do cadastro de beneficiários, inclusive a que revoga uma indicação | Titular |
| Prova de vida simulada do titular, antes de ele cancelar o próprio caso | Titular |
| Cadastro do representante de um pedido, quando a regra exige um | Assessor |
| Tentativa recusada por falta de permissão (ver [permissoes.md](permissoes.md)) | Quem tentou |
| Relógio de teste adiantado, só em modo de demonstração (ver [estados.md](estados.md)) | Assessor ou analista |
| Demonstração reiniciada, só em modo de demonstração | Quem reiniciou, ou o sistema quando foi um visitante sem perfil |

Uma transição é gravada no histórico do pedido e na trilha na mesma operação
de banco. Se a transição é desfeita por um erro, o registro dela também é.
Uma ação recusada não muda nada no caso. Quando a recusa é por falta de
permissão e a pessoa entrou com um perfil, a tentativa fica registrada como
"Acesso negado", sem estado novo.

## Campos de um registro

| Campo | Conteúdo |
| --- | --- |
| Sequência | Posição na cadeia: 1, 2, 3... |
| Instante | Data e hora, em UTC, com microssegundos |
| Caso e pedido | Identificadores do caso e do pedido, quando existem |
| Ator e papel | Identificador de quem agiu e o papel naquele momento, ou "sistema" |
| Ação | Código da ação, como `concluir_documentos` |
| Estado anterior e estado novo | Estados do pedido antes e depois |
| Versão da regra | Regras que valiam para o pedido, como `ALV v1.0, BRI v1.0` |
| Dados | Só códigos curtos: linha da tabela, tipo do documento, decisão do parecer, tela tentada, dias adiantados no relógio de teste, saída executada |
| Hash anterior e hash do registro | Os dois elos da cadeia |

## O que não entra na trilha

A trilha não tem campo de texto livre e não guarda nome de pessoa. O campo
de dados aceita apenas nove chaves, listadas em `cartorio/trilha.py`, e cada
valor é um número, um sim ou não, ou um código curto. Qualquer outra chave é
recusada na gravação. Assim, senha, código de sessão e número de documento
pessoal não têm por onde entrar. O motivo de um cancelamento, a observação
de uma pessoa de confiança, o motivo de uma contestação, a justificativa da
analista e os valores de uma saída ficam nos registros próprios, fora da
trilha.

## Como o hash é calculado

O conteúdo do registro vira um texto JSON com as chaves em ordem alfabética
e sem espaços. O hash do registro é o SHA-256 do hash anterior, uma quebra
de linha e esse texto. O primeiro registro usa 64 zeros como hash anterior.

Como o hash anterior entra na conta, mudar um registro antigo muda o hash
dele, e o registro seguinte deixa de apontar para o hash certo.

## O que a verificação acusa

A verificação lê a trilha inteira e não grava nada. Ela roda de duas formas:

```
python manage.py verificar_trilha
```

e na tela do auditor, toda vez que a página abre. O comando termina com erro
quando encontra algum problema.

| Alteração feita direto no banco | Como aparece |
| --- | --- |
| Campo de um registro alterado | O hash do registro não confere |
| Registro alterado e hash recalculado | O elo do registro seguinte não fecha |
| Registro apagado do começo ou do meio | A sequência pula um número |
| Últimos registros apagados | O histórico do pedido tem transição que não está na trilha |
| Histórico do pedido alterado ou apagado | O histórico não bate com a trilha |
| Estado de um pedido alterado | O estado não é o da última transição registrada |

## Para ver funcionando

Abra o banco, pelo `python manage.py dbshell` ou pelo pgAdmin, anote o valor
atual e altere um registro:

```
SELECT papel FROM cartorio_registroauditoria WHERE sequencia = 2;
UPDATE cartorio_registroauditoria SET papel = 'analista' WHERE sequencia = 2;
```

Depois rode `python manage.py verificar_trilha`, ou abra a tela do auditor: o
registro 2 aparece como alterado. Para desfazer, grave de volta o valor que
você anotou.

## Banco que já tinha casos

Em um banco criado antes de a trilha existir, as transições antigas estão no
histórico dos pedidos e não estão na trilha. O comando abaixo grava essas
transições na trilha, uma única vez:

```
python manage.py importar_historico
```

## Limites

- O hash usa SHA-256 sem chave secreta, para qualquer pessoa conseguir
  refazer a conta. Por isso, quem tiver acesso total ao banco consegue
  reescrever a cadeia inteira a partir de um ponto, junto com o histórico.
  A defesa contra isso é guardar o último hash fora do sistema, de tempos em
  tempos: o comando e a tela mostram esse hash.
- O bloqueio de edição e exclusão vale para o sistema. O banco de dados em si
  não impede um `UPDATE` feito por um administrador; a trilha existe para que
  essa alteração não passe despercebida.
- A trilha é uma cadeia só para o sistema inteiro. Duas gravações ao mesmo
  tempo entram em fila, uma depois da outra.
- Em modo de demonstração, o botão "Reiniciar a demonstração" apaga a trilha
  junto com os casos, e a cadeia recomeça. Com `MODO_DEMONSTRACAO` em `False`,
  essa função não existe.

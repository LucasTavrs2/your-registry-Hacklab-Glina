# Permissões por papel

Cada ação do sistema só pode ser feita pelo papel certo, e a conferência é
feita no servidor. Esconder um botão não protege nada: quem digita o endereço
direto, ou envia um formulário montado à mão, recebe a recusa do servidor.

A matriz está em `cartorio/papeis.py`. As 14 transições saem da coluna "quem
dispara" da tabela de [estados.md](estados.md), então a matriz não tem como
divergir da tabela de estados.

## Matriz de papel e ação

| Ação | Titular | Beneficiário | Representante | Pessoa de confiança | Assessor | Analista | Auditor | Sistema |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Comunicar o evento |  | sim | sim |  | sim |  |  |  |
| Começar a prova de identidade |  | sim | sim |  |  |  |  |  |
| Concluir envio de documentos |  | sim | sim |  |  |  |  |  |
| Confirmar o evento |  |  |  | sim |  |  |  |  |
| Parecer pede documentos |  |  |  |  |  |  |  | sim |
| Registrar revisão |  |  |  |  |  | sim |  |  |
| Parecer aprova |  |  |  |  |  |  |  | sim |
| Parecer nega |  |  |  |  |  |  |  | sim |
| Contestar |  | sim | sim |  | sim |  |  |  |
| Prazo vence |  |  |  |  |  |  |  | sim |
| Rejeitar a contestação |  |  |  |  |  | sim |  |  |
| Aceitar a contestação |  |  |  |  |  | sim |  |  |
| Escolher portabilidade ou resgate |  | sim | sim |  |  |  |  |  |
| Cancelar o caso | sim |  |  |  |  | sim |  |  |
| Alterar o cadastro de beneficiários | sim |  |  |  |  |  |  |  |
| Enviar documento |  | sim | sim |  |  |  |  |  |
| Responder ao pedido de confirmação |  |  |  | sim |  |  |  |  |
| Emitir parecer |  |  |  |  |  |  |  | sim |
| Liquidar a saída (simulado) |  |  |  |  |  |  |  | sim |
| Fazer a prova de vida (simulada) | sim |  |  |  |  |  |  |  |
| Cadastrar o representante do pedido |  |  |  |  | sim |  |  |  |
| Adiantar o relógio de teste (simulado) |  |  |  |  | sim | sim |  |  |
| Ver todos os casos |  |  |  |  | sim | sim | sim |  |
| Ver a caixa de saída simulada |  |  |  |  | sim | sim | sim |  |
| Ver a trilha de auditoria |  |  |  |  |  |  | sim |  |

O que não está na matriz, ninguém faz. Uma conta sem papel, como a de
administração, não faz nenhuma destas ações.

O relógio de teste só existe em modo de demonstração e só para perfis
fictícios. O reinício da demonstração fica fora da matriz: é aberto a qualquer
visitante, como a tela de entrada, e também só existe em modo de demonstração
(ver [estados.md](estados.md)).

## Papel e vínculo

Ter o papel certo é só a primeira conferência. A segunda é o vínculo com o
caso, conferido em `cartorio/pedidos.py`:

- Beneficiário e representante só agem no pedido pelo qual respondem. No
  pedido de outro beneficiário do mesmo caso, só podem contestar, e só dentro
  do prazo. Um representante de dois beneficiários do mesmo caso não contesta
  o pedido pelo qual responde.
- O representante cadastrado em um pedido pelo assessor responde por esse
  pedido, como o representante legal indicado no cadastro.
- Pessoa de confiança só responde nos casos de quem a indicou.
- O titular só cancela o próprio caso, depois da prova de vida, e só altera
  o próprio cadastro. A analista cancela qualquer caso, com motivo.
- Assessor, analista e auditor acompanham todos os casos.

As duas conferências valem juntas. Um vínculo gravado com o papel errado, por
exemplo um assessor ligado a um beneficiário, não libera a ação.

## Separação de funções

Quem pede não confirma, e quem confirma não executa:

- Quem comunicou o falecimento não pode confirmá-lo.
- Beneficiário e representante do caso não confirmam o falecimento, porque
  têm a receber.
- Quem respondeu sobre o falecimento não executa a saída de um pedido.
- O analista revisa e decide contestações, mas não comunica, não confirma e
  não escolhe a saída.
- Quem vai receber não se indica sozinho: o representante de um pedido é
  cadastrado pelo assessor, e quem aprova depois continua sendo o motor.
- O auditor só lê.
- Aprovar, negar e pedir documentos são ações do sistema, pelo motor de
  regras. Nenhuma pessoa faz essas ações.

O cadastro já impede as combinações acima: uma pessoa de confiança não pode
ser beneficiária, e cada perfil tem um papel só. As conferências existem para
valer mesmo que um dado chegue errado ao banco.

## O que a pessoa vê quando é recusada

| Situação | Resposta |
| --- | --- |
| Não entrou com um perfil | Vai para a tela de entrada |
| Entrou, mas o papel não abre aquela tela | Erro 403 |
| Entrou, mas não tem vínculo com o caso ou o pedido | "Não encontrado" (404), para a página não confirmar que o caso existe |

## Recusas na trilha de auditoria

Toda recusa a quem já entrou com um perfil vira um registro "Acesso negado"
na [trilha de auditoria](auditoria.md), com o perfil, o papel, a tela ou ação
tentada e, quando houver, o caso e o pedido. O auditor vê essas tentativas na
tela da trilha.

## Testes

- `tests/test_papeis.py` confere a matriz inteira, sem banco.
- `tests/test_permissoes.py` tem um teste de acesso negado para cada um dos
  sete papéis, chamando as funções do sistema direto, sem passar pela tela.
  Também abre cada tela protegida com cada papel e compara com a matriz.

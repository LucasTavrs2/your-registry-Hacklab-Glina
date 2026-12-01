# Telas do protótipo

O protótipo navegável é o próprio sistema, publicado em <https://your-registry-hacklab-glina.onrender.com>.
Não precisa de conta nem de senha: escolha um perfil na entrada e siga o
roteiro que aparece ao lado. As pessoas, os países e as regras são fictícios.

Esta página reúne as 61 telas, na ordem em que aparecem em cada fluxo, no
computador (1440 px de largura) e no celular (390 px). Clique em uma imagem
para vê-la inteira. A jornada completa está em [jornada.md](jornada.md) e a
organização do código em [arquitetura.md](arquitetura.md).

A equipe da estrutura usa o Painel da Instituição, com a barra lateral
escura. Clientes e família usam o Portal de Sucessão, com a barra verde no
alto. As cores, as letras e os componentes são os mesmos nos dois.

As imagens foram geradas dos mesmos arquivos de tela do sistema
(`cartorio/templates/`), com os dados fictícios da demonstração. Algumas
telas aparecem com uma recusa de propósito, para mostrar a mensagem de erro.

## Fluxos

1. [Entrada, sem senha](#1-entrada-sem-senha) (5 telas)
2. [O titular cuida do cadastro](#2-o-titular-cuida-do-cadastro) (7 telas)
3. [O assessor comunica o falecimento](#3-o-assessor-comunica-o-falecimento) (4 telas)
4. [O beneficiário recebe o aviso e prova quem é](#4-o-beneficiário-recebe-o-aviso-e-prova-quem-é) (4 telas)
5. [As pessoas de confiança confirmam](#5-as-pessoas-de-confiança-confirmam) (3 telas)
6. [O parecer do motor de regras](#6-o-parecer-do-motor-de-regras) (2 telas)
7. [Prazo de contestação](#7-prazo-de-contestação) (7 telas)
8. [Escolha da saída](#8-escolha-da-saída) (5 telas)
9. [Comunicação errada: prova de vida e cancelamento](#9-comunicação-errada-prova-de-vida-e-cancelamento) (9 telas)
10. [Quando as pessoas de confiança não bastam](#10-quando-as-pessoas-de-confiança-não-bastam) (5 telas)
11. [Representante do pedido](#11-representante-do-pedido) (4 telas)
12. [O auditor confere a trilha](#12-o-auditor-confere-a-trilha) (4 telas)
13. [Reinício da demonstração](#13-reinício-da-demonstração) (2 telas)

## 1. Entrada, sem senha

A porta de entrada separa as duas áreas. Em cada uma, a pessoa escolhe um papel e depois um perfil fictício. Não há cadastro nem senha.

### Por onde você quer entrar?

**Quem vê:** Qualquer pessoa. **Endereço:** `/`

A escolha entre o Portal de Sucessão e o Painel da Instituição. Ao lado, o roteiro para ver o fluxo completo e o que fazer quando a comunicação está errada.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/entrada-computador.png"><img src="telas/entrada-computador.png" width="600" alt="Por onde você quer entrar?, no computador"></a></td>
<td valign="top"><a href="telas/entrada-celular.png"><img src="telas/entrada-celular.png" width="170" alt="Por onde você quer entrar?, no celular"></a></td>
</tr>
</table>

### Portal de Sucessão: os papéis

**Quem vê:** Qualquer pessoa. **Endereço:** `/perfis/?area=portal`

Os quatro papéis de clientes e família, já com a barra verde do portal.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/inicio-portal-computador.png"><img src="telas/inicio-portal-computador.png" width="600" alt="Portal de Sucessão: os papéis, no computador"></a></td>
<td valign="top"><a href="telas/inicio-portal-celular.png"><img src="telas/inicio-portal-celular.png" width="170" alt="Portal de Sucessão: os papéis, no celular"></a></td>
</tr>
</table>

### Painel da Instituição: os papéis

**Quem vê:** Qualquer pessoa. **Endereço:** `/perfis/?area=instituicao`

Os três papéis da equipe. Como cada um tem uma pessoa só, o botão de entrar já aparece.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/inicio-instituicao-computador.png"><img src="telas/inicio-instituicao-computador.png" width="600" alt="Painel da Instituição: os papéis, no computador"></a></td>
<td valign="top"><a href="telas/inicio-instituicao-celular.png"><img src="telas/inicio-instituicao-celular.png" width="170" alt="Painel da Instituição: os papéis, no celular"></a></td>
</tr>
</table>

### As pessoas de um papel

**Quem vê:** Qualquer pessoa. **Endereço:** `/perfis/?papel=…`

Depois do papel, a lista das pessoas fictícias daquele papel. Os dois avisos no alto aparecem quando a página ficou desatualizada e quando ainda há outro perfil em uso.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/inicio-papel-computador.png"><img src="telas/inicio-papel-computador.png" width="600" alt="As pessoas de um papel, no computador"></a></td>
<td valign="top"><a href="telas/inicio-papel-celular.png"><img src="telas/inicio-papel-celular.png" width="170" alt="As pessoas de um papel, no celular"></a></td>
</tr>
</table>

### Todos os perfis de uma vez

**Quem vê:** Qualquer pessoa. **Endereço:** `/perfis/`

Os sete papéis na mesma tela. É para onde a troca de perfil leva, porque o roteiro passa pelas duas áreas.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/inicio-computador.png"><img src="telas/inicio-computador.png" width="600" alt="Todos os perfis de uma vez, no computador"></a></td>
<td valign="top"><a href="telas/inicio-celular.png"><img src="telas/inicio-celular.png" width="170" alt="Todos os perfis de uma vez, no celular"></a></td>
</tr>
</table>

## 2. O titular cuida do cadastro

O titular indica os beneficiários, os percentuais e as pessoas de confiança. Cada alteração cria uma versão nova, e as anteriores ficam guardadas.

### Meu cadastro de beneficiários

**Quem vê:** Titular (Helena). **Endereço:** `/cadastro/`

A posição no investimento, a versão vigente e o histórico de versões, com o motivo de cada uma.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/cadastro-computador.png"><img src="telas/cadastro-computador.png" width="600" alt="Meu cadastro de beneficiários, no computador"></a></td>
<td valign="top"><a href="telas/cadastro-celular.png"><img src="telas/cadastro-celular.png" width="170" alt="Meu cadastro de beneficiários, no celular"></a></td>
</tr>
</table>

### Alterar o cadastro

**Quem vê:** Titular (Helena). **Endereço:** `/cadastro/alterar/`

O formulário de uma nova versão. A tela mostra a recusa quando os percentuais não somam 100%.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/cadastro-editar-computador.png"><img src="telas/cadastro-editar-computador.png" width="600" alt="Alterar o cadastro, no computador"></a></td>
<td valign="top"><a href="telas/cadastro-editar-celular.png"><img src="telas/cadastro-editar-celular.png" width="170" alt="Alterar o cadastro, no celular"></a></td>
</tr>
</table>

### Uma versão anterior

**Quem vê:** Titular (Helena). **Endereço:** `/cadastro/versao/1/`

Uma versão substituída continua disponível para consulta e não pode ser alterada.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/cadastro-versao-computador.png"><img src="telas/cadastro-versao-computador.png" width="600" alt="Uma versão anterior, no computador"></a></td>
<td valign="top"><a href="telas/cadastro-versao-celular.png"><img src="telas/cadastro-versao-celular.png" width="170" alt="Uma versão anterior, no celular"></a></td>
</tr>
</table>

### Cadastro com um caso aberto

**Quem vê:** Titular (Helena). **Endereço:** `/cadastro/`

Quando existe um caso aberto em nome do titular, o aviso no alto explica o que isso significa. Cada beneficiário tem o link para revogar a indicação.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/cadastro-revogar-computador.png"><img src="telas/cadastro-revogar-computador.png" width="600" alt="Cadastro com um caso aberto, no computador"></a></td>
<td valign="top"><a href="telas/cadastro-revogar-celular.png"><img src="telas/cadastro-revogar-celular.png" width="170" alt="Cadastro com um caso aberto, no celular"></a></td>
</tr>
</table>

### Revogar uma indicação

**Quem vê:** Titular (Helena). **Endereço:** `/cadastro/alterar/?revogar=…`

O formulário já vem sem a pessoa revogada. A revogação só é aceita com o motivo.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/cadastro-editar-revogando-computador.png"><img src="telas/cadastro-editar-revogando-computador.png" width="600" alt="Revogar uma indicação, no computador"></a></td>
<td valign="top"><a href="telas/cadastro-editar-revogando-celular.png"><img src="telas/cadastro-editar-revogando-celular.png" width="170" alt="Revogar uma indicação, no celular"></a></td>
</tr>
</table>

### Trocar pessoas de confiança

**Quem vê:** Titular (Helena). **Endereço:** `/cadastro/confianca/`

A troca das pessoas de confiança sem mexer nos beneficiários. Também exige o motivo.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/cadastro-confianca-computador.png"><img src="telas/cadastro-confianca-computador.png" width="600" alt="Trocar pessoas de confiança, no computador"></a></td>
<td valign="top"><a href="telas/cadastro-confianca-celular.png"><img src="telas/cadastro-confianca-celular.png" width="170" alt="Trocar pessoas de confiança, no celular"></a></td>
</tr>
</table>

### Histórico com revogação e troca

**Quem vê:** Titular (Helena). **Endereço:** `/cadastro/`

O histórico diz, em cada versão, quem foi revogado e que pessoa de confiança entrou ou saiu.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/cadastro-historico-troca-computador.png"><img src="telas/cadastro-historico-troca-computador.png" width="600" alt="Histórico com revogação e troca, no computador"></a></td>
<td valign="top"><a href="telas/cadastro-historico-troca-celular.png"><img src="telas/cadastro-historico-troca-celular.png" width="170" alt="Histórico com revogação e troca, no celular"></a></td>
</tr>
</table>

## 3. O assessor comunica o falecimento

O caso começa com a comunicação. A informação ainda vai ser confirmada pelas pessoas de confiança.

### Painel do assessor

**Quem vê:** Assessor (Renato). **Endereço:** `/painel/`

O que o assessor pode fazer: acompanhar os casos, ler a caixa de saída simulada e comunicar um falecimento.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/painel-renato-computador.png"><img src="telas/painel-renato-computador.png" width="600" alt="Painel do assessor, no computador"></a></td>
<td valign="top"><a href="telas/painel-renato-celular.png"><img src="telas/painel-renato-celular.png" width="170" alt="Painel do assessor, no celular"></a></td>
</tr>
</table>

### Comunicar um falecimento

**Quem vê:** Assessor (Renato). **Endereço:** `/comunicar/`

A escolha do titular, o relato opcional e a declaração de veracidade. A tela mostra a recusa quando a declaração não foi marcada.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/comunicar-computador.png"><img src="telas/comunicar-computador.png" width="600" alt="Comunicar um falecimento, no computador"></a></td>
<td valign="top"><a href="telas/comunicar-celular.png"><img src="telas/comunicar-celular.png" width="170" alt="Comunicar um falecimento, no celular"></a></td>
</tr>
</table>

### Lista de casos

**Quem vê:** Assessor (Renato). **Endereço:** `/casos/`

Todos os casos, com o estado do pedido de cada beneficiário e a situação do caso.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/casos-computador.png"><img src="telas/casos-computador.png" width="600" alt="Lista de casos, no computador"></a></td>
<td valign="top"><a href="telas/casos-celular.png"><img src="telas/casos-celular.png" width="170" alt="Lista de casos, no celular"></a></td>
</tr>
</table>

### Caixa de saída simulada

**Quem vê:** Assessor (Renato). **Endereço:** `/caixa-de-saida/`

O registro do que seria enviado por e-mail ou celular. Nenhuma mensagem sai do sistema.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/caixa-saida-computador.png"><img src="telas/caixa-saida-computador.png" width="600" alt="Caixa de saída simulada, no computador"></a></td>
<td valign="top"><a href="telas/caixa-saida-celular.png"><img src="telas/caixa-saida-celular.png" width="170" alt="Caixa de saída simulada, no celular"></a></td>
</tr>
</table>

## 4. O beneficiário recebe o aviso e prova quem é

A pessoa pode nunca ter ouvido falar do investimento. Por isso o aviso não pede nada, e a primeira página explica o que está acontecendo.

### Recebi um aviso

**Quem vê:** Qualquer pessoa. **Endereço:** `/recebi-um-aviso/`

O que está acontecendo, o que vai ser pedido e o que nunca é pedido: senha, transferência ou pressa.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/recebi-aviso-computador.png"><img src="telas/recebi-aviso-computador.png" width="600" alt="Recebi um aviso, no computador"></a></td>
<td valign="top"><a href="telas/recebi-aviso-celular.png"><img src="telas/recebi-aviso-celular.png" width="170" alt="Recebi um aviso, no celular"></a></td>
</tr>
</table>

### Painel da beneficiária

**Quem vê:** Beneficiária (Marina). **Endereço:** `/painel/`

O aviso recebido e o que ela pode fazer. A faixa azul confirma a troca de perfil.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/painel-marina-computador.png"><img src="telas/painel-marina-computador.png" width="600" alt="Painel da beneficiária, no computador"></a></td>
<td valign="top"><a href="telas/painel-marina-celular.png"><img src="telas/painel-marina-celular.png" width="170" alt="Painel da beneficiária, no celular"></a></td>
</tr>
</table>

### Seu aviso: primeiro passo

**Quem vê:** Beneficiária (Marina). **Endereço:** `/caso/CASO-…/`

O pedido dela, as seis etapas e o primeiro passo: provar a identidade, quando se sentir à vontade.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/caso-marina-inicio-computador.png"><img src="telas/caso-marina-inicio-computador.png" width="600" alt="Seu aviso: primeiro passo, no computador"></a></td>
<td valign="top"><a href="telas/caso-marina-inicio-celular.png"><img src="telas/caso-marina-inicio-celular.png" width="170" alt="Seu aviso: primeiro passo, no celular"></a></td>
</tr>
</table>

### Prova de identidade e documentos

**Quem vê:** Beneficiária (Marina). **Endereço:** `/caso/CASO-…/pedido/…/verificacao/`

Os documentos exigidos, cada um com a regra que o pede. O envio e a prova facial são simulados.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/verificacao-computador.png"><img src="telas/verificacao-computador.png" width="600" alt="Prova de identidade e documentos, no computador"></a></td>
<td valign="top"><a href="telas/verificacao-celular.png"><img src="telas/verificacao-celular.png" width="170" alt="Prova de identidade e documentos, no celular"></a></td>
</tr>
</table>

## 5. As pessoas de confiança confirmam

Cada pessoa de confiança responde em separado e não vê a resposta das outras.

### Painel da pessoa de confiança

**Quem vê:** Pessoa de confiança (Otávio). **Endereço:** `/painel/`

O pedido de confirmação aguardando resposta e a mensagem recebida.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/painel-otavio-computador.png"><img src="telas/painel-otavio-computador.png" width="600" alt="Painel da pessoa de confiança, no computador"></a></td>
<td valign="top"><a href="telas/painel-otavio-celular.png"><img src="telas/painel-otavio-celular.png" width="170" alt="Painel da pessoa de confiança, no celular"></a></td>
</tr>
</table>

### Responder à confirmação

**Quem vê:** Pessoa de confiança (Otávio). **Endereço:** `/caso/CASO-…/confirmar/`

Por que a resposta é pedida e as duas opções. A tela mostra a recusa quando nenhuma foi escolhida.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/confirmacao-computador.png"><img src="telas/confirmacao-computador.png" width="600" alt="Responder à confirmação, no computador"></a></td>
<td valign="top"><a href="telas/confirmacao-celular.png"><img src="telas/confirmacao-celular.png" width="170" alt="Responder à confirmação, no celular"></a></td>
</tr>
</table>

### Resposta registrada

**Quem vê:** Pessoa de confiança (Otávio). **Endereço:** `/caso/CASO-…/confirmar/`

A resposta fica registrada e não pode ser alterada.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/confirmacao-feita-computador.png"><img src="telas/confirmacao-feita-computador.png" width="600" alt="Resposta registrada, no computador"></a></td>
<td valign="top"><a href="telas/confirmacao-feita-celular.png"><img src="telas/confirmacao-feita-celular.png" width="170" alt="Resposta registrada, no celular"></a></td>
</tr>
</table>

## 6. O parecer do motor de regras

Com os documentos e as confirmações, o motor de regras emite o parecer e cita o item da regra em cada linha.

### Pedido aprovado, com a regra citada

**Quem vê:** Beneficiária (Marina). **Endereço:** `/caso/CASO-…/`

O parecer aprovado: prazo de contestação, forma de recebimento, saídas permitidas e o porquê de cada resultado.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/caso-marina-prazo-computador.png"><img src="telas/caso-marina-prazo-computador.png" width="600" alt="Pedido aprovado, com a regra citada, no computador"></a></td>
<td valign="top"><a href="telas/caso-marina-prazo-celular.png"><img src="telas/caso-marina-prazo-celular.png" width="170" alt="Pedido aprovado, com a regra citada, no celular"></a></td>
</tr>
</table>

### O caso visto pela equipe

**Quem vê:** Analista (Júlia). **Endereço:** `/caso/CASO-…/`

Os pedidos de todos os beneficiários, um parecer com pendências, a revisão da analista, as respostas das pessoas de confiança e as mensagens.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/caso-equipe-computador.png"><img src="telas/caso-equipe-computador.png" width="600" alt="O caso visto pela equipe, no computador"></a></td>
<td valign="top"><a href="telas/caso-equipe-celular.png"><img src="telas/caso-equipe-celular.png" width="170" alt="O caso visto pela equipe, no celular"></a></td>
</tr>
</table>

## 7. Prazo de contestação

Depois de aprovado, o pedido espera o prazo do país. Outro beneficiário do caso ou o assessor pode contestar, e a analista decide.

### Prazo correndo e relógio de teste

**Quem vê:** Assessor (Renato). **Endereço:** `/caso/CASO-…/`

Até que dia o pedido pode ser contestado. O relógio de teste, marcado como simulado, adianta a data do caso para a demonstração.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/caso-renato-prazo-computador.png"><img src="telas/caso-renato-prazo-computador.png" width="600" alt="Prazo correndo e relógio de teste, no computador"></a></td>
<td valign="top"><a href="telas/caso-renato-prazo-celular.png"><img src="telas/caso-renato-prazo-celular.png" width="170" alt="Prazo correndo e relógio de teste, no celular"></a></td>
</tr>
</table>

### Pedidos de outros beneficiários

**Quem vê:** Representante legal (Bruno). **Endereço:** `/caso/CASO-…/`

Quem responde por um pedido vê que existe o pedido de outro beneficiário e pode contestá-lo, sem ver os dados dele.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/caso-bruno-outros-computador.png"><img src="telas/caso-bruno-outros-computador.png" width="600" alt="Pedidos de outros beneficiários, no computador"></a></td>
<td valign="top"><a href="telas/caso-bruno-outros-celular.png"><img src="telas/caso-bruno-outros-celular.png" width="170" alt="Pedidos de outros beneficiários, no celular"></a></td>
</tr>
</table>

### Contestar um pedido

**Quem vê:** Representante legal (Bruno). **Endereço:** `/caso/CASO-…/pedido/…/contestar/`

O motivo e a declaração. A tela mostra a recusa quando a declaração não foi marcada.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/contestar-computador.png"><img src="telas/contestar-computador.png" width="600" alt="Contestar um pedido, no computador"></a></td>
<td valign="top"><a href="telas/contestar-celular.png"><img src="telas/contestar-celular.png" width="170" alt="Contestar um pedido, no celular"></a></td>
</tr>
</table>

### Contestações aguardando decisão

**Quem vê:** Analista (Júlia). **Endereço:** `/painel/`

O painel da analista lista os pedidos contestados.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/painel-julia-computador.png"><img src="telas/painel-julia-computador.png" width="600" alt="Contestações aguardando decisão, no computador"></a></td>
<td valign="top"><a href="telas/painel-julia-celular.png"><img src="telas/painel-julia-celular.png" width="170" alt="Contestações aguardando decisão, no celular"></a></td>
</tr>
</table>

### Decidir a contestação

**Quem vê:** Analista (Júlia). **Endereço:** `/caso/CASO-…/`

A analista lê o motivo e aceita ou rejeita a contestação, sempre com justificativa.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/caso-julia-decidir-computador.png"><img src="telas/caso-julia-decidir-computador.png" width="600" alt="Decidir a contestação, no computador"></a></td>
<td valign="top"><a href="telas/caso-julia-decidir-celular.png"><img src="telas/caso-julia-decidir-celular.png" width="170" alt="Decidir a contestação, no celular"></a></td>
</tr>
</table>

### A decisão vista pela beneficiária

**Quem vê:** Beneficiária (Marina). **Endereço:** `/caso/CASO-…/`

A contestação foi rejeitada e o pedido segue para a escolha da saída. Ela vê a decisão e a justificativa.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/caso-marina-decidido-computador.png"><img src="telas/caso-marina-decidido-computador.png" width="600" alt="A decisão vista pela beneficiária, no computador"></a></td>
<td valign="top"><a href="telas/caso-marina-decidido-celular.png"><img src="telas/caso-marina-decidido-celular.png" width="170" alt="A decisão vista pela beneficiária, no celular"></a></td>
</tr>
</table>

### A decisão vista por quem contestou

**Quem vê:** Representante legal (Bruno). **Endereço:** `/caso/CASO-…/`

Quem contestou acompanha a decisão e a justificativa da analista.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/caso-bruno-contestou-computador.png"><img src="telas/caso-bruno-contestou-computador.png" width="600" alt="A decisão vista por quem contestou, no computador"></a></td>
<td valign="top"><a href="telas/caso-bruno-contestou-celular.png"><img src="telas/caso-bruno-contestou-celular.png" width="170" alt="A decisão vista por quem contestou, no celular"></a></td>
</tr>
</table>

## 8. Escolha da saída

Com o pedido liberado, o responsável escolhe entre portabilidade e resgate. O sistema mostra a conta e não recomenda nenhuma das duas.

### Pedido liberado

**Quem vê:** Beneficiária (Marina). **Endereço:** `/caso/CASO-…/`

As etapas chegaram à escolha. O botão leva às contas de cada saída.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/caso-marina-escolher-computador.png"><img src="telas/caso-marina-escolher-computador.png" width="600" alt="Pedido liberado, no computador"></a></td>
<td valign="top"><a href="telas/caso-marina-escolher-celular.png"><img src="telas/caso-marina-escolher-celular.png" width="170" alt="Pedido liberado, no celular"></a></td>
</tr>
</table>

### Portabilidade ou resgate, com a conta

**Quem vê:** Beneficiária (Marina). **Endereço:** `/caso/CASO-…/pedido/…/saida/`

A portabilidade sem penalidade e o resgate com a penalidade explicada linha por linha, com a regra citada.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/saida-marina-computador.png"><img src="telas/saida-marina-computador.png" width="600" alt="Portabilidade ou resgate, com a conta, no computador"></a></td>
<td valign="top"><a href="telas/saida-marina-celular.png"><img src="telas/saida-marina-celular.png" width="170" alt="Portabilidade ou resgate, com a conta, no celular"></a></td>
</tr>
</table>

### Saída de um beneficiário menor

**Quem vê:** Representante legal (Bruno). **Endereço:** `/caso/CASO-…/pedido/…/saida/`

O parecer só permite a portabilidade para o menor, e a tela diz por que o resgate não está disponível.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/saida-caio-computador.png"><img src="telas/saida-caio-computador.png" width="600" alt="Saída de um beneficiário menor, no computador"></a></td>
<td valign="top"><a href="telas/saida-caio-celular.png"><img src="telas/saida-caio-celular.png" width="170" alt="Saída de um beneficiário menor, no celular"></a></td>
</tr>
</table>

### Saída executada

**Quem vê:** Beneficiária (Marina). **Endereço:** `/caso/CASO-…/`

O pedido concluído, com a saída escolhida e a conta feita no dia da escolha. A liquidação é simulada.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/caso-marina-executado-computador.png"><img src="telas/caso-marina-executado-computador.png" width="600" alt="Saída executada, no computador"></a></td>
<td valign="top"><a href="telas/caso-marina-executado-celular.png"><img src="telas/caso-marina-executado-celular.png" width="170" alt="Saída executada, no celular"></a></td>
</tr>
</table>

### Saída executada, vista pela equipe

**Quem vê:** Assessor (Renato). **Endereço:** `/caso/CASO-…/`

O mesmo pedido no acompanhamento da equipe.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/caso-equipe-executado-computador.png"><img src="telas/caso-equipe-executado-computador.png" width="600" alt="Saída executada, vista pela equipe, no computador"></a></td>
<td valign="top"><a href="telas/caso-equipe-executado-celular.png"><img src="telas/caso-equipe-executado-celular.png" width="170" alt="Saída executada, vista pela equipe, no celular"></a></td>
</tr>
</table>

## 9. Comunicação errada: prova de vida e cancelamento

Se o titular está vivo, ele mesmo cancela o caso depois da prova de vida. A analista também pode cancelar, com motivo.

### Um caso foi aberto em seu nome

**Quem vê:** Titular (Helena). **Endereço:** `/painel/`

O painel do titular avisa do caso aberto e leva à prova de vida.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/painel-helena-caso-computador.png"><img src="telas/painel-helena-caso-computador.png" width="600" alt="Um caso foi aberto em seu nome, no computador"></a></td>
<td valign="top"><a href="telas/painel-helena-caso-celular.png"><img src="telas/painel-helena-caso-celular.png" width="170" alt="Um caso foi aberto em seu nome, no celular"></a></td>
</tr>
</table>

### Prova de vida

**Quem vê:** Titular (Helena). **Endereço:** `/caso/CASO-…/prova-de-vida/`

Em que ponto o caso está e o que acontece ao cancelar. A prova de vida é simulada e vem com o motivo do cancelamento.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/prova-de-vida-computador.png"><img src="telas/prova-de-vida-computador.png" width="600" alt="Prova de vida, no computador"></a></td>
<td valign="top"><a href="telas/prova-de-vida-celular.png"><img src="telas/prova-de-vida-celular.png" width="170" alt="Prova de vida, no celular"></a></td>
</tr>
</table>

### Prova de vida com um pedido já executado

**Quem vê:** Titular (Helena). **Endereço:** `/caso/CASO-…/prova-de-vida/`

A tela avisa que um pedido já executado não muda com o cancelamento e recusa o envio sem a prova de vida marcada.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/prova-de-vida-erro-computador.png"><img src="telas/prova-de-vida-erro-computador.png" width="600" alt="Prova de vida com um pedido já executado, no computador"></a></td>
<td valign="top"><a href="telas/prova-de-vida-erro-celular.png"><img src="telas/prova-de-vida-erro-celular.png" width="170" alt="Prova de vida com um pedido já executado, no celular"></a></td>
</tr>
</table>

### Caso cancelado pelo titular

**Quem vê:** Titular (Helena). **Endereço:** `/caso/CASO-…/prova-de-vida/`

A confirmação do cancelamento. O cadastro de beneficiários continua valendo.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/prova-de-vida-cancelado-computador.png"><img src="telas/prova-de-vida-cancelado-computador.png" width="600" alt="Caso cancelado pelo titular, no computador"></a></td>
<td valign="top"><a href="telas/prova-de-vida-cancelado-celular.png"><img src="telas/prova-de-vida-cancelado-celular.png" width="170" alt="Caso cancelado pelo titular, no celular"></a></td>
</tr>
</table>

### O cancelamento no caso

**Quem vê:** Analista (Júlia). **Endereço:** `/caso/CASO-…/`

A analista tem, no caso, o cartão para cancelar quando a comunicação não se sustenta.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/caso-julia-cancelar-computador.png"><img src="telas/caso-julia-cancelar-computador.png" width="600" alt="O cancelamento no caso, no computador"></a></td>
<td valign="top"><a href="telas/caso-julia-cancelar-celular.png"><img src="telas/caso-julia-cancelar-celular.png" width="170" alt="O cancelamento no caso, no celular"></a></td>
</tr>
</table>

### Cancelar o caso

**Quem vê:** Analista (Júlia). **Endereço:** `/caso/CASO-…/cancelar/`

O que acontece com cada pedido, o motivo e a declaração. A tela mostra a recusa quando a declaração não foi marcada.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/cancelar-computador.png"><img src="telas/cancelar-computador.png" width="600" alt="Cancelar o caso, no computador"></a></td>
<td valign="top"><a href="telas/cancelar-celular.png"><img src="telas/cancelar-celular.png" width="170" alt="Cancelar o caso, no celular"></a></td>
</tr>
</table>

### Caso cancelado, visto pela equipe

**Quem vê:** Assessor (Renato). **Endereço:** `/caso/CASO-…/`

Os pedidos encerrados, quem cancelou, o motivo e a prova de vida registrada.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/caso-equipe-cancelado-computador.png"><img src="telas/caso-equipe-cancelado-computador.png" width="600" alt="Caso cancelado, visto pela equipe, no computador"></a></td>
<td valign="top"><a href="telas/caso-equipe-cancelado-celular.png"><img src="telas/caso-equipe-cancelado-celular.png" width="170" alt="Caso cancelado, visto pela equipe, no celular"></a></td>
</tr>
</table>

### Caso cancelado, visto pela beneficiária

**Quem vê:** Beneficiária (Marina). **Endereço:** `/caso/CASO-…/`

Ela sabe que o caso foi cancelado e que nada foi liberado. O motivo não é mostrado a ela.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/caso-marina-cancelado-computador.png"><img src="telas/caso-marina-cancelado-computador.png" width="600" alt="Caso cancelado, visto pela beneficiária, no computador"></a></td>
<td valign="top"><a href="telas/caso-marina-cancelado-celular.png"><img src="telas/caso-marina-cancelado-celular.png" width="170" alt="Caso cancelado, visto pela beneficiária, no celular"></a></td>
</tr>
</table>

### Aviso do cancelamento

**Quem vê:** Beneficiária (Marina). **Endereço:** `/painel/`

O aviso do cancelamento chega pelo mesmo caminho do primeiro aviso, sem o motivo.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/painel-marina-cancelado-computador.png"><img src="telas/painel-marina-cancelado-computador.png" width="600" alt="Aviso do cancelamento, no computador"></a></td>
<td valign="top"><a href="telas/painel-marina-cancelado-celular.png"><img src="telas/painel-marina-cancelado-celular.png" width="170" alt="Aviso do cancelamento, no celular"></a></td>
</tr>
</table>

## 10. Quando as pessoas de confiança não bastam

Se as respostas negativas tornam a confirmação impossível, a equipe é avisada. A analista cancela o caso com motivo; a equipe nunca indica outras pessoas.

### Casos sem confirmação possível

**Quem vê:** Analista (Júlia). **Endereço:** `/painel/`

O painel da analista lista os casos em que a confirmação não é mais possível.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/painel-julia-sem-confirmacao-computador.png"><img src="telas/painel-julia-sem-confirmacao-computador.png" width="600" alt="Casos sem confirmação possível, no computador"></a></td>
<td valign="top"><a href="telas/painel-julia-sem-confirmacao-celular.png"><img src="telas/painel-julia-sem-confirmacao-celular.png" width="170" alt="Casos sem confirmação possível, no celular"></a></td>
</tr>
</table>

### O alerta no caso

**Quem vê:** Analista (Júlia). **Endereço:** `/caso/CASO-…/`

O caso mostra quais pedidos ficaram sem confirmação possível e o caminho para cancelar.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/caso-julia-sem-confirmacao-computador.png"><img src="telas/caso-julia-sem-confirmacao-computador.png" width="600" alt="O alerta no caso, no computador"></a></td>
<td valign="top"><a href="telas/caso-julia-sem-confirmacao-celular.png"><img src="telas/caso-julia-sem-confirmacao-celular.png" width="170" alt="O alerta no caso, no celular"></a></td>
</tr>
</table>

### Cancelar por falta de confirmação

**Quem vê:** Analista (Júlia). **Endereço:** `/caso/CASO-…/cancelar/`

A tela de cancelamento explica que pedidos não têm mais como ser confirmados e quais ainda poderiam seguir.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/cancelar-sem-confirmacao-computador.png"><img src="telas/cancelar-sem-confirmacao-computador.png" width="600" alt="Cancelar por falta de confirmação, no computador"></a></td>
<td valign="top"><a href="telas/cancelar-sem-confirmacao-celular.png"><img src="telas/cancelar-sem-confirmacao-celular.png" width="170" alt="Cancelar por falta de confirmação, no celular"></a></td>
</tr>
</table>

### O que a beneficiária vê

**Quem vê:** Beneficiária (Marina). **Endereço:** `/caso/CASO-…/`

Ela é informada de que as respostas não bastam e de que a equipe vai analisar o caso.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/caso-marina-sem-confirmacao-computador.png"><img src="telas/caso-marina-sem-confirmacao-computador.png" width="600" alt="O que a beneficiária vê, no computador"></a></td>
<td valign="top"><a href="telas/caso-marina-sem-confirmacao-celular.png"><img src="telas/caso-marina-sem-confirmacao-celular.png" width="170" alt="O que a beneficiária vê, no celular"></a></td>
</tr>
</table>

### O que o assessor vê

**Quem vê:** Assessor (Renato). **Endereço:** `/caso/CASO-…/`

O assessor acompanha o caso. O cancelamento cabe à analista.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/caso-renato-sem-confirmacao-computador.png"><img src="telas/caso-renato-sem-confirmacao-computador.png" width="600" alt="O que o assessor vê, no computador"></a></td>
<td valign="top"><a href="telas/caso-renato-sem-confirmacao-celular.png"><img src="telas/caso-renato-sem-confirmacao-celular.png" width="170" alt="O que o assessor vê, no celular"></a></td>
</tr>
</table>

## 11. Representante do pedido

Quando a regra exige representante legal para o menor, ou representante local no recebimento indireto, o assessor cadastra essa pessoa e o motor avalia o pedido de novo.

### Pedidos aguardando representante

**Quem vê:** Assessor (Renato). **Endereço:** `/painel/`

O painel do assessor lista os pedidos cujo parecer pede um representante.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/painel-renato-representante-computador.png"><img src="telas/painel-renato-representante-computador.png" width="600" alt="Pedidos aguardando representante, no computador"></a></td>
<td valign="top"><a href="telas/painel-renato-representante-celular.png"><img src="telas/painel-renato-representante-celular.png" width="170" alt="Pedidos aguardando representante, no celular"></a></td>
</tr>
</table>

### Parecer com pendência de representante

**Quem vê:** Assessor (Renato). **Endereço:** `/caso/CASO-…/`

O parecer diz que falta o representante local, cita a regra e oferece o cadastro.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/caso-renato-falta-representante-computador.png"><img src="telas/caso-renato-falta-representante-computador.png" width="600" alt="Parecer com pendência de representante, no computador"></a></td>
<td valign="top"><a href="telas/caso-renato-falta-representante-celular.png"><img src="telas/caso-renato-falta-representante-celular.png" width="170" alt="Parecer com pendência de representante, no celular"></a></td>
</tr>
</table>

### Cadastrar o representante local

**Quem vê:** Assessor (Renato). **Endereço:** `/caso/CASO-…/pedido/…/representante/`

A escolha do representante, o que acontece ao cadastrar e a declaração. A tela mostra a recusa quando a declaração não foi marcada.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/representante-computador.png"><img src="telas/representante-computador.png" width="600" alt="Cadastrar o representante local, no computador"></a></td>
<td valign="top"><a href="telas/representante-celular.png"><img src="telas/representante-celular.png" width="170" alt="Cadastrar o representante local, no celular"></a></td>
</tr>
</table>

### Pedido aprovado com recebimento indireto

**Quem vê:** Beneficiária (Clara). **Endereço:** `/caso/CASO-…/`

O parecer novo diz quem recebe: a posição fica com o representante local cadastrado.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/caso-clara-aprovada-computador.png"><img src="telas/caso-clara-aprovada-computador.png" width="600" alt="Pedido aprovado com recebimento indireto, no computador"></a></td>
<td valign="top"><a href="telas/caso-clara-aprovada-celular.png"><img src="telas/caso-clara-aprovada-celular.png" width="170" alt="Pedido aprovado com recebimento indireto, no celular"></a></td>
</tr>
</table>

## 12. O auditor confere a trilha

Tudo o que acontece em um caso vira um registro novo na trilha de auditoria. Nenhum registro é editado ou apagado.

### Painel do auditor

**Quem vê:** Auditor (Marcos). **Endereço:** `/painel/`

O auditor consulta os casos, a caixa de saída e a trilha, sem alterar nada.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/painel-marcos-computador.png"><img src="telas/painel-marcos-computador.png" width="600" alt="Painel do auditor, no computador"></a></td>
<td valign="top"><a href="telas/painel-marcos-celular.png"><img src="telas/painel-marcos-celular.png" width="170" alt="Painel do auditor, no celular"></a></td>
</tr>
</table>

### Trilha íntegra

**Quem vê:** Auditor (Marcos). **Endereço:** `/trilha/`

A conferência da cadeia de hash e os registros, do mais novo para o mais antigo.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/trilha-computador.png"><img src="telas/trilha-computador.png" width="600" alt="Trilha íntegra, no computador"></a></td>
<td valign="top"><a href="telas/trilha-celular.png"><img src="telas/trilha-celular.png" width="170" alt="Trilha íntegra, no celular"></a></td>
</tr>
</table>

### Trilha com registro alterado

**Quem vê:** Auditor (Marcos). **Endereço:** `/trilha/`

Quando alguém altera um registro direto no banco, a conferência acusa o problema e aponta o registro.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/trilha-problemas-computador.png"><img src="telas/trilha-problemas-computador.png" width="600" alt="Trilha com registro alterado, no computador"></a></td>
<td valign="top"><a href="telas/trilha-problemas-celular.png"><img src="telas/trilha-problemas-celular.png" width="170" alt="Trilha com registro alterado, no celular"></a></td>
</tr>
</table>

### Trilha sem registros

**Quem vê:** Auditor (Marcos). **Endereço:** `/trilha/`

O estado inicial, antes do primeiro acontecimento.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/trilha-vazia-computador.png"><img src="telas/trilha-vazia-computador.png" width="600" alt="Trilha sem registros, no computador"></a></td>
<td valign="top"><a href="telas/trilha-vazia-celular.png"><img src="telas/trilha-vazia-celular.png" width="170" alt="Trilha sem registros, no celular"></a></td>
</tr>
</table>

## 13. Reinício da demonstração

O link público é usado por várias pessoas. O reinício devolve as duas famílias ao começo do roteiro.

### Reiniciar a demonstração

**Quem vê:** Qualquer pessoa. **Endereço:** `/reiniciar/`

O que é apagado e o que volta, com a confirmação antes de reiniciar.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/reiniciar-computador.png"><img src="telas/reiniciar-computador.png" width="600" alt="Reiniciar a demonstração, no computador"></a></td>
<td valign="top"><a href="telas/reiniciar-celular.png"><img src="telas/reiniciar-celular.png" width="170" alt="Reiniciar a demonstração, no celular"></a></td>
</tr>
</table>

### Demonstração reiniciada

**Quem vê:** Qualquer pessoa. **Endereço:** `/perfis/`

A escolha de perfis confirma que os dados fictícios voltaram ao cadastro inicial.

<table>
<tr><th>Computador</th><th>Celular</th></tr>
<tr>
<td valign="top"><a href="telas/inicio-reiniciada-computador.png"><img src="telas/inicio-reiniciada-computador.png" width="600" alt="Demonstração reiniciada, no computador"></a></td>
<td valign="top"><a href="telas/inicio-reiniciada-celular.png"><img src="telas/inicio-reiniciada-celular.png" width="170" alt="Demonstração reiniciada, no celular"></a></td>
</tr>
</table>

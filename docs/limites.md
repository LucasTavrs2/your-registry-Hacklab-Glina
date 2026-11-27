# O que o sistema resolve e o que continua dependendo da lei

> FICTÍCIO. Este protótipo usa países, pessoas e regras inventados. Nada aqui
> é orientação jurídica nem recomendação de investimento.

A tecnologia organiza o processo de sucessão. Ela não decide a sucessão.

## O que o sistema resolve

| Problema | Como o sistema trata |
| --- | --- |
| Ninguém sabe o que o titular queria | Cadastro de beneficiários com percentuais e instruções, com histórico de cada alteração |
| O beneficiário não sabia do investimento | Aviso com link e código do caso, e um caminho claro do aviso até a escolha final |
| Falta de documento só aparece no fim | O parecer lista, de uma vez, cada pendência e o item da regra que a exige |
| Uma pessoa sozinha consegue disparar a transferência | Duas confirmações de pessoas de confiança distintas, e papéis separados: quem solicita não confirma, quem confirma não executa |
| Cada caso é tratado de um jeito | A regra cadastrada de cada país é aplicada sempre da mesma forma, e o parecer cita país, versão e item |
| Transferência feita cedo demais | Nada é executado antes do parecer aprovado, do prazo de contestação vencido e da escolha do beneficiário |
| Transferência feita duas vezes | A execução acontece no máximo uma vez por pedido, mesmo com pedidos simultâneos |
| Não dá para saber quem fez o quê | Trilha de auditoria só de acréscimo, com hash encadeado |

## O que continua dependendo de lei ou de pessoas

| Questão | Por que o sistema não decide |
| --- | --- |
| Quem é herdeiro por lei | Depende do direito de cada país. O sistema só segue a indicação do titular e a regra cadastrada |
| Qual lei vale quando os países discordam | A regra "mais restritiva, item por item" é uma hipótese do laboratório, não uma norma real |
| Se um documento é autêntico | O sistema confere se o documento exigido foi apresentado, não se ele é verdadeiro |
| Se a pessoa é quem diz ser | A prova facial deste protótipo é simulada |
| Disputas entre as partes | Uma contestação sempre vai para a revisão de uma pessoa |
| Representação de menor de idade | O sistema confere se há um representante cadastrado, não se ele é o representante legal |
| Titular vivo ou evento comunicado por engano | O cancelamento depende de prova de vida e da decisão de uma pessoa |
| Impostos e obrigações fiscais | Fora do escopo |
| Validade jurídica do registro | Um registro digital, mesmo em rede de teste, não substitui cartório, inventário ou decisão judicial |

## O que é simulado neste protótipo

- Prova facial e conferência de documentos.
- Envio de avisos: as mensagens ficam em uma caixa de saída dentro do app.
- Liquidação da portabilidade e do resgate, e a penalidade de saída antecipada.
- A ligação com o mercado secundário do Desafio 9.

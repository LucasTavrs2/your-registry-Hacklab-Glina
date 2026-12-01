# Segurança

> FICTÍCIO. Este é um protótipo de laboratório, com perfis de demonstração
> sem senha. Ele não passou por auditoria de segurança independente.

## Verificações automáticas

A cada push e a cada pull request, o GitHub Actions roda o arquivo
`.github/workflows/verificacoes.yml`:

| Verificação | Ferramenta | O que procura |
| --- | --- | --- |
| Testes | pytest | Os testes do motor e do núcleo, com PostgreSQL |
| Dependências | pip-audit | Falhas conhecidas nas versões do `requirements.txt` |
| Código | Bandit | Padrões de risco em Python, de gravidade média para cima |
| Configuração | `manage.py check --deploy` | Configurações de produção do Django |

No repositório também ficam ligados o CodeQL (análise do código), os alertas
do Dependabot e a detecção de segredos enviados por engano.

Para rodar na sua máquina:

```
pip install bandit pip-audit
pip-audit -r requirements.txt
bandit -r cartorio motor config -ll
python manage.py check --deploy
```

## O que o código já faz

| Risco | Como é tratado |
| --- | --- |
| Ação feita por quem não pode | Papel e vínculo conferidos no servidor a cada ação (ver [permissoes.md](permissoes.md)) |
| Abrir o caso de outra pessoa trocando o endereço | Vínculo conferido em toda página; sem vínculo, a resposta é "não encontrado" |
| Adivinhar o código de um caso | Código sorteado com gerador seguro, sem ordem |
| Formulário forjado por outro site (CSRF) | Código de segurança do Django em toda ação que altera dados |
| Texto digitado virar código na página (XSS) | Os templates escapam todo texto; nenhum conteúdo é marcado como seguro |
| Comando SQL montado com texto do usuário | Só o ORM do Django; o único SQL direto não recebe texto do usuário |
| Arquivo de regra com conteúdo malicioso | Leitura com `yaml.safe_load` |
| Alteração sem rastro | Trilha de auditoria com hash encadeado (ver [auditoria.md](auditoria.md)) |
| Senha, sessão ou documento pessoal em registro | A trilha não tem texto livre e recusa chaves fora da lista |
| Acesso sem criptografia | HTTPS obrigatório, cookies só em HTTPS e HSTS no endereço público |
| Tela de login administrativa aberta na internet | O painel administrativo do Django não é publicado no site |
| Segredo no repositório | Chave e endereço do banco só em variáveis de ambiente |

## Decisões conscientes deste protótipo

- **Entrada sem senha.** O edital exige acesso de teste pronto, sem criar
  conta. Qualquer pessoa com o link entra como qualquer perfil fictício. Em um
  sistema real, cada papel teria autenticação própria, com segundo fator.
- **Entrar e sair não conferem o código de segurança dos formulários.** Os
  perfis são públicos e fictícios, então o código não protegeria nada ali.
  Todas as outras ações conferem.
- **Sem envio de e-mail.** Os avisos às pessoas aparecem só na tela, na caixa
  de saída. Nenhuma mensagem sai do sistema.
- **Banco compartilhado.** Todos os visitantes veem e alteram os mesmos dados
  de demonstração.
- **Prova de vida simulada.** O titular cancela um caso aberto em seu nome
  marcando uma caixa. Com a entrada sem senha, qualquer visitante pode fazer
  isso como o titular fictício. Um sistema real exigiria uma prova de vida
  de verdade, e o registro deixaria de ser marcado como simulado.
- **Reinício e relógio de teste.** Qualquer visitante pode reiniciar os dados
  fictícios, o que apaga também a trilha de auditoria, e a equipe pode
  adiantar a data de um caso. As duas funções só existem com a variável
  `MODO_DEMONSTRACAO` ligada, que é o padrão deste protótipo. Em um sistema
  real ela fica `False`, e as duas rotas respondem "não encontrado".

## O que falta para um sistema real

- Autenticação de verdade e prova de identidade que não seja simulada.
- Limite de tentativas por pessoa e por endereço.
- Política de segurança de conteúdo (CSP) no navegador.
- Registro de quem consultou a trilha de auditoria.
- Guarda do último hash da trilha fora do sistema, de tempos em tempos.
- Teste de invasão feito por uma equipe independente.

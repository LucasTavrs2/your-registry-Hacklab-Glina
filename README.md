# Your Registry — Hacklab Glina 2026, Desafio 6

> Todos os dados, pessoas, países e regras deste projeto são FICTÍCIOS.

English version: [README.en.md](README.en.md)

## O que é

O Your Registry é um cartório digital de registros para uma estrutura de
investimento fictícia.
O titular registra quem herda suas cotas e pode alterar essa indicação quando
quiser. Quando o evento sucessório é comunicado, o beneficiário prova quem é,
pessoas de confiança confirmam o evento e um motor de regras aplica a regra de
cada país para gerar um parecer: aprova, nega ou pede documentos. Com o parecer
aprovado, corre o prazo de contestação do país, e só depois o beneficiário
escolhe entre portabilidade e resgate. Se a comunicação estava errada, o
titular faz a prova de vida e cancela o caso.

Nenhuma mudança acontece fora das regras nem sem registro. O software não
finge substituir a lei: ele organiza o processo e deixa explícito o que
continua dependendo de pessoas e de processo jurídico.

## Jornada, telas e arquitetura

![Jornada do aviso à escolha final, por papel](docs/design/jornada-1.png)

- [Jornada](docs/design/jornada.md): o mapa editável, os três desvios do
  caminho e a diferença entre os três países.
- [Telas](docs/design/telas.md): as 61 telas do protótipo, por fluxo, no
  computador e no celular.
- [Arquitetura](docs/design/arquitetura.md): as partes do sistema, o caminho
  de uma ação, os estados do pedido, os dados e a publicação.

## Link público e vídeo

- Link público: <https://your-registry-hacklab-glina.onrender.com>
- Vídeo de demonstração (até 3 minutos), com legendas em português e em inglês: <https://youtu.be/k1vALlNPe48>

Não é preciso criar conta nem instalar nada: a tela de entrada leva ao Portal
de Sucessão (clientes e família) e ao Painel da Instituição (equipe), com
perfis fictícios prontos, sem senha, e um roteiro para ver o fluxo completo.

O primeiro acesso pode levar cerca de um minuto, porque a hospedagem gratuita
desliga o serviço depois de um tempo sem uso. Os dados são compartilhados por
todos que abrem o link. Se um caso já aberto impedir o roteiro, use
"Reiniciar a demonstração", na tela de entrada.

## Como rodar

Requisitos: Python 3.13 e PostgreSQL.

1. Crie o ambiente virtual e instale as dependências:

```
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

No Linux ou macOS, a ativação é `source .venv/bin/activate`.

2. Crie um banco PostgreSQL chamado `cartorio`.
3. Copie `.env.example` para `.env` e ajuste a `DATABASE_URL`.
4. Prepare o banco e os perfis fictícios:

```
python manage.py migrate
python manage.py criar_demo
```

5. Suba o servidor:

```
python manage.py runserver
```

Abra http://127.0.0.1:8000/ e escolha um perfil. Não é preciso criar conta nem senha.

## Testes

```
pytest -v
```

São mais de 1.100 testes. Eles cobrem o motor de regras, com os casos de
[`casos/`](casos/README.md), a tabela de estados, as permissões por papel, a
trilha de auditoria e o núcleo do cartório. Os de `tests/test_concorrencia.py`
usam threads em um PostgreSQL de verdade para conferir duas ações ao mesmo
tempo. Os testes do núcleo precisam do banco; os do motor e das tabelas de
decisão rodam sem ele.

A cada push e a cada pull request, o GitHub Actions roda os testes e as
verificações de segurança descritas em [docs/seguranca.md](docs/seguranca.md).

## Trilha de auditoria

```
python manage.py verificar_trilha
```

Cada acontecimento de um caso vira um registro com hash encadeado, que o
auditor consulta pela tela "Trilha de auditoria". O comando confere a cadeia
inteira e acusa qualquer alteração feita direto no banco. Ver
[docs/auditoria.md](docs/auditoria.md).

## Regras e famílias de teste

- [Regras por jurisdição](docs/regras.md): Alvor, Brisa e Costa Nova, a regra
  de conflito entre países e a penalidade de resgate. Costa Nova entrou só com
  o arquivo de regra, sem mudar código.
- [Famílias de teste](docs/familias.md): duas famílias, os pareceres esperados
  e os resgates esperados.
- [`regras/`](regras/): as mesmas regras no formato que o motor lê, um arquivo
  por país.
- [`casos/`](casos/README.md): um arquivo JSON por parecer esperado.

## Documentação

- [Estados do pedido](docs/estados.md): a tabela de transições, o prazo de
  contestação, a escolha da saída, a revogação, o cancelamento e o que
  acontece com duas ações ao mesmo tempo.
- [Permissões](docs/permissoes.md): a matriz de papel e ação e a separação de
  funções.
- [Trilha de auditoria](docs/auditoria.md): o que é registrado e como o hash
  é conferido.
- [Segurança](docs/seguranca.md): as verificações automáticas, o que o código
  já faz e o que falta para um sistema real.
- [Limites](docs/limites.md): o que o sistema resolve e o que depende da lei.

## O que o sistema resolve e o que depende da lei

Ver [docs/limites.md](docs/limites.md). Em resumo: o sistema garante registro,
ordem, regra aplicada de forma consistente e trilha de auditoria. Ele não
decide quem é herdeiro por lei, não resolve disputas e não atesta a
autenticidade de documentos.

## Limitações

- Prova facial, envio de documentos, prova de vida, avisos e liquidação são
  simulados, e cada tela diz isso.
- Os países e as regras são inventados; não há regra de país real.
- Os perfis são fictícios e entram sem senha. Não há cadastro de conta.
- A ligação com o mercado secundário (Desafio 9) é simulada.
- Não há prazo para as pessoas de confiança responderem. Quando a confirmação
  fica impossível, a analista cancela o caso.
- O titular não recebe mensagem quando um caso é aberto em seu nome; o aviso
  aparece no painel dele.
- Um arquivo de regra novo só usa os tipos de documento que o sistema já
  conhece. Um tipo de documento novo pede código.
- O relógio de teste e o reinício da demonstração existem só no modo de
  demonstração, que é o do link público.
- As telas e os textos do parecer estão só em português.

## Fontes e dependências

- Enunciado e guia de recursos do Desafio 6, em
  [hacklabglina.com](https://hacklabglina.com/).
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [W3C Verifiable Credentials Data Model 2.0](https://www.w3.org/TR/vc-data-model-2.0/)
- Fontes das telas: Inter e Source Serif 4, carregadas do Google Fonts, sob a
  licença SIL Open Font License 1.1.

As versões exatas das dependências estão em `requirements.txt`:

| Dependência | Para que serve | Licença |
| --- | --- | --- |
| Python 3.13 | Linguagem | PSF License |
| PostgreSQL | Banco de dados | PostgreSQL License |
| Django | Telas, banco e sessões | BSD-3-Clause |
| psycopg | Ligação com o PostgreSQL | LGPL-3.0 |
| PyYAML | Leitura dos arquivos de regra | MIT |
| dj-database-url | Leitura do endereço do banco | BSD-3-Clause |
| python-dotenv | Leitura do arquivo `.env` | BSD-3-Clause |
| WhiteNoise | Entrega dos arquivos estáticos | MIT |
| pytest e pytest-django | Testes | MIT e BSD-3-Clause |

O psycopg é usado como biblioteca, sem alteração no código dele.

## O que foi preparado antes de 28/11

Antes do início do hackathon, o time preparou apenas planejamento, dados e
infraestrutura. Nenhum código do produto foi escrito antes de 28/11, às 9h.

- Plano do projeto, PRD e divisão de tarefas.
- Contrato em JSON entre o núcleo e o motor de regras.
- Tabela de estados e transições do pedido.
- Regras fictícias de Alvor e Brisa (`regras/` e `docs/regras.md`).
- Famílias de teste e pareceres esperados (`casos/` e `docs/familias.md`).
- Este repositório, o quadro de tarefas e a conta de deploy.

## Time, créditos e licença

- Time: Lucas Tavares e Pablo Darma.
- Licença: [MIT](LICENSE).
- A personagem Lina e a marca Hacklab Glina pertencem à Glina.

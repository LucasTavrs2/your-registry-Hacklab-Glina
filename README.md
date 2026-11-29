# Your Registry — Hacklab Glina 2026, Desafio 6

> Todos os dados, pessoas, países e regras deste projeto são FICTÍCIOS.

English version: [README.en.md](README.en.md)

## O que é

O Your Registry é um cartório digital de registros para uma estrutura de
investimento fictícia.
O titular registra quem herda suas cotas e pode alterar essa indicação quando
quiser. Quando o evento sucessório é comunicado, o beneficiário prova quem é,
pessoas de confiança confirmam o evento e um motor de regras aplica a regra de
cada país para gerar um parecer: aprova, nega ou pede documentos.

Nenhuma mudança acontece fora das regras nem sem registro. O software não
finge substituir a lei: ele organiza o processo e deixa explícito o que
continua dependendo de pessoas e de processo jurídico.

## Jornada

![Jornada do aviso à escolha final, por papel](docs/design/jornada-1.png)

O mapa editável, com a diferença entre Alvor e Brisa, está em
[docs/design/jornada.md](docs/design/jornada.md).

## Link público e vídeo

- Link público: em breve.
- Vídeo de demonstração (até 3 minutos): em breve.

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

Os testes cobrem o motor de regras, com os casos de [`casos/`](casos/README.md),
e o núcleo do cartório.

## Trilha de auditoria

```
python manage.py verificar_trilha
```

Cada acontecimento de um caso vira um registro com hash encadeado, que o
auditor consulta pela tela "Trilha de auditoria". O comando confere a cadeia
inteira e acusa qualquer alteração feita direto no banco. Ver
[docs/auditoria.md](docs/auditoria.md).

## Regras e famílias de teste

- [Regras por jurisdição](docs/regras.md): Alvor e Brisa, a regra de conflito
  entre países e a penalidade de resgate.
- [Famílias de teste](docs/familias.md): duas famílias, os pareceres esperados
  e os resgates esperados.
- [`regras/`](regras/): as mesmas regras no formato que o motor lê.
- [`casos/`](casos/README.md): um arquivo JSON por parecer esperado.

## O que o sistema resolve e o que depende da lei

Ver [docs/limites.md](docs/limites.md). Em resumo: o sistema garante registro,
ordem, regra aplicada de forma consistente e trilha de auditoria. Ele não
decide quem é herdeiro por lei, não resolve disputas e não atesta a
autenticidade de documentos.

## Limitações

- Prova facial, documentos, avisos e liquidação são simulados.
- Os países e as regras são inventados; não há regra de país real.
- A ligação com o mercado secundário (Desafio 9) é simulada.
- A lista completa será atualizada na entrega.

## Fontes e dependências

- Enunciado e guia de recursos do Desafio 6, em
  [hacklabglina.com](https://hacklabglina.com/).
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [W3C Verifiable Credentials Data Model 2.0](https://www.w3.org/TR/vc-data-model-2.0/)
- Dependências de software: ver `requirements.txt` (a partir de 28/11).
- Fonte das telas: IBM Plex Sans, carregada do Google Fonts, sob a licença
  SIL Open Font License 1.1.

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

- Time: Lucas Tavares, Pablo Darma, (a completar).
- Licença: [MIT](LICENSE).
- A personagem Lina e a marca Hacklab Glina pertencem à Glina.

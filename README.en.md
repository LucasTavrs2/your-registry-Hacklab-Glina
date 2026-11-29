# Your Registry — Hacklab Glina 2026, Challenge 6

> All data, people, countries and rules in this project are FICTIONAL.

Versão em português: [README.md](README.md)

## What it is

Your Registry is a digital registry for a fictional investment structure.
The holder records who inherits their fund shares and can change that
designation at any time.
When the succession event is reported, the beneficiary proves who they are,
trusted people confirm the event, and a rules engine applies each country's
rule to produce an opinion: approve, deny or ask for documents.

No change happens outside the rules or without a record. The software does
not pretend to replace the law: it organizes the process and makes explicit
what still depends on people and on legal procedure.

## Journey

![Journey from the notice to the final choice, by role](docs/design/jornada-1.png)

The editable map, with the differences between Alvor and Brisa, is in
[docs/design/jornada.md](docs/design/jornada.md). The diagram labels are in
Portuguese, like the interface.

## Public link and video

- Public link: coming soon.
- Demo video (up to 3 minutes): coming soon.

## How to run

Requirements: Python 3.13 and PostgreSQL.

1. Create the virtual environment and install the dependencies:

```
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

On Linux or macOS, activate with `source .venv/bin/activate`.

2. Create a PostgreSQL database named `cartorio`.
3. Copy `.env.example` to `.env` and adjust `DATABASE_URL`.
4. Prepare the database and the fictional profiles:

```
python manage.py migrate
python manage.py criar_demo
```

5. Start the server:

```
python manage.py runserver
```

Open http://127.0.0.1:8000/ and pick a profile. No account or password is needed.

## Tests

```
pytest -v
```

The tests cover the rules engine, with the cases in [`casos/`](casos/README.md),
and the registry core.

## Audit trail

```
python manage.py verificar_trilha
```

Every event in a case becomes a record with a chained hash, which the auditor
reads on the "Trilha de auditoria" screen. The command checks the whole chain
and reports any change made straight on the database. See
[docs/auditoria.md](docs/auditoria.md) (in Portuguese).

## Rules and test families

- [Rules by jurisdiction](docs/regras.md): Alvor and Brisa, the conflict rule
  between countries and the redemption penalty (in Portuguese).
- [Test families](docs/familias.md): two families, the expected opinions and
  the expected redemptions (in Portuguese).
- [`regras/`](regras/): the same rules in the format the engine reads.
- [`casos/`](casos/README.md): one JSON file per expected opinion.

## What the system solves and what depends on the law

See [docs/limites.md](docs/limites.md) (in Portuguese). In short: the system
guarantees records, order, consistent application of the registered rule and
an audit trail. It does not decide who the legal heir is, does not settle
disputes and does not certify that a document is authentic.

## Limitations

- Face verification, documents, notices and settlement are simulated.
- Countries and rules are made up; no real country's rule is represented.
- The link to the secondary market (Challenge 9) is simulated.
- The user interface and the opinion texts are in Portuguese.
- The full list will be updated at submission.

## Sources and dependencies

- Challenge 6 statement and resource guide, at
  [hacklabglina.com](https://hacklabglina.com/).
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [W3C Verifiable Credentials Data Model 2.0](https://www.w3.org/TR/vc-data-model-2.0/)
- Software dependencies: see `requirements.txt`.
- Interface typeface: IBM Plex Sans, loaded from Google Fonts, under the
  SIL Open Font License 1.1.

## What was prepared before November 28

Before the hackathon started, the team prepared only planning, data and
infrastructure. No product code was written before November 28, 9 a.m.

- Project plan, PRD and task split.
- JSON contract between the core and the rules engine.
- Table of states and transitions of a request.
- Fictional rules for Alvor and Brisa (`regras/` and `docs/regras.md`).
- Test families and expected opinions (`casos/` and `docs/familias.md`).
- This repository, the task board and the deploy account.

## Team, credits and license

- Team: Lucas Tavares, Pablo Darma, (to be completed).
- License: [MIT](LICENSE).
- The character Lina and the Hacklab Glina brand belong to Glina.

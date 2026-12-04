# Your Registry — Hacklab Glina 2026, Challenge 6

> All data, people, countries and rules in this project are FICTIONAL.

Versão em português: [README.md](README.md)

## What it is

Your Registry is a digital registry for a fictional investment structure.
The holder records who inherits their fund shares and can change that
designation at any time.
When the succession event is reported, the beneficiary proves who they are,
trusted people confirm the event, and a rules engine applies each country's
rule to produce an opinion: approve, deny or ask for documents. Once the
opinion approves, the country's contestation period runs, and only then does
the beneficiary choose between portability and redemption. If the report was
wrong, the holder gives proof of life and cancels the case.

No change happens outside the rules or without a record. The software does
not pretend to replace the law: it organizes the process and makes explicit
what still depends on people and on legal procedure.

## Journey, screens and architecture

![Journey from the notice to the final choice, by role](docs/design/jornada-1.png)

- [Journey](docs/design/jornada.md): the editable map, the three detours
  from the main path and the differences between the three countries.
- [Screens](docs/design/telas.md): the 61 prototype screens, by flow, on
  desktop and mobile.
- [Architecture](docs/design/arquitetura.md): the parts of the system, the
  path of one action, the request states, the data and the deployment.

These three documents and the diagram labels are in Portuguese, like the
interface.

## Public link and video

- Public link: <https://your-registry-hacklab-glina.onrender.com>
- Demo video (up to 3 minutes), with Portuguese and English subtitles: <https://youtu.be/k1vALlNPe48>

No account or installation is needed: the entry screen leads to the
Succession Portal (clients and family) and to the Institution Panel (staff),
with ready-made fictitious profiles, with no password, and a script to see
the full flow.

The first access may take about a minute, because the free hosting stops the
service after some time without use. The data is shared by everyone who opens
the link. If a case that is already open gets in the way of the script, use
"Reiniciar a demonstração" (reset the demo) on the entry screen.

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

There are more than 1,100 tests. They cover the rules engine, with the cases
in [`casos/`](casos/README.md), the state table, the permissions by role, the
audit trail and the registry core. The ones in `tests/test_concorrencia.py`
use threads on a real PostgreSQL to check two actions at the same time. The
core tests need the database; the engine and decision-table tests run
without it.

On every push and every pull request, GitHub Actions runs the tests and the
security checks described in [docs/seguranca.md](docs/seguranca.md) (in
Portuguese).

## Audit trail

```
python manage.py verificar_trilha
```

Every event in a case becomes a record with a chained hash, which the auditor
reads on the "Trilha de auditoria" screen. The command checks the whole chain
and reports any change made straight on the database. See
[docs/auditoria.md](docs/auditoria.md) (in Portuguese).

## Rules and test families

- [Rules by jurisdiction](docs/regras.md): Alvor, Brisa and Costa Nova, the
  conflict rule between countries and the redemption penalty. Costa Nova came
  in with its rule file alone, with no code change (in Portuguese).
- [Test families](docs/familias.md): two families, the expected opinions and
  the expected redemptions (in Portuguese).
- [`regras/`](regras/): the same rules in the format the engine reads, one
  file per country.
- [`casos/`](casos/README.md): one JSON file per expected opinion.

## Documentation

All of these are in Portuguese.

- [Request states](docs/estados.md): the transition table, the contestation
  period, the choice of exit, revocation, cancellation and what happens with
  two actions at the same time.
- [Permissions](docs/permissoes.md): the role and action matrix and the
  separation of duties.
- [Audit trail](docs/auditoria.md): what is recorded and how the hash is
  checked.
- [Security](docs/seguranca.md): the automatic checks, what the code already
  does and what a real system would still need.
- [Limits](docs/limites.md): what the system solves and what depends on the law.

## What the system solves and what depends on the law

See [docs/limites.md](docs/limites.md) (in Portuguese). In short: the system
guarantees records, order, consistent application of the registered rule and
an audit trail. It does not decide who the legal heir is, does not settle
disputes and does not certify that a document is authentic.

## Limitations

- Face verification, document upload, proof of life, notices and settlement
  are simulated, and each screen says so.
- Countries and rules are made up; no real country's rule is represented.
- The profiles are fictional and sign in with no password. There is no
  account registration.
- The link to the secondary market (Challenge 9) is simulated.
- There is no deadline for the trusted people to answer. When confirmation
  becomes impossible, the analyst cancels the case.
- The holder gets no message when a case is opened in their name; the notice
  shows on their dashboard.
- A new rule file can only use the document types the system already knows.
  A new document type needs code.
- The test clock and the demo reset exist only in demo mode, which is the
  mode of the public link.
- The user interface and the opinion texts are in Portuguese only.

## Sources and dependencies

- Challenge 6 statement and resource guide, at
  [hacklabglina.com](https://hacklabglina.com/).
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [W3C Verifiable Credentials Data Model 2.0](https://www.w3.org/TR/vc-data-model-2.0/)
- Interface typefaces: Inter and Source Serif 4, loaded from Google Fonts,
  under the SIL Open Font License 1.1.

The exact dependency versions are in `requirements.txt`:

| Dependency | What it is for | License |
| --- | --- | --- |
| Python 3.13 | Language | PSF License |
| PostgreSQL | Database | PostgreSQL License |
| Django | Screens, database and sessions | BSD-3-Clause |
| psycopg | Connection to PostgreSQL | LGPL-3.0 |
| PyYAML | Reading the rule files | MIT |
| dj-database-url | Reading the database address | BSD-3-Clause |
| python-dotenv | Reading the `.env` file | BSD-3-Clause |
| WhiteNoise | Serving the static files | MIT |
| pytest and pytest-django | Tests | MIT and BSD-3-Clause |

psycopg is used as a library, with no change to its code.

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

- Team: Lucas Tavares and Pablo Darma.
- License: [MIT](LICENSE).
- The character Lina and the Hacklab Glina brand belong to Glina.

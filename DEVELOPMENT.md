# Developing Separ

[Product overview](README.md) · [Installation](docs/guide/en/deployment.md) · [API and tool inventory](docs/guide/en/interfaces.md)

## What it does

- **Review a contract or offer**: upload a PDF, Word file, text or photo. Fixed rules mark clauses that conflict with labour law, are risky or are missing, with the article they rest on. Every clause can be read beside the law's text.
- **Negotiate**: a Persian message made from the findings that are still open. Separ sends it to no one.
- **Compare two to four offers** side by side: gross and net pay, hours, terms, findings and dates, with the pay people reported in Shafaf.
- **Calculate** net pay, severance and the yearly bonus, keep results in a case, and download the case as a PDF.
- **Keep deadlines** for answering an offer, signing or ending a contract, with a notification in Resana.
- **Ask about labour law**. A model writes the answer, only from approved legal texts and with citations.
- **Share a case with a verified lawyer** after a confirmed appointment. The lawyer first declares no conflict of interest, and access can be closed at any time.
- **Staff desk**: yearly tables, legal texts and lawyers, each of which needs two approvals.

## What is still a draft

The rule pack, the yearly tables and the legal texts in this repository have not been signed off by a person with legal knowledge. The web app says so where it matters. Until two reviewers approve a table, net pay and the bonus are not calculated, and until they approve a text, no answer is built on it.

## With the rest of Resana

| From | What happens here |
|---|---|
| Core, `core.application.status_changed` | An application at the offer stage appears in Reminders |
| Jooya, `jooya.application.submitted` | Tells whose application that is; Core's event names no person |
| Pazira, `pazira.offer.accepted` | An accepted offer appears in Reminders and can start a contract check |
| Jooya or Jaryan, an offer the person sends | `/offers?from=<product>&handover=<uuid>` opens the terms filled in. Separ reads `GET {product API}/v1/offer-handovers/<uuid>` with the person's token exchanged at Core for that product, and stores nothing until they save |
| Shafaf, `GET /v1/salaries` | Reported pay for a job and a city, with its number of people, date and the area it covers. Only the job title and the city are sent |
| Core, `POST /messages` | A letter the person sends by e-mail, after they see the address and the text. It needs `core.messages:write`; without it the page says so |
| Tajrobe | A link to mentors for practising a negotiation |

Separ publishes `separ.case.created`, `separ.review.completed`, `separ.case.deleted` and `separ.deadline.approaching` (ids, topic and date only). The schemas are in [`contracts/events`](contracts/events).

## How it fits together

| Path | What |
|---|---|
| `apps/api` | FastAPI under `/v1`, the MCP server under `/mcp/`, and the worker (`python -m separ_api.worker`): reviews, reminders, events, Core cleanup |
| `apps/web` | Next.js, Persian first, English at `/en`. Tokens stay on its server |
| `packages/ui` | the shared Resana design, the same copy in every product |
| `prompts` | the model prompt and three checks |
| `deploy/resana/product.yaml` | what Core knows about Separ; Core keeps an identical copy |

Sign-in, files, document reading, consent, approvals, notifications and AI go through Resana Core. Without Core those parts say they are unavailable; there is no pretend mode. Personal text is stored encrypted with one key per person.

Agents act for a person through the MCP tools of the manifest; `docs/agent-actions.md` lists every action of the pages with its tool, or why it has none. What reaches another person needs that person's own yes to exactly those arguments, on Core's card or on Separ's: one yes, used once. The lawyer's name and the time are arguments, so the card names them, and Separ refuses a name or a time that does not belong to the id.

## Run it

The verified lawyer directory uses PostgreSQL `pg_trgm`. The migration enables this extension.
On managed databases with a restricted migration role, provision `pg_trgm` first. Plan a maintenance
window for the initial index builds on an existing database. The case index stores owner, update
time and case ID. Private titles stay encrypted and are checked only within the owner's records.

Start Resana Core first. Then:

```sh
test -f .env || cp .env.example .env   # fill in the three secrets
docker compose up --build
```

Production: `deploy/helm/separ`, or `compose.production.yaml`; see [docs/runbooks/api-deployment.md](docs/runbooks/api-deployment.md).

The web app is on http://localhost:3330 and the API on http://localhost:9330/docs. More in the [build and run guide](docs/rules/build-and-run-guide.md).

## Check it

```sh
uv sync --all-packages
uv run ruff check . && uv run mypy
SEPAR_TEST_DATABASE_URL=postgresql+asyncpg://… uv run pytest   # an empty database, wiped on every run
make evals
pnpm install && pnpm --filter ./apps/web lint && pnpm --filter ./apps/web typecheck && pnpm --filter ./apps/web test
```

## Licence

Proprietary, © 2026 Resana AI. The Separ name and logo follow [`brand/BRAND_GUIDELINES.md`](brand/BRAND_GUIDELINES.md). The Estedad font is under the [SIL Open Font License](apps/api/src/separ_api/data/fonts/Estedad-OFL.txt).

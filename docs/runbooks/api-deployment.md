# Deploying Separ

Argo CD deploys `deploy/helm/separ` from the GitOps repository. The chart runs the API, the worker and the web app, and a migration job before each sync.

- **Secrets**: the Vault path `products/separ` holds `DATABASE_URL`, `SEPAR_DATA_KEY`, `CORE_CLIENT_SECRET` and `SESSION_SECRET`. Losing `SEPAR_DATA_KEY` loses every person's text; back it up apart from the database.
- **Values to set per environment**: `core.issuer` and `core.apiUrl`.
- **Roll back**: revert the commit in the GitOps repository. Migrations are not undone by it; see the end of this page.
- **Health**: `/livez` and `/readyz` on the API, `/api/healthz` on the web app. Prometheus reads `/metrics` from the API.
- **Reviews stay queued**: look at the worker's log; it needs Core for files and document reading.
- **No notifications or events**: check that the worker reaches Kafka and Core.

Production settings are checked at the start: with `ENVIRONMENT=production` the API, the worker and the web app stop at once and name each setting that is missing, local or an example.

## With Compose

`compose.production.yaml` runs the migration once, then the API, the worker and the web app. PostgreSQL, Kafka and Core are outside it. Copy `.env.example`, fill in its last part, then `docker compose -f compose.production.yaml up --build --detach`.

## Many users

| Setting | Default | Meaning |
|---|---|---|
| `DB_POOL_SIZE` + `DB_MAX_OVERFLOW` | 5 + 5 | Connections one process may open. API processes plus workers, times this sum, stay below the database's `max_connections` (100 by default, so at most 9 processes). With the pooler of the chart the limit is its 1000 clients. |
| `WEB_CONCURRENCY` | 1 | API processes in one container. `/metrics` counts one process, so prefer more replicas. |
| `WORKER_JOBS` | 4 | Reviews, and as many questions, one worker does at the same time. More workers may run: each job is leased by one. |
| `PERSON_WRITES_PER_MINUTE` | 120 | Changes one person may make in a minute; also calls of the MCP tools. Counted in the database, for all replicas together. |
| `COMPANY_AI_PER_MINUTE` | 60 | Reviews and questions one workspace may start in a minute. |

Calculators and the list of lawyers are open to everyone: the gateway limits calls without a token. A question is answered by the worker, so the API does not wait for a model, except for one message the person asks to be worded, which waits at most 40 seconds.

## Backup and restore

The database holds everything of Separ; contract files are in Core. The person's texts are encrypted, so a backup is of no use without `SEPAR_DATA_KEY`, and the key must be kept in another place than the backups.

1. Helm: CloudNativePG writes backups to `postgres.backups.objectStore`, kept 30 days. Compose: run `pg_dump --format=custom --file=separ.dump "$URL"` each day, where `URL` starts with `postgresql://`.
2. Restore into an empty database: `pg_restore --no-owner --dbname="$URL" separ.dump`, or a new CloudNativePG cluster that recovers from the store.
3. Run `python -m separ_api.migrate upgrade head`, start the API and open a case to see that its text can be read.
4. Deletion requests that came after the backup must be repeated: Core keeps them.

Try a restore before the first release and after every change of the database version. It has not been tried yet.

## Going back to the version before

1. Take a backup. Start the images of the version before.
2. A migration only adds tables and columns, so the version before keeps working. `python -m separ_api.migrate downgrade 0003_offers_and_reminders` removes what 0004 and 0005 added, **with the letters, plans and opinions in it**: use it only when the old version does not run.

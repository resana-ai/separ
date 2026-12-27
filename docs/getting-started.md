# Separ · Compare an offer

[README](../README.md) · [Interactive guide](explore.html) · [API and tools](../apps/web/public/reference/index.html) · [Agent permissions](agent-actions.md)

Read an offer beside its source text, compare terms and prepare questions before signing.

> **راهنمای فارسی**
> شرایط پیشنهادها را کنار متن اصلی مقایسه کنید و پیش از امضا سؤال‌ها و پیش‌نویس پاسخ را آماده کنید. فایل [راهنمای تعاملی](explore.html) را از پوشهٔ پروژه در مرورگر باز کنید و «فارسی» را انتخاب کنید.

## Install for development

Start Resana Core on `http://localhost:8080`. Register [the product manifest](../deploy/resana/product.yaml) with the web callback `http://localhost:3330/api/auth/callback`. Keep the public issuer identical in the API and browser. From inside a container, use an internal address that actually reaches Core. The default Compose path uses the Docker host gateway.

Use Docker with Compose v2. From the root of this repository, make an environment file without replacing an existing one.

```sh
test -f .env || cp .env.example .env
```

Set `CORE_CLIENT_SECRET` to the credential for `separ-api`. Use a new, random `SESSION_SECRET` of at least 32 characters. Keep both values private. The [environment example](../.env.example) names the rest.

Generate `SEPAR_DATA_KEY` as a Fernet key using the command in the environment example. Back it up privately. Retain the same key between starts so previously saved cases remain readable. Keep the web `SESSION_SECRET` independent. Set `CORE_DOCKER_URL` to the base URL the containers can reach.

The migrations expect PostgreSQL with `pg_trgm` available. Legal texts, rules and yearly tables in the repository are drafts. The application can withhold calculations until qualified review. A saved draft can be tested with no lawyer contact or email delivery.

```sh
docker compose up --build
```

In a second terminal run `docker compose ps`. Open [the English app](http://localhost:3330/en) or [the Persian app](http://localhost:3330/fa). The API listens on port `9330`. [API readiness](http://localhost:9330/readyz) should report success before sign-in. For a temporary stop use `docker compose stop` to keep your data.

## Review two offers and draft a reply

1. Start a private case with fictional terms. Link a second offer or enter it separately and give each offer a recognizable name.
2. Compare hours, compensation periods, dates and unresolved clauses. Return to the underlying text for every discrepancy.
3. Select one unresolved point and draft a negotiation message. Check that the amount, date and recipient match the intended offer.
4. Save the draft as a letter. Review the draft list in a fresh session. Sending and lawyer access each require separate authorization.

<details>
<summary>See the dark-mode interface</summary>

![Separ contract review and offer comparison in dark mode](images/resana-dark.png)

</details>

## System design

```mermaid
flowchart LR
    Member["Case owner"] --> Web["Web · 3330"]
    Web --> API["Separ API · 9330"]
    API --> Cases[("Encrypted case data")]
    API --> Work["Review worker"]
    Work --> Law["Reviewed rule packs and sources"]
    Work --> Core["Core files and document reading"]
    API --> Draft["Private draft"]
    Draft --> Choice{"Share this text?"}
    Choice -->|Keep private| Cases
    Choice -->|Confirm recipient| Messages["Core messaging"]
```

A review belongs to a private case. The worker can prepare findings and a draft. Comparing offers and saving a letter leave delivery untouched. The rule packs and annual tables need qualified review. Check the draft status shown in the app before relying on a figure or citation.

## Connect to Core

Read [the registration](../deploy/resana/product.yaml) to check the browser callback, API audience, tools, scopes and events. The web origin, the service URL seen by Core and the Core URL seen by the service are separate settings. Verify every URL from the process that uses it. A server running inside a container resolves `localhost` to itself.

For a handoff from Jaryan or Jooya, sign in as the same owner and review the terms before saving a new case. Keep permission to read an offer distinct from permission to share the case or to send a letter.

## Follow a request

Open [the local walkthrough](explore.html) from the checkout. Choose **System design** to inspect the sign-in, API, storage and agent boundaries. In **Reference**, select a category, then press `/` to search. Follow a result to inspect its exact parameters and response. A listed operation can require an active installation, a particular role or separate provider configuration.

| Observation | First check |
| --- | --- |
| The app opens but sign-in returns to the wrong place | Compare the public issuer and exact callback with [the registration](../deploy/resana/product.yaml). Check the port and scheme. |
| A record is missing | Check the owning account, workspace, date range, status filters and visibility. Confirm the same user can open the original record. |
| The assistant cannot perform a task | Check the [action policy](agent-actions.md), enabled tools and granted scopes. Preserve the draft if a provider is unavailable. |
| A response was interrupted | Reopen the record to check its status. Compare the action and receipt before repeating anything that can create a second request. |

## Related guides

- [Letter delivery](sending-letters.md)
- [Build and run](rules/build-and-run-guide.md)
- [Service configuration](runbooks/api-deployment.md)

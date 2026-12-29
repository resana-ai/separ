# Issues

The files in this folder describe the first version of Separ. That code is gone: the API, the worker and the web app were rewritten. The files stay as a record; what they ask for is now done as follows.

| File | Now |
|---|---|
| [AI-01](AI-01-direct-gemini-dependency.md) | No vendor SDK and no gateway key. Models are called only through Resana Core. There is no substitute answer when none is available |
| [AI-03](AI-03-mock-rag-and-contract-workers.md) | One worker reviews contracts with a versioned rule pack. Questions are answered only from approved provisions, found by keywords; there is no vector search |
| [SAI-05](SAI-05-missing-prompts-and-eval-suite.md) | Three checks in `prompts/`. CI runs the two that need no model |
| [BE-01](BE-01-package-structure-and-entrypoints.md) | One package, `separ_api` |
| [BE-02](BE-02-sync-kafka-and-missing-transactional-outbox.md) | Transactional outbox, relay and an idempotent consumer |
| [BE-03](BE-03-mock-authentication-and-hardcoded-secrets.md) | Tokens are verified against Core's keys; no mock sign-in |
| [BE-04](BE-04-missing-rfc9457-problem-details.md) | Every error is `application/problem+json` |
| [FE-01](FE-01-missing-design-system-and-i18n-dependencies.md) | New web app on `@resana/ui`, in Persian and English |
| [K8S-01](K8S-01-helm-chart-missing-resana-service-dependency.md) | The chart has its own templates; the shared library chart is not used |
| [ENV-01](ENV-01-pytest-asyncio-compatibility-conflict.md) | Resolved by newer versions |

## Open

- **Legal sign-off**: rule pack `rp-2026-12`, the provisions in `apps/api/src/separ_api/data` and every yearly table are drafts until people with legal knowledge approve them. Nothing in the code can replace this.
- **Labour-law tables in Core**: Core has no published pack yet, so staff have nothing to import and net pay stays unavailable.
- **Whose application moved**: Core's `core.application.status_changed` names no person. Separ learns it from Jooya's event, so an offer for an application made elsewhere is not shown.
- **Browser journey in CI**: it needs a running Core.

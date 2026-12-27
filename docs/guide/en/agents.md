# Separ · AI agents

[Introduction](index.md) · [Features](features.md) · **AI agents** · [Interfaces](interfaces.md) · [Deployment](deployment.md) · [فارسی](../fa/agents.md)

Compare two offer versions. Highlight a changed notice period and the date it takes effect. Preserve the original wording, draft a clarification and choose exactly what to share with an adviser.

<p align="center"><img src="../figures/ai.svg" alt="Request, assistant and review" width="496"></p>

## Try this request

> Review the case list I can access in Separ. Group the questions I still need to resolve and flag missing dates. Keep the documents private.

Open Copilot and check the active account, product and workspace. Choose a record you can inspect yourself. If several records match, identify the intended one before continuing.

![Separ](../../images/assistant-guide.png)

## Review my offer and contract cases

```mermaid
sequenceDiagram
    actor Person
    participant Run as Workflow
    participant P0 as Separ
    Person->>Run: separ_cases
    Note over Person,Run: Check account, permissions and inputs
    Run->>P0: list_my_cases
    P0-->>Run: Result or request for review
    Run-->>Person: Inspect the record and any outstanding decision
```

The diagram follows the published workflow definition. A free-form model request can choose a different route. Read the inputs and tool order below before starting.

Compare every cited passage with the uploaded version. An automated note can miss context. Ask a qualified adviser to review unclear terms before making a legal decision.

Check the clause number and original wording before using a summary. Compare the start date, currency, notice period and conditions. Take unanswered legal questions to a qualified adviser.

## Registered workflows

### Review my offer and contract cases

`separ_cases` · `resana.talent_copilot` · Tool sequence

**Inputs** —

1. `separ.list_my_cases`

### Compare an offer with the market

`offer_review` · `resana.talent_copilot` · Tool sequence

**Inputs** `job`

1. `separ.list_my_cases`
2. `shafaf.get_salary_benchmark`

### Ask about pay or workplace rights

`separ_rights` · `resana.talent_copilot` · Model-assisted

**Inputs** `question`

1. `separ.ask_labor_law`

## Access and effects

<p align="center"><img src="../figures/access.svg" alt="Consent, scopes and restrictions" width="496"></p>

The list below describes registered tools. Product installation, consent, delegated scopes and the current role determine what a particular assistant can use. Direct product access and assistant access are checked separately.

`critical` × 2 · `outward` × 7 · `read` × 26 · `write` × 19

For a proposed change, compare the destination, contents, subject and effect with the source. Decline a stale proposal. After approval, open the resulting record in the product. For external actions, check the separate delivery or acceptance receipt.

[Interface and permission inventory](interfaces.md)

## Connect a model in Core

Configure inference on the Core service. Supply the credential through the server's secret manager. Keep it out of the browser, repository, image and logs. Free routes depend on provider capacity and the models currently in its catalogue.

```dotenv
CORE_AI_FREE_MODELS_ONLY=true
CORE_AI_OPENROUTER_DATA_COLLECTION=deny
CORE_AI_TRACE_CONTENT=false
```

For OpenRouter, provide `CORE_AI_OPENROUTER_API_KEY` on the server. Use a synthetic record and inspect the selected route, usage, cost, result and run identifier. A guided workflow may complete entirely through tools. Look for the actual inference receipt to confirm a model call.

## When a run stops

| Symptom | Next check |
| --- | --- |
| Tool unavailable | Check installation, account, scope and consent in that order. |
| Waiting for a decision | Inspect the revision, the eligible reviewer and required votes. |
| Incomplete model response | Keep the original draft. Inspect the finish reason and route capacity. |
| Unknown outcome after retry | Read the run history and target record before submitting another change. |

Check access to one synthetic case with its owner before and after a worker restart. Confirm an unrelated account sees no document. Keep case content and signed media links out of workload logs.

[Introduction](index.md) · [Features](features.md) · **AI agents** · [Interfaces](interfaces.md) · [Deployment](deployment.md)

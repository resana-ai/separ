# Resana Shared AI Architecture

> **Deprecated.** The old cross-product gateway instructions at this address have been retired. Current Separ behavior is defined by the [product registration](../../deploy/resana/product.yaml), [agent permissions](../agent-actions.md) and the service code linked below. This page keeps earlier issue links usable.

[Setup](../getting-started.md) · [Interactive guide](../explore.html) · [API and tool reference](../../apps/web/public/reference/index.html)

<a id="1-principles"></a>
<a id="2-request-path"></a>
<a id="hop-by-hop-breakdown"></a>
<a id="3-what-is-shared-vs-per-service"></a>

## How a request travels

The web app signs the person in through Core. Separ checks the person's access to the record and which action they requested. For model-backed work, its API uses an authenticated Core service client. Core manages model selection, provider credentials and usage limits. Opening the assistant is a separate action from submitting a task.

The [Separ client](../../apps/api/src/separ_api/core_client.py) handles authenticated Core requests. [Questions](../../apps/api/src/separ_api/services/questions.py), [comparisons](../../apps/api/src/separ_api/services/comparison.py) and [negotiation drafts](../../apps/api/src/separ_api/services/negotiation.py) use different inputs and validation rules. The outward action of sending a letter has a [separate review flow](../sending-letters.md).

<a id="4-client-conventions-every-service-must-follow"></a>
<a id="5-environment-variables-every-service"></a>

## What to configure

Use the public Core issuer, its API address as reachable from the service and the registered `separ-api` client. Keep the client secret on the server. The website uses its own public client and registered callback. Never put model credentials in the browser, checkout or product configuration.

| Operation | Core path |
|---|---|
| Text | `/platform/v1/ai/chat/completions` |
| Audio transcription | `/platform/v1/ai/audio/transcriptions` |

<a id="6-per-service-ai-capabilities-catalog"></a>
<a id="7-decision-log-open"></a>
<a id="8-anti-patterns-to-watch-for-in-each-service"></a>

## What a successful response means

A question can return `503 ai-unavailable` when Separ cannot produce a supported answer. Review the cited material in the product. A negotiation draft remains editable. Before sending a letter, check the exact text and destination, review any earlier receipt, and follow the required approval.

<a id="9-what-this-document-is-not"></a>
<a id="10-references"></a>

## Further checks

See [the setup guide](../getting-started.md) and the [action registry](../../apps/api/src/separ_api/mcp_actions.py). Use separate, authorized tests for live model quality, access controls and external delivery. A visible tool description establishes none of these outcomes on its own.

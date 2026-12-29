# Issue AI-03 / SAI-04: Stubbed RAG and Contract Review Workers

**Category:** Asynchronous Workers & AI Integration  
**Severity:** **High**  
**Affected Components:** `apps/law/src/rag_worker.py`, `apps/law/src/indexer.py`, `apps/review/src/worker.py`  
**Reference:** `docs/rules/shared-ai-architecture.md` §1, §4, §5, §8 (`SAI-04`, `SAI-05`)  

---

## 1. Problem Description

`rag_worker.py` and `worker.py` are stubs that do not process real workloads:

1. **`apps/law/src/rag_worker.py`:**
   - Sleep 1s and outputs mock text; does not consume from Kafka topic (`separ.law`).
   - `main()` logs a message and exits immediately.
   - `indexer.py` contains only 8 hardcoded dictionary entries in `STATUTORY_CORPUS` with basic keyword substring matching rather than hybrid vector search on PostgreSQL + `pgvector`.

2. **`apps/review/src/worker.py`:**
   - `consume_events()` is an empty stub.
   - `analyze_contract_text()` executes simple regex patterns over raw string inputs without LLM-based clause classification or negotiation drafting.

## 2. Alignment with Shared AI Architecture

According to `docs/rules/shared-ai-architecture.md`:
- `rag_worker.py` and `worker.py` must eventually call LiteLLM `chat-default` and `embed-default` via an OpenAI-compatible client consuming standard `LITELLM_*` environment variables.
- As stated in §1 and §3, each service owns its AI lifecycle, client instantiation, and prompts.

## 3. First Steps & Required Remediation

1. **Define the Client:**
   Instantiate an OpenAI-compatible client (`openai.AsyncOpenAI` or `httpx.AsyncClient`) inside `apps/law` and `apps/review` using `LITELLM_BASE_URL`, `LITELLM_API_KEY`, `LITELLM_TIMEOUT_SECONDS`, and `LITELLM_MAX_RETRIES`.
2. **Define `prompts/` and Eval per SAI-05:**
   Before implementing worker inference, define versioned prompt files, `golden.jsonl` evaluation datasets, and `eval.py` regression suites under `prompts/`.
3. **Model Aliases:**
   - Use `embed-default` for vectorizing statutory provisions in PostgreSQL (`pgvector`).
   - Use `chat-default` for contract clause analysis and counter-negotiation draft generation.
   - Use `rerank-default` for legal provision retrieval ranking.
4. **Implement Event Loops:**
   Configure `aiokafka.AIOKafkaConsumer` with proper consumer groups (`separ-review`, `separ-law`) listening to respective topics with graceful `SIGTERM` shutdown handling.
5. **Simple-Mode Fallbacks (SAI-04):**
   When `AI_SIMPLE_FALLBACK=true` or LiteLLM is unavailable, workers must fall back to statutory regex rules and verbatim article text.

# SAI-01 (P0): Direct google.genai Import + GEMINI_API_KEY

**Category:** Shared AI Architecture Anti-Pattern (`SAI-01`)  
**Severity:** **P0 / Critical**  
**Affected Component:** `apps/api/src/api/routes/questions.py`  
**Reference:** `docs/rules/shared-ai-architecture.md` §1, §4, §5, §8  

---

## 1. Problem Description

In `apps/api/src/api/routes/questions.py` (lines 46–68), the application imports `google.genai` directly and consumes `GEMINI_API_KEY` from the environment:

```python
api_key = os.environ.get("GEMINI_API_KEY")
if api_key:
    try:
        from google import genai

        client = genai.Client()
        prompt = f"""..."""
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
        )
        return QuestionResponse(...)
    except Exception as e:
        logger.warning(f"Error calling Gemini AI: {e}. Falling back to statutory summary.")
```

## 2. Why This Violates Resana Shared AI Architecture

According to `docs/rules/shared-ai-architecture.md` §1, §4, and §8:
- **No Third-Party Keys in Services (§1):** Because services speak the OpenAI protocol to LiteLLM, no service ever holds a third-party model key (OpenAI, Anthropic, Gemini, etc.). Services hold only LiteLLM-issued virtual keys (`LITELLM_API_KEY`).
- **No Direct Third-Party Egress (§4, §8 SAI-03):** Calling provider endpoints directly is strictly prohibited. All AI requests must route through `LITELLM_BASE_URL`.
- **Never Hardcode Vendor Model Names (§4, §8 SAI-02):** The code hardcodes `gemini-2.5-flash` instead of using the canonical LiteLLM alias `chat-default`.
- **Anti-Pattern SAI-01 (§8):** "Service holds direct OpenAI/Anthropic/Gemini API keys. Remediation: Remove key; replace with `LITELLM_API_KEY`."

## 3. Required Remediation

1. **Remove Vendor SDK Import:**
   Remove `from google import genai` and delete `GEMINI_API_KEY` environment checks.
2. **Use OpenAI-Compatible Client Pointed at LiteLLM:**
   Use the official `openai` Python SDK (or asynchronous `httpx`) pointing to `LITELLM_BASE_URL`:
   ```python
   from openai import AsyncOpenAI

   client = AsyncOpenAI(
       base_url=settings.LITELLM_BASE_URL,
       api_key=settings.LITELLM_API_KEY,
       timeout=settings.LITELLM_TIMEOUT_SECONDS,
       max_retries=settings.LITELLM_MAX_RETRIES,
   )

   response = await client.chat.completions.create(
       model="chat-default",
       messages=[
           {"role": "system", "content": system_prompt},
           {"role": "user", "content": question_in.text},
       ],
   )
   ```
3. **Secret Storage:**
   Store only `LITELLM_API_KEY` in HashiCorp Vault / Kubernetes ExternalSecrets.
4. **Implement Simple Fallback:**
   Honour `AI_SIMPLE_FALLBACK=true` by degrading to verbatim statutory text when LiteLLM is unreachable.

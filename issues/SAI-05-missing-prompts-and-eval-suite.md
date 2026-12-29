# SAI-05: Missing prompts/ Evaluation Suite

**Category:** Shared AI Architecture Anti-Pattern (`SAI-05`)  
**Severity:** **Medium**  
**Affected Component:** `prompts/` (missing directory)  
**Reference:** `docs/rules/shared-ai-architecture.md` §1, §3, §8 (`SAI-05`, `SAI-07`)  

---

## 1. Problem Description

The repository currently lacks the `prompts/` directory required by the Resana Engineering Handbook and Shared AI Architecture for all AI-enabled services.

According to `docs/rules/shared-ai-architecture.md` §1, §3, and §8:
- **Services Own Their AI Lifecycle (§1, §3):** Each service defines, maintains, and executes its own prompts and evaluation harness. There is no shared prompt registry or centralized eval harness across Core (anti-pattern **SAI-07**).
- **Anti-Pattern SAI-05 (§8):** "Service missing `prompts/` evaluation suite. Remediation: Add versioned prompt files, `golden.jsonl`, and `eval.py`."

Separ requires the following service-owned prompts:
- `prompts/separ/segment_clauses`: Split contract text into clauses.
- `prompts/separ/classify_clause`: Identify clause type and risk severity.
- `prompts/separ/extract_params`: Extract structured parameters (probation period, penalty amounts, working hours).
- `prompts/separ/explain_flag`: Generate plain-language explanations of flagged clauses.
- `prompts/separ/negotiation_draft`: Generate polite counter-proposals based on flagged clauses.
- `prompts/separ/answer_with_citations`: Answer legal questions with mandatory statutory article citations.

None of these prompts or their evaluation scripts currently exist in the repository.

## 2. Impact

- Prompt modifications and model alias updates cannot be quantitatively verified against regression or hallucination risk.
- CI workflows cannot enforce the quality gates defined in the product specification.
- Risk of legal hallucinations: Prompt modifications may introduce fabricated statutory citations or inaccurate legal advice without detection.

## 3. Required Remediation

1. Create a service-owned `prompts/` directory:
   ```text
   prompts/
   ├── answer_with_citations/
   │   ├── prompt.md
   │   ├── golden.jsonl
   │   └── eval.py
   ├── classify_clause/
   │   ├── prompt.md
   │   ├── golden.jsonl
   │   └── eval.py
   └── negotiation_draft/
       ├── prompt.md
       ├── golden.jsonl
       └── eval.py
   ```
2. Integrate prompt evaluation tests into the service CI pipeline (`.github/workflows/ci.yml`) to run on every modification under `prompts/`.

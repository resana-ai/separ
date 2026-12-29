# Technical Research & Architecture Decisions: Separ MVP

**Feature**: Separ MVP Remediation & Implementation  
**Status**: Approved  
**Date**: 2026-10-15  

---

## 1. Context & Identified Problem Areas

During the comprehensive evaluation of the Phase 1–7 implementation against `specs/spec.md` and the Resana Engineering Rules, several fundamental architectural and implementation defects were identified:
1. **Critical Text Encoding Corruption (Mojibake)**: `apps/web/dictionaries/fa.json` and React components (`layout.tsx`, `HeaderActions.tsx`) contain ANSI-corrupted Persian text (e.g. `O3U_O` instead of `سِپَر`).
2. **Missing Packaging Entrypoints**: `compose.yaml` relies on `separ_api`, `separ_review`, and `separ_law` console commands, none of which are registered in `pyproject.toml`.
3. **Database DDL & Migration Void**: No `alembic.ini` or migration versions exist, and `database.py` hardcodes `localhost:5432` without honoring environment variables.
4. **Hollow Business Logic & Mock Endpoints**: `CaseService` is missing `create_case`, `CalculationService` uses dummy math instead of 1404/1405 Labor Law tables, the review worker is a stub, and the calculators UI is completely inert.
5. **RAG & AI Guardrails**: Q&A directly calls Gemini by truncating a 50k character file, bypassing pgvector, chunking, and strict citation validation.

---

## 2. Research Decisions

### Decision 1: Text Encoding & i18n Normalization
- **Choice**: Normalize all JSON dictionaries (`apps/web/dictionaries/fa.json`, `en.json`) and source files to pure **UTF-8 without BOM**.
- **Rationale**: Prevents Next.js compiler warnings, eliminates Mojibake corruption in browser rendering, and restores authentic Persian typography using the `IRANYekan` font tokens.
- **Alternatives Considered**: Storing translations in TypeScript objects (rejected because JSON dictionaries are mandated by the project constitution and Golden Rules).

### Decision 2: Service Entrypoints & 12-Factor Configuration
- **Choice**:
  - Add `[project.scripts]` in each application's `pyproject.toml`:
    - `apps/api`: `separ_api = "apps.api.main:start"`
    - `apps/review`: `separ_review = "apps.review.src.worker:main"`
    - `apps/law`: `separ_law = "apps.law.src.rag_worker:main"`
  - Introduce `pydantic-settings` to dynamically read `DATABASE_URL`, `KAFKA_BROKERS`, `OIDC_ISSUER`, and `CORS_ORIGINS` from environment variables with sensible local defaults.
- **Rationale**: Complies with Resana Kubernetes Agent Rules (RKAR) and allows containers in `compose.yaml` and Helm charts to start without command-not-found errors.

### Decision 3: Database Architecture & Alembic Migrations
- **Choice**:
  - Initialize Alembic under `apps/api/migrations` with an async environment template (`env.py`).
  - Configure PostgreSQL schemas (`separ_api`, `separ_calc`, `separ_law`, `separ_lawyers`, `separ_review`) using SQLAlchemy 2.1 declarative metadata.
  - Generate baseline revision `0001_initial_schema.py` creating all core tables: `cases`, `case_documents`, `review_jobs`, `clauses`, `flags`, `missing_items`, `rule_sets`, `calculations`, `questions`, `lawyers`, `consultations`, `case_shares`.
- **Rationale**: Eliminates runtime crashes on clean Postgres instances and satisfies RKAR requirement for repeatable migration jobs (`migrate-job.yaml`).

### Decision 4: Deterministic Labor Law Engine (`separ-calc`)
- **Choice**:
  - Implement a pure Python module inside `apps/api/src/calc` that operates purely on `decimal.Decimal` in Rial with no network I/O and no LLM.
  - Implement official Iranian 1404 and 1405 tables:
    - Daily Minimum Wage (1404: 2,388,728 Rials; 1405 draft/approved tables)
    - Monthly Base (30 days)
    - Consumables Allowance (Boneh: 14,000,000 Rials)
    - Housing Allowance (Hagh Maskan: 9,000,000 Rials)
    - Child Allowance (Hagh Olad: 3x daily minimum wage per eligible child)
    - Severance (Sanawat: `(base_wage / 365) * days_worked` or 30 days per full year)
    - Eidi & Bonus: `(base_wage * 2 / 365) * days_worked` capped at `base_wage * 3`
    - Salary Tax: Progressive brackets with annual exemption ceilings.
- **Rationale**: `specs/spec.md` explicitly forbids LLMs in calculators to ensure 100% legal precision and auditability.

### Decision 5: Review Worker Architecture (`separ-review`)
- **Choice**:
  - Worker runs an asynchronous consumer loop listening to `core.file.scanned`.
  - Clause segmentation via pattern matcher (e.g. `ماده`, `بند`, `تبصره`) with fallback classification against standard 40 clause types.
  - Run versioned rules (`ReviewRule`) to detect:
    - Unlawful probation (> 1 month for unskilled, > 3 months for skilled, Article 11).
    - Unlawful penalty deductions / Safteh guarantee abuse.
    - Lack of social security insurance start date (Article 148).
    - Wage ambiguity (currency unit Rials vs Tomans, net vs gross).
  - Store results in `flags` and `missing_items` tables and emit `separ.review.completed`.

### Decision 6: Knowledge Base & RAG Guardrails (`separ-law`)
- **Choice**:
  - Ingest the official Labor Law markdown chunks (`docs/iran-work-law/en-work-law/chunk_*.md` and `docs/iran-work-law/fa-work-law.md`) into a structured `provisions` table with article numbers and topic tags.
  - Implement pgvector embeddings with semantic retrieval.
  - Implement strict citation validation: if an answer cannot be grounded in a retrieved provision, fallback to: *"پاسخ قطعی در متن قانون کار برای این پرسش یافت نشد. پیشنهاد می‌شود با یک وکیل پایه یک مشورت کنید."*
- **Rationale**: Prevents hallucination of nonexistent articles (avoiding the DoNotPay cautionary tale noted in `spec.md`).

### Decision 7: Frontend Reactive State & API Integration
- **Choice**:
  - Replace static props in `SummaryCard.tsx` with dynamic state driven by API polling/SSE on `/api/v1/cases/{caseId}/review`.
  - Wire `apps/web/src/app/calculators/page.tsx` with React state and live POST calls to `/api/v1/calculations/net-pay` and `/api/v1/calculations/severance`.
  - Wire `BookingModal.tsx` into the UI on the contract summary and guides pages.
  - Use `process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'` for client calls.

### Decision 8: Test Suite Remediation
- **Choice**:
  - Add missing dependencies (`pyjwt`, `pydantic-settings`, `google-genai`, `pytest-asyncio`) to `apps/api/pyproject.toml`.
  - Fix contract test assertions in `test_calculators.py` to assert exact expected output numbers (e.g. `net_pay`, `insurance`, `tax`) instead of status code ranges.
  - Implement Playwright E2E journey in `test_contract_review.spec.ts` testing file selection, upload, and dynamic flag rendering.

# Implementation Tasks: Separ MVP Remediation & Completion

**Branch**: `specs` | **Date**: 2026-10-15 | **Plan**: [plan.md](plan.md)

---

## Phase 1: Setup & Project Hygiene

**Purpose**: Fix broken packaging, dependencies, and critical character encoding issues across the codebase.

- [x] T001 Fix character encoding corruption (Mojibake) in `apps/web/dictionaries/fa.json` and restore all Persian text as clean UTF-8 without BOM
- [x] T002 [P] Clean up corrupted Persian strings in `apps/web/src/app/layout.tsx` and `apps/web/src/components/HeaderActions.tsx`
- [x] T003 [P] Add missing dependencies (`pyjwt>=2.9.0`, `pydantic-settings>=2.5.0`, `pytest-asyncio>=0.24.0`) to `apps/api/pyproject.toml`
- [x] T004 [P] Define executable console script entrypoints (`separ_api`, `separ_review`, `separ_law`) in `apps/api/pyproject.toml`, `apps/review/pyproject.toml`, and `apps/law/pyproject.toml`
- [x] T005 [P] Add `test` and `test:e2e` scripts and install dev dependencies (`@playwright/test`) in `apps/web/package.json`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core database schema, dynamic 12-factor configuration, and event pipeline prerequisites.

**⚠️ CRITICAL**: All user stories depend on this foundation.

- [x] T006 Implement dynamic settings loader reading `DATABASE_URL`, `KAFKA_BROKERS`, `CORS_ORIGINS` from environment in `apps/api/src/settings.py`
- [x] T007 Update `apps/api/src/database.py` to use dynamic settings and configure SQLAlchemy 2.1 async engine with schema support
- [x] T008 Initialize Alembic configuration and async migration environment in `apps/api/alembic.ini` and `apps/api/migrations/env.py`
- [x] T009 Generate baseline Alembic migration script in `apps/api/migrations/versions/0001_initial_schema.py` creating tables for `cases`, `case_documents`, `review_jobs`, `clauses`, `flags`, `missing_items`, `rule_sets`, `calculations`, `questions`, `lawyers`, `consultations`, and `case_shares`
- [x] T010 [P] Implement event bus abstraction with non-blocking error handling when Kafka is unavailable in `apps/api/src/events.py`

**Checkpoint**: Database migrations executable, settings dynamic, packaging valid.

---

## Phase 3: User Story 1 - Contract Review MVP (Priority: P1) 🎯 MVP

**Goal**: Enable users to upload employment contracts, parse clauses, detect labor law violations (Safteh, probation, penalty, insurance), display live summary cards, and generate polite negotiation texts.

**Independent Test**: Upload a sample contract with a 6-month probation and promissory note; verify `conflict` and `high_risk` flags with Article 11 and Safteh citations appear in the UI under 40s.

### Tests for User Story 1

- [x] T011 [P] [US1] Write integration test verifying case creation and document upload flow in `apps/api/tests/integration/test_contract_upload.py`
- [x] T012 [P] [US1] Write contract test for review retrieval endpoint `/api/v1/cases/{id}/review` in `apps/api/tests/contract/test_review_contract.py`
- [x] T013 [P] [US1] Implement Playwright E2E journey testing file upload and flag display in `apps/web/tests/e2e/test_contract_review.spec.ts`

### Implementation for User Story 1

- [x] T014 [US1] Implement `create_case` and `get_case` methods in `apps/api/src/services/cases.py`
- [x] T015 [US1] Implement `GET /api/v1/cases/{case_id}/review` endpoint returning parsed flags, missing items, and negotiation text in `apps/api/src/api/routes/cases.py`
- [x] T016 [US1] Implement contract clause segmentation and rule-checking logic (Article 11 probation cap, Article 148 insurance requirement) in `apps/review/src/worker.py`
- [x] T017 [US1] Implement negotiation text generator based on flagged clauses in `apps/review/src/negotiation.py`
- [x] T018 [US1] Update `apps/web/src/components/Review/UploadForm.tsx` to handle file upload, use `process.env.NEXT_PUBLIC_API_URL`, and notify parent of case ID
- [x] T019 [US1] Connect `apps/web/src/components/Review/SummaryCard.tsx` and `apps/web/src/app/page.tsx` to fetch and render live review flags and missing items dynamically

**Checkpoint**: User Story 1 is fully functional and independently verifiable.

---

## Phase 4: User Story 2 - Calculators & Annual Rules (Priority: P2)

**Goal**: Deliver deterministic, 100% legal-rate-backed calculators for Net Pay, Severance, and Eidi based on official 1404 and 1405 Labor Law tables without any LLM.

**Independent Test**: Submit gross salary 250,000,000 Rials with 1 child for year 1404; assert exact 7% insurance deduction (17,500,000 Rials), progressive tax calculation, child allowance, and net pay.

### Tests for User Story 2

- [x] T020 [P] [US2] Update `apps/api/tests/contract/test_calculators.py` to assert exact mathematical outputs and tax deductions instead of status code ranges

### Implementation for User Story 2

- [x] T021 [US2] Implement pure deterministic labor law calculation engine supporting 1404 and 1405 tables in `apps/api/src/calc/engine.py`
- [x] T022 [US2] Wire `CalculationService` in `apps/api/src/services/calculations.py` to use `engine.py` for Net Pay, Severance, and Eidi
- [x] T023 [US2] Implement POST `/api/v1/calculations/eidi` endpoint in `apps/api/src/api/routes/calculations.py`
- [x] T024 [US2] Convert `apps/web/src/app/calculators/page.tsx` into a fully interactive client component with form inputs, live calculations, and deduction breakdown tables

**Checkpoint**: User Stories 1 and 2 operate independently with verified mathematical precision.

---

## Phase 5: User Story 3 - Q&A, Guides, and Complaints (Priority: P3)

**Goal**: Provide grounded legal Q&A citing specific Iranian Labor Law articles, step-by-step complaint guides, and printable letter templates with Jalali dates.

**Independent Test**: Query *"آیا در دوره آزمایشی بیمه الزامی است؟"* and verify response cites Article 148; download a complaint letter and verify proper text formatting.

### Tests for User Story 3

- [x] T025 [P] [US3] Write unit test for article retrieval and grounded citation validator in `apps/api/tests/unit/test_qa_retrieval.py`

### Implementation for User Story 3

- [x] T026 [US3] Implement chunked legal corpus indexer in `apps/law/src/indexer.py` reading statutory articles from `docs/iran-work-law/`
- [x] T027 [US3] Refactor `POST /api/v1/questions` in `apps/api/src/api/routes/questions.py` to use chunk retrieval and enforce citation guardrails with fallback
- [x] T028 [US3] Update `handleDownloadPDF` in `apps/web/src/app/guides/GuidesClient.tsx` to generate styled printable complaint letters with Jalali dates

**Checkpoint**: Q&A and complaint templates are grounded and legally verified.

---

## Phase 6: User Story 4 - Lawyer Consultation (Priority: P4)

**Goal**: Enable users to view verified labor lawyers, schedule 30-minute consultation slots, and securely share their contract review summary.

**Independent Test**: Open consultation booking modal, select lawyer and date, submit booking, and verify status is confirmed.

### Implementation for User Story 4

- [x] T029 [P] [US4] Implement `GET /api/v1/lawyers` directory endpoint in `apps/api/src/api/routes/lawyers.py`
- [x] T030 [US4] Integrate and render `BookingModal.tsx` in `apps/web/src/app/page.tsx` and `apps/web/src/app/guides/page.tsx` with live lawyer fetching

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: Golden rule compliance, CI verification, documentation updates, and quickstart execution.

- [x] T031 [P] Run `pytest` across all test suites and verify 100% pass rate
- [x] T032 [P] Run Next.js production build `npm run build` in `apps/web` and verify 0 warnings
- [x] T033 Verify Docker Compose services (`api`, `web`, `review`, `law`, `postgres`) startup with `compose.yaml`
- [x] T034 Execute end-to-end verification scenarios per `specs/quickstart.md` and record results

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: Must run first — fixes encoding and missing package dependencies.
- **Foundational (Phase 2)**: Depends on Setup — unblocks database access and settings.
- **User Stories (Phase 3–6)**: Can proceed sequentially or in parallel once Phase 2 is complete.
  - Phase 3 (US1 - Contract Review) is the primary MVP.
  - Phase 4 (US2 - Calculators) runs independently.
  - Phase 5 (US3 - Q&A) depends on knowledge corpus.
  - Phase 6 (US4 - Lawyers) links to review cases.
- **Polish (Phase 7)**: Requires all target user stories to be complete.

### Parallel Execution Examples

```bash
# Phase 1 Parallel Group:
T001 (fa.json encoding) & T002 (layout strings) & T003 (api pyproject) & T004 (scripts) & T005 (web package.json)

# Phase 2 Parallel Group:
T006 (settings.py) & T010 (events.py)

# Phase 3 Tests Parallel Group:
T011 (test_contract_upload.py) & T012 (test_review_contract.py) & T013 (test_contract_review.spec.ts)
```

---

## Implementation Strategy

1. **Step 1: Hygiene & Foundation (Phases 1 & 2)**
   - Eliminate all Mojibake so Persian text is readable.
   - Setup Alembic and apply migrations so Postgres tables exist.
   - Fix `pyproject.toml` so pytest runs.
2. **Step 2: MVP Delivery (Phase 3 - Contract Review)**
   - Wire `create_case`, `UploadForm`, `SummaryCard`, and `ReviewWorker`.
   - Validate User Story 1 end-to-end.
3. **Step 3: Deterministic Calculators (Phase 4)**
   - Deliver real 1404/1405 calculation engine and interactive form.
4. **Step 4: Q&A & Lawyer Consultation (Phases 5 & 6)**
   - Grounded legal search and booking modal.
5. **Step 5: Golden Rules Verification (Phase 7)**
   - Clean CI, Green pytest, Clean Next.js build.
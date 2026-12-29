# Implementation Plan: Separ MVP Remediation & Completion

**Branch**: `specs` | **Date**: 2026-10-15 | **Spec**: [spec.md](spec.md)

---

## 1. Summary

Remediate and complete the Separ MVP to achieve market-ready status in full alignment with `specs/spec.md`, the Resana Constitution, and the Resana Engineering Handbook. Separ delivers automated employment contract review, deterministic wage and severance calculations based on official Iranian Labor Law annual tables, grounded legal Q&A with statutory citations, complaint guides, and lawyer consultation.

---

## 2. Technical Context

- **Backend**: Python 3.14 + FastAPI (`apps/api`)
- **Frontend**: Next.js 16 + React 19 + TypeScript + Tailwind CSS v4 (`apps/web`)
- **Workers**: Asynchronous event-driven Python 3.14 services (`apps/review`, `apps/law`)
- **Storage**: PostgreSQL 18 with `pgvector` extension; Valkey (Redis-compatible) cache
- **Event Bus**: Kafka / Redpanda (`confluent-kafka` async event streaming)
- **Testing**: `pytest` + `pytest-asyncio` (backend), Playwright (E2E)
- **Target Platform**: Kubernetes (Helm/Argo CD) per Resana Kubernetes Agent Rules (RKAR)
- **Scale/Performance Target**: 5-page contract review < 40s (p50); pure deterministic calculation < 5ms

---

## 3. Constitution Check

*GATE: Must pass before Phase 0 research. Re-evaluated post-design.*

- [x] **Full Stack Implementation**: Independent microservice spanning Next.js 16 frontend, FastAPI Python 3.14 backend, workers, and PostgreSQL 18.
- [x] **Seamless Connectivity**: Frontend dynamically connected to backend via environment-based API URLs; backend connected to Postgres via Alembic migrations.
- [x] **Resana Core Ecosystem**: Integrated event interfaces for Identity, Files, Documents, and Admin reference packs.
- [x] **Design System Compliance**: Day, Night, and Dark-Blue themes; native CSS variables; authentic Persian typography with `IRANYekan` font and English `Cube` font.
- [x] **UI Localization**: Clean UTF-8 JSON dictionaries (`fa.json`, `en.json`) without BOM; zero hardcoded UI strings.
- [x] **Golden Rules Adherence**: Green CI mandate; signed GHCR container images; 12-factor configuration.

---

## 4. Project Structure

```text
separ/
├── apps/
│   ├── api/                      # FastAPI Backend
│   │   ├── main.py               # Application factory & console entrypoint
│   │   ├── pyproject.toml        # Dependencies & console scripts
│   │   ├── migrations/           # Alembic async migration environment
│   │   ├── src/
│   │   │   ├── api/              # Routers (cases, calculations, questions, lawyers, auth)
│   │   │   ├── calc/             # Pure deterministic calculation engine (separ-calc)
│   │   │   ├── models/           # SQLAlchemy 2.1 declarative models
│   │   │   ├── services/         # CaseService, CalculationService, LawyerService
│   │   │   ├── database.py       # Configurable async database engine
│   │   │   └── events.py         # Kafka event bus publisher & subscriber
│   │   └── tests/
│   │       ├── contract/         # Rigorous calculator contract tests
│   │       └── integration/      # Contract review integration tests
│   ├── review/                   # Worker: Contract parsing & clause rule engine
│   │   ├── pyproject.toml
│   │   └── src/worker.py
│   ├── law/                      # Worker: Legal knowledge base & pgvector RAG
│   │   ├── pyproject.toml
│   │   └── src/rag_worker.py
│   └── web/                      # Next.js 16 Web Application
│       ├── dictionaries/         # Clean UTF-8 JSON dictionaries (fa.json, en.json)
│       ├── src/
│       │   ├── app/              # App router pages (review, calculators, guides, admin)
│       │   ├── components/       # Layout, HeaderControls, UploadForm, SummaryCard, BookingModal
│       │   ├── hooks/            # Dynamic theme & locale state
│       │   └── i18n.ts           # Direction and font mapping
│       └── tests/e2e/            # Playwright end-to-end journey tests
├── deploy/
│   ├── docker/                   # Multi-stage Dockerfiles
│   └── helm/separ/               # Helm charts complying with RKAR
├── docs/                         # Iran Work Law corpus, ADRs, runbooks
└── specs/                        # Specifications, plans, data models, contracts, tasks
```

---

## 5. Architectural Remediation Highlights

1. **Text Encoding Restoration**: Clean up all corrupted Persian Mojibake in `fa.json` and React components.
2. **Schema & Migration Foundation**: Deliver an executable Alembic setup that automatically provisions all 12 tables across the isolated Postgres schemas.
3. **Deterministic Calculators**: Implement real 1404 and 1405 Iranian Labor Law formulas without LLM involvement.
4. **End-to-End Contract Review**: Implement missing `CaseService.create_case` and wire the Next.js frontend to stream real analysis results into the `SummaryCard`.
5. **Grounded Legal Q&A**: Upgrade `questions.py` to perform chunk-based article retrieval with mandatory statutory citations.
6. **Test Suite Modernization**: Repair test dependencies (`pyjwt`, `pydantic-settings`) and replace hollow assertions with strict verification.
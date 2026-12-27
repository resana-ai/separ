<!--
Sync Impact Report:
- The constitution establishes Separ as an independent microservice within resana-ai.
- Implements full-stack scope rules (Next.js 16, FastAPI Python 3.14, Postgres 18).
- Mandates UI localization (Persian/English) and theme adherence (day, night, dark-blue).
- Mandates Core integrations for Identity, Billing, Kafka, and OCR.
-->
# Separ Constitution
<!-- The governing principles for the Separ microservice -->

## Core Principles

### I. Full Stack Implementation
Separ must be implemented entirely as a complete and independent microservice. It includes all components from the frontend (Next.js 16) to the backend (Python 3.14 + FastAPI) and database (PostgreSQL 18) as a cohesive whole.

### II. Seamless Frontend-Backend Connectivity
The frontend must integrate efficiently with the backend API, and the backend must reliably connect with the database. Functionality and real-time data flow are critical priorities for accurate offer calculation and review.

### III. Core Ecosystem Integration
Separ is part of the broader `resana-ai` talent service. While independent, it relies on `resana-backend` (Core) for shared responsibilities such as OIDC identity, billing, file storage, document OCR, AI gateways, and Kafka events.

### IV. Brand and Design Alignment
Separ must strictly adhere to the UI tokens and designs specified in the `resana-pack/brand` design system. This includes the mandatory implementation of the `day`, `night`, and `dark-blue` themes, as well as full bilingual support (English LTR, Persian RTL).

### V. Golden Rule Compliance
Separ development must abide by the Resana Engineering Handbook's non-negotiable rules:
1. No merge without green CI.
2. Only signed images from GHCR run in the cluster (Kyverno).
3. No release without up-to-date documentation and screenshots.

## Architecture & Ecosystem Constraints

**Frontend (`separ-web`):**
- Next.js 16 with React 19.
- Tailwind CSS v4.
- Minimalist approach; no heavy component libraries, utilizing native CSS variables.

**Backend (`separ-api`):**
- Python 3.14 and FastAPI.
- Deterministic calculation modules (`separ-calc`) and legal knowledge base workers (`separ-law`).

**Database:**
- Dedicated PostgreSQL 18 instance with isolated schemas.

## UI & Theme Guidelines

- The application must support three standard themes via the `data-theme` attribute: `day`, `night`, `dark-blue`.
- **Localization:** Persian RTL using `IRANYekan` font, English LTR using `Cube` font. 
- Use native CSS variables (e.g., `--color-primary`, `--color-bg-base`) rather than hardcoding Tailwind colors.

## Governance

- The Constitution supersedes all other practices for the Separ microservice.
- All Pull Requests must verify compliance with the architecture, ecosystem integration points, and Resana's overarching design system.
- Structural amendments to Separ must include documentation updates, architectural approval, and a corresponding schema migration plan if applicable.

**Version**: 1.0.0 | **Ratified**: 2026-10-10 | **Last Amended**: 2026-10-10

# Separ Quickstart & Validation Guide

**Feature**: Separ MVP  
**Scope**: End-to-End local validation and test execution  

---

## 1. Prerequisites

- Python 3.14 (with `uv` or virtualenv)
- Node.js 22+ (with `npm` or `pnpm`)
- PostgreSQL 18 (local instance or Docker container)

---

## 2. Environment Setup

### Backend (`apps/api`)
```bash
# Activate virtual environment
.\.venv\Scripts\Activate.ps1

# Install dependencies
pip install -e ./apps/api

# Run database migrations
cd apps/api
alembic upgrade head
cd ../..
```

### Frontend (`apps/web`)
```bash
cd apps/web
npm install
npm run build
cd ../..
```

---

## 3. Automated Validation

### Backend Contract and Unit Tests
```bash
.\.venv\Scripts\python -m pytest apps/api/tests/ -v
```
**Expected Outcome**: All contract and integration tests pass with 0 errors and 0 skipped.

### Frontend Compilation & E2E Tests
```bash
cd apps/web
npm run build
npx playwright test
cd ../..
```
**Expected Outcome**: Clean Next.js build without hydration warnings or encoding errors.

---

## 4. End-to-End User Journeys to Verify

### Scenario 1: Contract Review Workflow (MVP)
1. Navigate to `http://localhost:3000`.
2. Verify page loads in Persian (RTL) with proper `IRANYekan` typography and clean UTF-8 text without Mojibake.
3. Upload a sample contract PDF via the upload area.
4. Verify dynamic progress transition from `uploaded` -> `parsing` -> `completed`.
5. Observe Summary Card displaying genuine counts (`conflicts`, `high_risk`, `missing`) with legal article citations.

### Scenario 2: Deterministic Wage & Severance Calculator
1. Navigate to `/calculators`.
2. Input Gross Salary: `250,000,000 Rials` with 1 child.
3. Click "محاسبه" (Calculate).
4. Verify response renders the 7% insurance deduction (`17,500,000 Rials`), progressive tax breakdown, child allowance, and final net pay with citations.
5. Input Severance parameters: Base salary `120,000,000 Rials`, 450 days worked. Verify exact statutory severance calculation.

### Scenario 3: Labor Law Q&A
1. Navigate to `/guides` and click the "پرسش و پاسخ" (Q&A) tab.
2. Ask: *"آیا در دوره آزمایشی کارفرما می‌تواند من را بیمه نکند؟"*
3. Verify cited answer citing Article 148 of Iranian Labor Law with confidence indicator.

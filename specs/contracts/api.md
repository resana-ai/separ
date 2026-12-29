# Separ API Contracts

**Base URL**: `/api/v1`  
**Security**: OIDC Bearer Token (`Authorization: Bearer <token>`)

---

## 1. Cases & Contract Review

### `POST /api/v1/cases`
Creates a new case for contract or offer review.

- **Request Headers**: `Authorization: Bearer <token>`
- **Request Body**:
  ```json
  {
    "title": "بررسی قرارداد همکاری",
    "kind": "contract"
  }
  ```
- **Response `201 Created`**:
  ```json
  {
    "id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
    "status": "open",
    "kind": "contract",
    "title": "بررسی قرارداد همکاری",
    "created_at": "2026-10-15T10:00:00Z"
  }
  ```

### `POST /api/v1/cases/{case_id}/documents`
Uploads a contract file (PDF or image) to initiate parsing and review.

- **Request**: `multipart/form-data` with `file: <binary>`
- **Response `202 Accepted`**:
  ```json
  {
    "id": "7ca85f64-5717-4562-b3fc-2c963f66afb2",
    "case_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
    "version": 1,
    "status": "uploaded"
  }
  ```

### `GET /api/v1/cases/{case_id}/review`
Retrieves the comprehensive review results, flags, missing items, and negotiation text.

- **Response `200 OK`**:
  ```json
  {
    "case_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
    "document_id": "7ca85f64-5717-4562-b3fc-2c963f66afb2",
    "status": "completed",
    "summary": {
      "conflicts": 1,
      "high_risk": 2,
      "ambiguous": 1,
      "missing": 3
    },
    "flags": [
      {
        "id": "9ca85f64-5717-4562-b3fc-2c963f66afc1",
        "severity": "conflict",
        "title": "دوره آزمایشی بیش از سقف قانونی",
        "clause_quote": "مدت دوره آزمایشی ۶ ماه تعیین می‌گردد.",
        "explanation": "بر اساس قانون کار، دوره آزمایشی برای کارگران ساده حداکثر ۱ ماه و برای کارگران ماهر حداکثر ۳ ماه است.",
        "citation": "ماده ۱۱ قانون کار",
        "recommendation": "درخواست کاهش دوره آزمایشی به حداکثر ۳ ماه"
      }
    ],
    "missing_items": [
      {
        "item_code": "insurance_start_date",
        "title": "تاریخ شروع بیمه تامین اجتماعی",
        "description": "بیمه کارگر از اولین روز اشتغال الزامی است و دوره آزمایشی را نیز شامل می‌شود.",
        "citation": "ماده ۱۴۸ قانون کار"
      }
    ],
    "negotiation_text": "با سلام و احترام، ضمن تشکر از پیشنهاد همکاری، پیرامون مفاد پیش‌نویس قرارداد چند نکته جهت تطابق با قانون کار و توافق دوجانبه به استحضار می‌رسد..."
  }
  ```

---

## 2. Deterministic Labor Law Calculators

### `POST /api/v1/calculations/net-pay`
Computes net salary, social security deduction, and income tax breakdown.

- **Request Body**:
  ```json
  {
    "gross_salary": 250000000,
    "children_count": 1,
    "year": 1404
  }
  ```
- **Response `200 OK`**:
  ```json
  {
    "year": 1404,
    "gross_salary": 250000000,
    "social_security_employee": 17500000,
    "taxable_salary": 232500000,
    "tax_amount": 10500000,
    "child_allowance": 7166184,
    "net_pay": 229166184,
    "breakdown": [
      { "item": "Gross Salary", "amount": 250000000 },
      { "item": "Employee Insurance (7%)", "amount": -17500000, "source": "Social Security Law Art 28" },
      { "item": "Salary Tax", "amount": -10500000, "source": "1404 Budget Law" },
      { "item": "Child Allowance", "amount": 7166184, "source": "Labor Law Art 86" }
    ]
  }
  ```

### `POST /api/v1/calculations/severance`
Computes statutory end-of-service severance (Sanawat) based on base daily wage and days worked.

- **Request Body**:
  ```json
  {
    "base_monthly_salary": 120000000,
    "days_worked": 450
  }
  ```
- **Response `200 OK`**:
  ```json
  {
    "days_worked": 450,
    "daily_rate": 4000000,
    "severance_amount": 147945205,
    "formula": "(Base Monthly Salary / 365) * 30 * (Days Worked / 365)",
    "citation": "ماده ۲۴ قانون کار"
  }
  ```

---

## 3. Q&A and Complaint Guides

### `POST /api/v1/questions`
Submits a legal question for cited retrieval.

- **Request Body**:
  ```json
  {
    "text": "آیا در دوره آزمایشی کارفرما می‌تواند من را بیمه نکند؟"
  }
  ```
- **Response `200 OK`**:
  ```json
  {
    "id": "5ca85f64-5717-4562-b3fc-2c963f66afd5",
    "text": "آیا در دوره آزمایشی کارفرما می‌تواند من را بیمه نکند؟",
    "answer": "خیر. کارفرما مکلف است از اولین روز اشتغال، کارگر را نزد سازمان تامین اجتماعی بیمه کند. دوره آزمایشی جزو سابقه کاری محسوب شده و عدم بیمه در این مدت تخلف قانونی است.",
    "sources_used": [
      "ماده ۱۴۸ قانون کار",
      "ماده ۳۶ قانون تامین اجتماعی"
    ],
    "status": "answered"
  }
  ```

---

## 4. Asynchronous Events (Kafka)

| Event Name | Producer | Consumer | Payload Highlights |
|---|---|---|---|
| `core.file.scanned` | Core `files` | `separ-review` | `document_id`, `case_id`, `file_id`, `scan_status` |
| `separ.review.completed` | `separ-review` | `separ-api` | `case_id`, `document_id`, `flags_count`, `summary` |
| `core.reference.released` | Core `admin` | `separ-calc` | `year`, `rule_set_version`, `approved_tables` |
| `separ.case.deleted` | `separ-api` | Core `audit` | `case_id`, `user_id`, `deleted_at` |

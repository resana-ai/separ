# Data Model: Separ MVP

**Feature**: Separ MVP  
**Storage Engine**: PostgreSQL 18 with `pgvector` extension  
**Isolation**: Schema-per-domain (`separ_api`, `separ_calc`, `separ_law`, `separ_lawyers`, `separ_review`)  

---

## 1. Schema: `separ_api` & `separ_review`

### `cases`
Represents an individual user evaluation case (offer, contract, dispute, settlement).

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | UUID | Primary Key, default `gen_random_uuid()` | Unique case identifier |
| `user_id` | VARCHAR(128) | Indexed, NOT NULL | OIDC subject identifier |
| `kind` | VARCHAR(32) | NOT NULL, Check in (`offer`, `contract`, `dispute`, `settlement`) | Type of case |
| `title_enc` | TEXT | NOT NULL | Title encrypted or plaintext display |
| `status` | VARCHAR(32) | NOT NULL, default `'open'` (`open`, `archived`, `deleted`) | Lifecycle status |
| `created_at` | TIMESTAMPTZ | NOT NULL, default `NOW()` | Creation timestamp |
| `updated_at` | TIMESTAMPTZ | NOT NULL, default `NOW()` | Last update timestamp |

### `case_documents`
Uploaded contract files and versions associated with a case.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | UUID | Primary Key | Unique document identifier |
| `case_id` | UUID | Foreign Key -> `cases(id)` ON DELETE CASCADE | Parent case |
| `file_id` | VARCHAR(256) | NOT NULL | Resana Core Files storage reference |
| `version` | INTEGER | NOT NULL, default 1 | Monotonically increasing version |
| `status` | VARCHAR(32) | NOT NULL, default `'uploaded'` (`uploaded`, `scanned`, `parsed`, `failed`) | Processing state |
| `created_at` | TIMESTAMPTZ | NOT NULL, default `NOW()` | Upload timestamp |

### `clauses`
Extracted clauses from a parsed contract document.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | UUID | Primary Key | Clause identifier |
| `document_id` | UUID | Foreign Key -> `case_documents(id)` ON DELETE CASCADE | Associated document |
| `sequence` | INTEGER | NOT NULL | Clause order in document |
| `clause_type` | VARCHAR(64) | NOT NULL | Classified type (e.g. `probation`, `penalty`, `wage`, `hours`) |
| `raw_text` | TEXT | NOT NULL | Verbatim extracted clause text |
| `parameters` | JSONB | NOT NULL, default `'{}'` | Extracted values (duration, amount, unit) |

### `flags`
Violations, high-risk items, or ambiguities detected in contract clauses.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | UUID | Primary Key | Flag identifier |
| `document_id` | UUID | Foreign Key -> `case_documents(id)` ON DELETE CASCADE | Associated document |
| `clause_id` | UUID | Foreign Key -> `clauses(id)` ON DELETE SET NULL, Nullable | Associated clause |
| `severity` | VARCHAR(32) | NOT NULL, Check in (`conflict`, `high_risk`, `ambiguous`, `missing`) | Risk severity |
| `title` | VARCHAR(256) | NOT NULL | Short summary of issue |
| `explanation` | TEXT | NOT NULL | Plain-language explanation for worker |
| `citation` | VARCHAR(256) | NOT NULL | Legal provision citation (e.g. `ماده ۱۱ قانون کار`) |
| `recommendation`| TEXT | NULLABLE | Suggested counter-proposal or negotiation tip |

### `missing_items`
Mandatory statutory elements missing from the employment contract.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | UUID | Primary Key | Item identifier |
| `document_id` | UUID | Foreign Key -> `case_documents(id)` ON DELETE CASCADE | Associated document |
| `item_code` | VARCHAR(64) | NOT NULL | e.g. `insurance_start_date`, `job_description`, `workplace` |
| `title` | VARCHAR(256) | NOT NULL | Human-readable title |
| `description` | TEXT | NOT NULL | Why this item is legally required |
| `citation` | VARCHAR(256) | NOT NULL | Legal article citation |

---

## 2. Schema: `separ_calc`

### `rule_sets`
Annual labor law rate tables approved by legal experts.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `year` | INTEGER | Primary Key | Jalali calendar year (e.g. 1404, 1405) |
| `status` | VARCHAR(32) | NOT NULL, default `'approved'` (`draft`, `approved`, `stale`) | Approval status |
| `daily_minimum_wage` | NUMERIC(18, 0) | NOT NULL | Minimum daily wage in Rials |
| `monthly_housing_allowance` | NUMERIC(18, 0) | NOT NULL | Hagh Maskan in Rials |
| `monthly_consumables_allowance`| NUMERIC(18, 0) | NOT NULL | Boneh in Rials |
| `child_allowance_daily_factor` | NUMERIC(5, 2) | NOT NULL, default 3.00 | Daily wage multiplier per child |
| `tax_exemption_monthly` | NUMERIC(18, 0) | NOT NULL | Monthly salary tax exemption ceiling |
| `tax_brackets` | JSONB | NOT NULL | Progressive tax bracket rules |
| `social_security_employee_rate`| NUMERIC(5, 4) | NOT NULL, default 0.0700 | 7% employee contribution |
| `severance_days_per_year` | NUMERIC(5, 2) | NOT NULL, default 30.00 | Days of base salary per full year |
| `eidi_min_multiplier` | NUMERIC(5, 2) | NOT NULL, default 2.00 | Minimum Eidi multiplier (60 days) |
| `eidi_max_multiplier` | NUMERIC(5, 2) | NOT NULL, default 3.00 | Maximum Eidi multiplier (90 days) |

### `calculations`
Saved user calculation records.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | UUID | Primary Key | Calculation record identifier |
| `user_id` | VARCHAR(128) | Indexed, Nullable | Associated user if signed in |
| `calc_type` | VARCHAR(32) | NOT NULL (`net_pay`, `severance`, `eidi`, `overtime`) | Calculation category |
| `year` | INTEGER | Foreign Key -> `rule_sets(year)` | Rate table year applied |
| `inputs` | JSONB | NOT NULL | User input parameters |
| `results` | JSONB | NOT NULL | Computed line items and totals |
| `created_at` | TIMESTAMPTZ | NOT NULL, default `NOW()` | Timestamp |

---

## 3. Schema: `separ_law`

### `provisions`
Official articles, regulations, and circulars of Iranian labor law.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | UUID | Primary Key | Provision identifier |
| `article_number` | VARCHAR(32) | NOT NULL | Article identifier (e.g. `Article 11`, `Article 24`) |
| `title` | VARCHAR(256) | NOT NULL | Topic title |
| `text_fa` | TEXT | NOT NULL | Full Persian statutory text |
| `text_en` | TEXT | NULLABLE | English translation chunk |
| `category` | VARCHAR(64) | NOT NULL | Category (e.g. `probation`, `termination`, `wages`, `insurance`) |
| `embedding` | VECTOR(768) | NULLABLE | pgvector semantic embedding |

### `questions`
Q&A query logs, answers, and legal citations.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | UUID | Primary Key | Question identifier |
| `user_id` | VARCHAR(128) | Indexed, Nullable | User identifier |
| `question_text` | TEXT | NOT NULL | User query |
| `answer_text` | TEXT | NOT NULL | Grounded answer |
| `sources` | JSONB | NOT NULL, default `'[]'` | List of cited provisions and articles |
| `status` | VARCHAR(32) | NOT NULL, default `'answered'` (`pending`, `answered`, `no_answer`, `error`) | Status |
| `created_at` | TIMESTAMPTZ | NOT NULL, default `NOW()` | Timestamp |

---

## 4. Schema: `separ_lawyers`

### `lawyers`
Verified labor lawyers available for consultation.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | UUID | Primary Key | Lawyer identifier |
| `full_name` | VARCHAR(128) | NOT NULL | Lawyer full name |
| `license_number`| VARCHAR(64) | NOT NULL, UNIQUE | Bar Association license number |
| `hourly_rate` | NUMERIC(18, 0) | NOT NULL | Consultation rate in Rials |
| `is_active` | BOOLEAN | NOT NULL, default TRUE | Active directory listing |

### `consultations`
Scheduled consultation bookings.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | UUID | Primary Key | Booking identifier |
| `lawyer_id` | UUID | Foreign Key -> `lawyers(id)` | Selected lawyer |
| `user_id` | VARCHAR(128) | NOT NULL | Booking user |
| `case_id` | UUID | Foreign Key -> `cases(id)`, Nullable | Optional shared case |
| `start_time` | TIMESTAMPTZ | NOT NULL | Scheduled start |
| `end_time` | TIMESTAMPTZ | NOT NULL | Scheduled end (start + 30 min) |
| `status` | VARCHAR(32) | NOT NULL, default `'confirmed'` (`pending`, `confirmed`, `completed`, `cancelled`) | Status |
| `notes` | TEXT | NULLABLE | Pre-consultation user notes |

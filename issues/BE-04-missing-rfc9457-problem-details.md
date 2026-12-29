# Issue BE-04: Missing RFC 9457 Problem Details Error Formatting

**Category:** API Standards / Contract Compliance  
**Severity:** **Medium**  
**Affected Component:** `apps/api/src/api/routes/*`  
**Handbook Reference:** §6.1, §6.5; Specification §4, §7  

---

## 1. Problem Description

Currently, errors across the FastAPI routers (`cases.py`, `auth.py`, `lawyers.py`) are raised using standard FastAPI `HTTPException`:

```python
raise HTTPException(status_code=404, detail="Case not found")
raise HTTPException(status_code=401, detail="Not authenticated")
```

This returns a generic FastAPI JSON payload:
```json
{
  "detail": "Case not found"
}
```

## 2. Why This Violates Resana Architectural Standards

Handbook §6.1 & §6.5 explicitly mandate that **all Resana APIs must implement RFC 9457 ("Problem Details for HTTP APIs")**:
- Content-Type must be `application/problem+json`.
- Payload structure must contain:
  - `type`: URI identifying the problem type (e.g., `https://separ.resana.ai/problems/not-found`).
  - `title`: Short, human-readable summary of the problem type.
  - `status`: HTTP status code.
  - `detail`: Human-readable explanation specific to this occurrence.
  - `instance`: URI reference identifying the specific occurrence of the problem.
  - `code`: Machine-readable slug (e.g., `not_found`).
  - `trace_id`: OpenTelemetry active span trace ID for distributed tracing and customer support.

Example RFC 9457 payload expected by frontend clients:
```json
{
  "type": "https://separ.resana.ai/problems/not-found",
  "title": "Case not found",
  "status": 404,
  "detail": "Case with ID cs_01JC2K7Z1BX was not found.",
  "instance": "/v1/cases/cs_01JC2K7Z1BX",
  "code": "not_found",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

## 3. Remediation Strategy

1. **Install RFC 9457 Exception Handler:**
   Implement a `Problem` exception class and custom exception handlers on the `FastAPI` instance:
   ```python
   class Problem(Exception):
       def __init__(self, status: int, slug: str, title: str, detail: str | None = None, **extra): ...
   ```
2. **Replace Raw `HTTPException`s:**
   Replace `raise HTTPException(status_code=404, detail="...")` with:
   `raise Problem(404, "not-found", "Case not found", detail=f"Case {case_id} does not exist.")`
3. **Handle Pydantic Validation Errors:**
   Map `RequestValidationError` to RFC 9457 format with `type: "https://separ.resana.ai/problems/validation-error"` and field-level error pointers.

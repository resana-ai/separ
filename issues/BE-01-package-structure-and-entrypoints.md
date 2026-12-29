# Issue BE-01: Inconsistent Module Namespaces & Container Entrypoints

**Category:** Backend Architecture / Packaging  
**Severity:** **High**  
**Affected Components:** `apps/api/`, `separ_api.py`, `deploy/docker/python.Dockerfile`, `apps/api/pyproject.toml`  
**Handbook Reference:** §5, §6.2, §10.1; RKAR Rule R-2.1  

---

## 1. Problem Description

There is a structural mismatch between how the Python backend is organized, packaged, and executed inside containers:

1. **Non-Standard Source Directory Layout:**
   In `apps/api/src/`, packages are split directly into `api/`, `calc/`, `models/`, `services/`, instead of a single root package namespace `separ_api/`:
   ```text
   # Current:
   apps/api/src/api/routes/...
   apps/api/src/services/...

   # Handbook §6.2 Mandate:
   apps/api/src/separ_api/
   ├── __main__.py
   ├── main.py
   ├── settings.py
   ├── api/v1/
   └── ...
   ```

2. **Temporary Root Shim Files:**
   The repository root contains three shim files:
   - `separ_api.py` (executes `from apps.api.main import start`)
   - `separ_law.py` (executes `from apps.law.src.rag_worker import main`)
   - `separ_review.py` (executes `from apps.review.src.worker import main`)
   
   These files were created as workarounds to run the services from the project root.

3. **Docker Entrypoint Failure:**
   In `deploy/docker/python.Dockerfile`, the runtime stage defines:
   ```dockerfile
   ENTRYPOINT ["python", "-m"]
   CMD ["separ_api"]
   ```
   When `separ-api` is installed into `/opt/venv`, running `python -m separ_api` looks for an importable module or package named `separ_api`. In `apps/api/pyproject.toml`, however, `separ_api` is defined only under `[project.scripts]`:
   ```toml
   [project.scripts]
   separ_api = "apps.api.main:start"
   ```
   Furthermore, internal imports inside `apps/api` use absolute imports like `from apps.api.src.api.routes.auth import ...`, which fail once the package is installed into site-packages or `/opt/venv`.

## 2. Impact on Production

- Running the container image with `python -m separ_api` raises `No module named separ_api`.
- Packaging builds (`uv build` or `pip install .`) produce inconsistent distributions that cannot be imported cleanly without `PYTHONPATH=.`.

## 3. Remediation Strategy

1. **Reorganize to Standard Structure:**
   Move all API files into `apps/api/src/separ_api/`:
   ```text
   apps/api/src/separ_api/
   ├── __init__.py
   ├── __main__.py          # Calls uvicorn.run("separ_api.main:app", ...)
   ├── main.py              # create_app()
   ├── settings.py
   ├── db.py
   ├── errors.py
   ├── api/v1/
   └── ...
   ```
2. **Update Internal Imports:**
   Change all internal imports to package-relative or `separ_api.*` imports:
   ```python
   # Replace: from apps.api.src.api.routes.auth import router
   # With:    from separ_api.api.v1.auth import router
   ```
3. **Remove Root Shim Scripts:**
   Delete `separ_api.py`, `separ_law.py`, and `separ_review.py` from the repository root once package entrypoints are standardized.
4. **Configure `pyproject.toml` Package Build:**
   Configure `[build-system]` using `hatchling` or `uv_build` to point directly to `separ_api`.

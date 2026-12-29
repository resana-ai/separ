# Issue ENV-01: `pytest` 9.2 vs `pytest-asyncio` 0.24 Collection Incompatibility

**Category:** Tooling & CI / Test Automation  
**Severity:** **High**  
**Affected Component:** Root `pyproject.toml`, test runner  
**Handbook Reference:** §3, §9.1  

---

## 1. Problem Description

When running test execution via `pytest` (`python -m pytest apps/api/tests/unit`), the test collection phase crashes immediately with the following error:

```text
AttributeError: 'FixtureManager' object has no attribute '_arg2fixturedefs'. Did you mean: '_arg2node2fixturedefs'?
=========================== short test summary info ===========================
ERROR apps/api/tests/unit/test_qa_retrieval.py - AttributeError: 'FixtureManager' object has no attribute '_arg2fixturedefs'...
!!!!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!!
============================== 1 error in 0.67s ===============================
```

## 2. Root Cause

1. `pytest` version 9.2.0 introduced internal refactoring in `FixtureManager`, renaming the internal attribute `_arg2fixturedefs` to `_arg2node2fixturedefs`.
2. `pytest-asyncio` versions prior to `0.25.0` (such as `0.24.0` specified in `apps/api/pyproject.toml`) directly access `_arg2fixturedefs` during test item collection.
3. When `pytest` 9.2 and `pytest-asyncio` 0.24 are installed together, any test file containing async fixtures or tests fails to collect, completely breaking the local test suite and CI pipelines.

## 3. Remediation Strategy

1. **Update Dependency Pinning in Workspace & App Configuration:**
   Update `pyproject.toml` and `apps/api/pyproject.toml` to specify compatible versions:
   ```toml
   [dependency-groups]
   dev = [
     "pytest>=9.1.0",
     "pytest-asyncio>=0.25.0",
     # or pin pytest to ~8.3 until plugins stabilize across all workspaces
   ]
   ```
2. **Explicitly Set Event Loop Scope:**
   Add default event loop configuration in `pyproject.toml`:
   ```toml
   [tool.pytest.ini_options]
   asyncio_mode = "auto"
   asyncio_default_fixture_loop_scope = "function"
   ```
3. **Re-generate Lockfile:**
   Run `uv lock --upgrade-package pytest-asyncio` to resolve the clean constraint graph.

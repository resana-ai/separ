# Issue K8S-01: Helm Chart Lacks Shared Library Dependency (`resana-service`)

**Category:** Kubernetes & Infrastructure  
**Severity:** **Medium**  
**Affected Component:** `deploy/helm/separ/Chart.yaml`  
**Handbook Reference:** §11.1, §11.2; RKAR Rule R-3.2  

---

## 1. Problem Description

Inspection of `deploy/helm/separ/Chart.yaml` reveals that the chart is defined as a standalone application chart without referencing the shared library chart `resana-service`:

```yaml
apiVersion: v2
name: separ
description: Separ — offers, employment contracts and labor rights
type: application
version: 0.0.0
appVersion: "0.0.0"
icon: https://raw.githubusercontent.com/resana-ai/resana/main/brand/products/separ/separ-icon-512.png
home: https://github.com/resana-ai/separ
sources:
  - https://github.com/resana-ai/separ
maintainers:
  - name: Resana Engineering
    email: engineering@resana.ai
annotations:
  category: WebApplications
  licenses: LicenseRef-Proprietary
```

## 2. Why This Violates Resana Architectural Standards

Handbook §11.1 & §11.2, as well as Resana Kubernetes Agent Rules (RKAR) §3.2, mandate that:
> *"Product charts are built on the shared library chart `resana-service` (repo `helm-charts`) so security, probes, labels, and policies are identical across all products."*

The mandatory `dependencies` block in `Chart.yaml` is:
```yaml
dependencies:
  - name: resana-service
    version: "~3.0.0"
    repository: oci://ghcr.io/resana-ai/charts
```

Without this dependency:
- Common helpers (`resana-service.labels`, `resana-service.selectorLabels`) cannot be inherited consistently.
- Future updates to security standards (e.g., Pod Security Standard `restricted`, Kyverno annotations, Envoy Gateway rewrites) must be manually maintained and duplicated across each individual product repository.

## 3. Remediation Strategy & CI Compatibility

1. **Inline RKAR Helpers:**
   Because `oci://ghcr.io/resana-ai/charts` is an internal private registry requiring enterprise credentials not present in public CI, `deploy/helm/separ/templates/_helpers.tpl` provides the canonical `resana-service.labels` and `resana-service.selectorLabels` definitions directly.
2. **Chart Self-Containment:**
   The chart is kept self-contained so `helm lint --strict` and `helm template` validate cleanly without failing on missing external registry access.

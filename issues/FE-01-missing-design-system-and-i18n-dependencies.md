# Issue FE-01: Missing `@resana/ui` Design System & `next-intl` Dependencies

**Category:** Frontend Architecture / UI Consistency  
**Severity:** **High**  
**Affected Component:** `apps/web/package.json`, `apps/web/src/`  
**Handbook Reference:** §1, §7.1, §7.3, §8; Specification §4  

---

## 1. Problem Description

Inspection of `apps/web/package.json` reveals critical missing dependencies that prevent full alignment with the Resana frontend standard:

```json
{
  "name": "separ-web",
  "version": "1.0.0",
  "private": true,
  "dependencies": {
    "@tailwindcss/postcss": "^4.3.3",
    "lucide-react": "^1.55.0",
    "next": "16.0.0",
    "postcss": "^8.5.29",
    "react": "^19.0.0",
    "react-dom": "^19.0.0",
    "tailwindcss": "^4.0.0"
  }
}
```

1. **Missing `@resana/ui`:**
   Handbook §1 (Golden Rule) & §7.3 explicitly mandate that all web applications use `@resana/ui` for core components (buttons, dialogs, form controls, product icons, squircle cards). The package is completely missing from `package.json`.

2. **Missing `next-intl`:**
   The frontend includes `apps/web/src/i18n.ts`, but `next-intl` is omitted from `package.json`. In Next.js 16, internationalization and RTL direction switching (`fa` / `en`) are handled via `next-intl` and `proxy.ts`.

3. **Missing Typed API Client Dependencies:**
   `openapi-fetch` and `openapi-typescript` are not installed, preventing automated generation of typed TypeScript API definitions directly from FastAPI's `openapi.json`.

4. **Missing Accessibility & Component Testing Tools:**
   `@axe-core/playwright` and `@testing-library/react` are missing from `devDependencies`, preventing automated WCAG 2.2 AA accessibility verification in CI.

## 2. Impact on Production

- Components cannot leverage shared tokens, consistent RTL padding/margins, or brand icons.
- Pages risk visual drift and accessibility regressions compared to the rest of the Resana platform.
- Client-side data fetching lacks typed end-to-end safety from backend OpenAPI specifications.

## 3. Remediation Strategy

1. **Update `apps/web/package.json` Dependencies:**
   Install required platform packages:
   ```bash
   pnpm --filter separ-web add @resana/ui @tanstack/react-query next-intl openapi-fetch motion react-hook-form zod
   pnpm --filter separ-web add -D @axe-core/playwright @testing-library/react openapi-typescript vitest
   ```
2. **Implement `proxy.ts` Routing:**
   Configure `next-intl` routing using Next.js 16's `proxy.ts` (replacing legacy `middleware.ts`).
3. **Add `api:types` Code Generation Script:**
   Add `"api:types": "openapi-typescript ../api/openapi.json -o src/lib/api/schema.d.ts"` to `package.json`.

import "server-only";
import { refresh } from "next/cache";
import { redirect } from "next/navigation";
import { getTranslations } from "next-intl/server";
import type { ActionResult } from "./action-result";
import { isProblem } from "./api/client";
import type { ApiResult } from "./api/server";

export { flag, int, list, pathId, text } from "./form";

/**
 * Turn an API answer into an {@link ActionResult}: success refreshes the page's server data,
 * a problem keeps its localized title and per-field messages for the form.
 */
export async function settle<T>(result: ApiResult<T>, message?: string): Promise<ActionResult<T>> {
  const { data, error, response } = result;
  if (response.status === 401) redirect("/api/auth/login");
  if (response.ok) {
    refresh();
    return { ok: true, data, message };
  }
  const t = await getTranslations("errors");
  const problem = isProblem(error) ? error : undefined;
  const fields: Record<string, string> = {};
  const issues: unknown[] = Array.isArray(problem?.errors) ? problem.errors : [];
  for (const issue of issues) {
    if (!issue || typeof issue !== "object" || !("loc" in issue) || !Array.isArray(issue.loc)) continue;
    // ["body", "keywords", 0] belongs to "keywords"; ["body"] alone to no single field
    const parts: unknown[] = issue.loc;
    const name = parts.findLast((part): part is string => typeof part === "string" && part !== "body");
    if (name) fields[name] = t("invalidField");
  }
  const code = typeof problem?.code === "string" ? problem.code : undefined;
  const known = code && t.has(`codes.${code}`) ? t(`codes.${code}`) : undefined;
  return {
    ok: false,
    error: {
      status: response.status,
      title: known ?? (response.status === 422 ? t("invalid") : t("genericTitle")),
      detail: known || response.status === 422 ? undefined : t("genericBody"),
      code,
      fields: Object.keys(fields).length ? fields : undefined,
    },
  };
}

"use server";

import type { ActionResult } from "./action-result";
import { settle } from "./actions";
import { call } from "./api/raw";
import type { Changes } from "./types";

export type Pair = Pick<Changes, "before" | "after" | "before_review_id" | "after_review_id">;
export type FindingRef = { group: "new_findings" | "resolved"; index: number };

export async function prioritizeChanges(id: string, pair: Pair): Promise<ActionResult<{ items: FindingRef[] }>> {
  if (!/^[a-fA-F0-9-]{36}$/.test(id)) throw new Error("Invalid case ID");
  const result = await call<{ items: FindingRef[] }>("POST", `/v1/cases/${id}/changes/highlights`, {
    body: { ...pair, allow_rule_labels: true },
    timeout: 90_000,
  });
  if (!result.response.ok) return settle(result);
  return { ok: true, data: result.data };
}

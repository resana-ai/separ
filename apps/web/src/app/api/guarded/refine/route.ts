import type { NextRequest } from "next/server";
import { keepsFacts } from "@/lib/refine-guard";
import { POST as copilot } from "../../copilot/[...path]/route";

/**
 * The text refiner for letters and messages. A proposal that changes an amount, a quotation or a reference to the
 * law is dropped here, before the person sees it.
 */
export async function POST(request: NextRequest): Promise<Response> {
  const asked = (await request
    .clone()
    .json()
    .catch(() => null)) as { text?: unknown } | null;
  const answer = await copilot(request, { params: Promise.resolve({ path: ["refine"] }) });
  const say = (body: unknown) => Response.json(body, { headers: { "Cache-Control": "no-store" } });
  // A provider refusal can also use HTTP 403. Keep the typed reason while
  // dropping any rejected draft or vendor diagnostics.
  if (answer.status === 403 || answer.status === 404) {
    const body = await answer.json().catch(() => null);
    const reason = body?.stop_reason ?? body?.code;
    if (["missing_proof", "approval_required", "provider_rejected", "rate_limited", "unavailable"].includes(reason)) {
      return Response.json({ stop_reason: reason }, {
        status: answer.status, headers: { "Cache-Control": "no-store" },
      });
    }
    return say({ status: "off" });
  }
  if (!answer.ok) return answer;
  const result = (await answer.json()) as { status?: string; proposal?: unknown };
  if (result.status === "ok" && typeof result.proposal === "string" && !keepsFacts(String(asked?.text ?? ""), result.proposal)) {
    return say({ status: "refused" });
  }
  return say(result);
}

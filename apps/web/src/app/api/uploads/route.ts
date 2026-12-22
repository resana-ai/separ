import { cookies } from "next/headers";
import type { NextRequest } from "next/server";
import { ORG_COOKIE, SESSION_COOKIE } from "@/lib/constants";
import { env } from "@/lib/env";

const LIMIT = 15 * 1024 * 1024;

function problem(status: number, title: string): Response {
  return new Response(JSON.stringify({ type: "about:blank", title, status }), {
    status,
    headers: { "Content-Type": "application/problem+json", "Cache-Control": "no-store" },
  });
}

/** A contract for one case (`?case=`), on to the API with the person's own token. Core stores and scans it. */
export async function POST(request: NextRequest) {
  const origin = request.headers.get("origin");
  const host = request.headers.get("x-forwarded-host") ?? request.headers.get("host");
  if (origin ? !URL.canParse(origin) || new URL(origin).host !== host : request.headers.get("sec-fetch-site") !== "same-origin") {
    return problem(403, "Cross-site request refused");
  }
  const jar = await cookies();
  const token = jar.get(SESSION_COOKIE)?.value;
  if (!token) return problem(401, "Sign in first");
  const id = request.nextUrl.searchParams.get("case") ?? "";
  if (!/^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(id)) return problem(404, "Case not found");
  if (Number(request.headers.get("content-length") ?? 0) > LIMIT + 4096) return problem(413, "File too large");
  const file = (await request.formData()).get("file");
  if (!(file instanceof File) || file.size > LIMIT) return problem(413, "File too large");
  const out = new FormData();
  out.set("file", file, file.name);
  const headers: Record<string, string> = { Authorization: `Bearer ${token}` };
  const org = jar.get(ORG_COOKIE)?.value; // its plan sets how many reviews a month
  if (org) headers["X-Resana-Org"] = org;
  const upstream = await fetch(`${env().API_INTERNAL_URL}/v1/cases/${id}/documents`, {
    method: "POST",
    headers,
    body: out,
    cache: "no-store",
    signal: AbortSignal.timeout(60_000),
  }).catch(() => undefined);
  if (!upstream) return problem(504, "The upload did not finish");
  return new Response(await upstream.text(), {
    status: upstream.status,
    headers: { "Content-Type": upstream.headers.get("content-type") ?? "application/json", "Cache-Control": "no-store" },
  });
}

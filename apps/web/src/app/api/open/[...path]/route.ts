import { cookies } from "next/headers";
import { NextResponse } from "next/server";
import { call } from "@/lib/api/raw";
import { SESSION_COOKIE } from "@/lib/constants";
import { env } from "@/lib/env";

const UUID = "[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}";
const ALLOWED = new RegExp(`^cases/${UUID}/documents/${UUID}$`, "i");
const REPORT = new RegExp(`^(cases|calculations|letters)/${UUID}/report$`, "i");
const WORD = new RegExp(`^letters/${UUID}/docx$`, "i");

/** A PDF, a Word or a calendar file the API makes on request. */
async function made(path: string, type: string) {
  const token = (await cookies()).get(SESSION_COOKIE)?.value;
  const answer = await fetch(`${env().API_INTERNAL_URL}/v1/${path}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    cache: "no-store",
    signal: AbortSignal.timeout(30_000),
  }).catch(() => undefined);
  if (!answer?.ok) return new NextResponse(null, { status: answer?.status ?? 504 });
  return new NextResponse(answer.body, {
    headers: {
      "Content-Type": type,
      "Content-Disposition": answer.headers.get("content-disposition") ?? "attachment",
      "Cache-Control": "no-store",
    },
  });
}

/** Files stay in Core. The API checks who asks and gives a five-minute address; the browser is sent there. */
export async function GET(request: Request, { params }: { params: Promise<{ path: string[] }> }) {
  const path = (await params).path.join("/");
  if (REPORT.test(path)) return made(path, "application/pdf");
  if (WORD.test(path)) return made(path, "application/vnd.openxmlformats-officedocument.wordprocessingml.document");
  if (path === "reminders/calendar") {
    const asked = new URL(request.url).searchParams;
    const only = asked.get("case_id") ?? "";
    const query = `lang=${asked.get("lang") === "en" ? "en" : "fa"}${new RegExp(`^${UUID}$`, "i").test(only) ? `&case_id=${only}` : ""}`;
    return made(`${path}?${query}`, "text/calendar; charset=utf-8");
  }
  if (!ALLOWED.test(path)) return new NextResponse(null, { status: 404 });
  const download = new URL(request.url).searchParams.has("download");
  const { data, response } = await call<{ url: string }>("GET", `/v1/${path}/url`, { query: { download } });
  if (!data) return new NextResponse(null, { status: response.status });
  return NextResponse.redirect(data.url, { status: 303, headers: { "Cache-Control": "no-store" } });
}

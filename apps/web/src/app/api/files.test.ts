// @vitest-environment node
import { NextRequest } from "next/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

/** The routes that carry files between the browser and the API: who may use them, what they send on, and what they never do. */
const jar = vi.hoisted(() => ({ values: {} as Record<string, string> }));
vi.mock("next/headers", () => ({
  cookies: async () => ({ get: (name: string) => (jar.values[name] ? { value: jar.values[name] } : undefined), has: (name: string) => name in jar.values }),
}));
vi.mock("next-intl/server", () => ({ getLocale: async () => "fa" }));

const ID = "0b5cf3a2-7d1e-4c58-9a3b-1f2e3d4c5b6a";
const OTHER = "7f1d2c3b-4a59-4687-8d9e-0a1b2c3d4e5f";
const SITE = "https://separ.example";
const ESCAPES = ["../me", "..%2fme", "a/b", ".", "..", "x?y", "x#y", ""];

let asked: { url: string; init: RequestInit }[] = [];
function api(status: number, body?: BodyInit | null, headers?: HeadersInit) {
  asked = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string | URL, init: RequestInit = {}) => {
      asked.push({ url: String(url), init });
      return new Response(body ?? null, { status, headers });
    }),
  );
}
function down() {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => {
      throw new TypeError("fetch failed");
    }),
  );
}
const sentAs = () => new Headers(asked.at(-1)?.init.headers).get("authorization");

function upload(to: string, fields: Record<string, string | File>, headers: Record<string, string> = {}) {
  const body = new FormData();
  for (const [name, value] of Object.entries(fields)) body.set(name, value);
  return new NextRequest(`${SITE}${to}`, { method: "POST", body, headers: { host: "separ.example", origin: SITE, ...headers } });
}

beforeEach(() => {
  jar.values = { separ_session: "person-token" };
  asked = [];
});

describe("a contract", () => {
  const file = new File(["%PDF-1.7"], "contract.pdf", { type: "application/pdf" });

  it("refuses another site, and a person who is not signed in", async () => {
    api(201);
    const { POST } = await import("./uploads/route");
    for (const origin of ["https://evil.example", "null"]) {
      expect((await POST(upload(`/api/uploads?case=${ID}`, { file }, { origin }))).status).toBe(403);
    }
    jar.values = {};
    expect((await POST(upload(`/api/uploads?case=${ID}`, { file }))).status).toBe(401);
    expect(fetch).not.toHaveBeenCalled();
  });

  it("goes to its own case with the person's token and the workspace whose plan counts", async () => {
    api(201, JSON.stringify({ id: OTHER }), { "content-type": "application/json" });
    jar.values.separ_org = "org_1";
    const { POST } = await import("./uploads/route");
    const answer = await POST(upload(`/api/uploads?case=${ID}`, { file }));
    expect(await answer.json()).toEqual({ id: OTHER });
    expect(asked[0]?.url).toMatch(new RegExp(`/v1/cases/${ID}/documents$`));
    expect(sentAs()).toBe("Bearer person-token");
    expect(new Headers(asked[0]?.init.headers).get("x-resana-org")).toBe("org_1");
    expect(((asked[0]?.init.body as FormData).get("file") as File).name).toBe("contract.pdf");
  });

  it("is stopped for another address, when it is too large or missing, or when the API is down", async () => {
    api(201);
    const { POST } = await import("./uploads/route");
    for (const id of ESCAPES) expect((await POST(upload(`/api/uploads?case=${encodeURIComponent(id)}`, { file }))).status).toBe(404);
    const to = `/api/uploads?case=${ID}`;
    expect((await POST(upload(to, { file }, { "content-length": String(16 * 1024 * 1024) }))).status).toBe(413);
    expect((await POST(upload(to, { file: "text" }))).status).toBe(413);
    expect(fetch).not.toHaveBeenCalled();
    down();
    expect((await POST(upload(to, { file }))).status).toBe(504);
  });
});

describe("opening a file", () => {
  const open = async (path: string, query = "") => {
    const { GET } = await import("./open/[...path]/route");
    return GET(new Request(`${SITE}/api/open/${path}${query}`), { params: Promise.resolve({ path: path.split("/") }) });
  };
  it("sends the browser to the short-lived address of a contract", async () => {
    api(200, JSON.stringify({ url: "https://files.example/signed" }));
    const answer = await open(`cases/${ID}/documents/${OTHER}`, "?download");
    expect([answer.status, answer.headers.get("location"), answer.headers.get("cache-control")]).toEqual([303, "https://files.example/signed", "no-store"]);
    expect(asked[0]?.url).toMatch(new RegExp(`/v1/cases/${ID}/documents/${OTHER}/url\\?download=true$`));
  });
  it.each([
    [`cases/${ID}/report`, "application/pdf"],
    [`letters/${ID}/docx`, "application/vnd.openxmlformats-officedocument.wordprocessingml.document"],
    ["reminders/calendar", "text/calendar; charset=utf-8"],
  ])("gives %s as the file it is, with the API's name for it", async (path, type) => {
    api(200, "content", { "content-disposition": 'attachment; filename="separ.x"' });
    const answer = await open(path);
    expect(answer.headers.get("content-type")).toBe(type);
    expect(answer.headers.get("content-disposition")).toContain("separ.x");
    expect(answer.headers.get("cache-control")).toBe("no-store");
    expect(sentAs()).toBe("Bearer person-token");
    down();
    expect((await open(path)).status).toBe(504);
  });
  it("takes only a real case into the calendar", async () => {
    api(200, "content");
    await open("reminders/calendar", `?lang=en&case_id=${ID}`);
    expect(asked.at(-1)?.url).toMatch(new RegExp(`calendar\\?lang=en&case_id=${ID}$`));
    await open("reminders/calendar", "?lang=x&case_id=1%26all=1");
    expect(asked.at(-1)?.url).toMatch(/calendar\?lang=fa$/);
  });
  it("opens nothing else, and passes a refusal on", async () => {
    api(200, "{}");
    for (const path of [...ESCAPES, "me/data", `cases/${ID}`, `cases/${ID}/report/../../../me`, `letters/${ID}/send`]) expect((await open(path)).status).toBe(404);
    expect(fetch).not.toHaveBeenCalled();
    api(403, "{}");
    expect((await open(`cases/${ID}/documents/${OTHER}`)).status).toBe(403);
    expect((await open(`cases/${ID}/report`)).status).toBe(403);
  });
});

describe("everything about the person", () => {
  it("comes as a file, without the workspace", async () => {
    api(200, JSON.stringify({ things: [1] }));
    jar.values.separ_org = "org_1";
    const { GET } = await import("./export/route");
    const answer = await GET();
    expect(answer.headers.get("content-disposition")).toContain('filename="separ-data.json"');
    expect(answer.headers.get("cache-control")).toBe("no-store");
    expect(await answer.json()).toEqual({ things: [1] });
    expect(new Headers(asked[0]?.init.headers).has("x-resana-org")).toBe(false);
  });

  it("is no file when the API refuses", async () => {
    api(503, "{}");
    const { GET } = await import("./export/route");
    const answer = await GET();
    expect(answer.status).toBe(503);
    expect(answer.headers.get("content-disposition")).toBeNull();
  });
});

import type { NextRequest } from "next/server";
import { describe, expect, it, vi } from "vitest";

const core = vi.hoisted(() => ({ answer: vi.fn<() => Promise<Response>>() }));
vi.mock("../../copilot/[...path]/route", () => ({ POST: core.answer }));

import { POST } from "./route";

const ask = async (answer: Response) => {
  core.answer.mockResolvedValue(answer);
  const response = await POST(new Request("http://separ.test/api/guarded/refine", { method: "POST", body: JSON.stringify({ text: "رقم ۳۰ میلیون" }) }) as NextRequest);
  return { status: response.status, body: (await response.json()) as unknown };
};

describe("the refiner of letters", () => {
  it("passes on a proposal that keeps the figures", async () => {
    const good = { status: "ok", proposal: "رقم پیشنهادی ۳۰ میلیون است", notes: [], missing: [] };
    expect(await ask(Response.json(good))).toEqual({ status: 200, body: good });
  });
  it("drops a proposal with another amount", async () => {
    expect((await ask(Response.json({ status: "ok", proposal: "رقم ۴۰ میلیون" }))).body).toEqual({ status: "refused" });
  });
  it("keeps a provider refusal distinct from missing sign-in access", async () => {
    const error = { stop_reason: "provider_rejected", proposal: "private draft", detail: "private" };
    expect(await ask(Response.json(error, { status: 403 }))).toEqual({
      status: 403,
      body: { stop_reason: "provider_rejected" },
    });
    expect((await ask(Response.json({ code: "unknown" }, { status: 403 }))).body).toEqual({ status: "off" });
  });
  it("says AI is off when this sign-in may not use it", async () => {
    expect((await ask(Response.json({}, { status: 403 }))).body).toEqual({ status: "off" });
    expect((await ask(Response.json({}, { status: 404 }))).body).toEqual({ status: "off" });
    expect((await ask(Response.json({ title: "x" }, { status: 401 }))).status).toBe(401);
  });
});

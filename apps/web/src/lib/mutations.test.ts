import { readdirSync, readFileSync } from "node:fs";
import path from "node:path";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { differences } from "@/test/contract";
import { translator } from "@/test/intl";
import * as actions from "./mutations";

/**
 * Every form action with the real reading of forms, the real call and the real error texts. Only Next's own request
 * functions and the network are replaced. What is sent is compared with the API's description too.
 */
const next = vi.hoisted(() => ({ locale: "fa" as "fa" | "en", refresh: vi.fn(), set: vi.fn(), me: { org_id: "org_1", orgs: [{ id: "org_1" }, { id: "org_2" }] } }));
class Left extends Error {}

vi.mock("next/cache", () => ({ refresh: next.refresh }));
vi.mock("next/headers", () => ({
  cookies: async () => ({ get: (name: string) => ({ value: name.includes("org") ? "org_old" : "person-token" }), set: next.set }),
}));
vi.mock("next/navigation", () => ({
  redirect: (to: string) => {
    throw new Left(to);
  },
}));
vi.mock("next-intl/server", () => ({ getLocale: async () => next.locale, getTranslations: async (name: string) => translator(name, next.locale) }));
vi.mock("@/i18n/navigation", () => ({ getPathname: ({ href, locale }: { href: string; locale: string }) => (locale === "fa" ? href : `/${locale}${href}`) }));
vi.mock("./delegate", () => ({ tokenFor: async () => "token-for-the-sender" }));
vi.mock("./session", () => ({ getMe: async () => next.me }));

const ID = "0b5cf3a2-7d1e-4c58-9a3b-1f2e3d4c5b6a";
const OTHER = "7f1d2c3b-4a59-4687-8d9e-0a1b2c3d4e5f";

type Fields = Record<string, string | string[]>;
function form(fields: Fields): FormData {
  const data = new FormData();
  for (const [name, value] of Object.entries(fields)) for (const one of [value].flat()) data.append(name, one);
  return data;
}

// the last request that changes something; what is read afterwards for the next page is not it
let request: { method: string; path: string; body: unknown; headers: Record<string, string> } | undefined;
function answer(status: number, body?: unknown) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: URL, init: RequestInit) => {
      if (init.method !== "GET") request = {
        method: init.method ?? "",
        path: url.pathname,
        body: init.body === undefined ? undefined : JSON.parse(String(init.body)),
        headers: init.headers as Record<string, string>,
      };
      return new Response(status === 204 ? null : typeof body === "string" ? body : JSON.stringify(body ?? {}), { status });
    }),
  );
}
const problem = (status: number, code: string, errors?: { loc: (string | number)[]; msg: string }[]) =>
  answer(status, { type: "about:blank", title: "internal words", status, code, errors });

beforeEach(() => {
  request = undefined;
  next.locale = "fa";
  next.refresh.mockClear();
  next.set.mockClear();
});

type Name = Exclude<keyof typeof actions, "chooseWorkspace">;
type Case = [name: Name, fields: Fields, method: string, path: string, body?: unknown];
const TERMS = {
  monthly_gross_irr: null, yearly_extra_irr: null, children_count: 0, weekly_hours: null, contract_months: null, probation_months: null, leave_days: null,
  remote_days: null, insured: null, job_title: null, city: null, starts_on: null, notice_days: null, benefits: null,
};

const CASES: Case[] = [
  // what reaches another person
  ["sendLetter", { id: ID, review_id: "a".repeat(64), to: "hr@company.example", reply_to: "sara@mail.example", subject: "استعفا" }, "POST", `/v1/letters/${ID}/send`,
    { review_id: "a".repeat(64), to: "hr@company.example", reply_to: "sara@mail.example", subject: "استعفا" }],
  // only the chosen files, until the end of the last day in Tehran
  ["shareCase", { id: ID, lawyer_id: OTHER, scope: "selected", document_ids: [ID], until: "2027-01-10", allow_download: "on" }, "POST", `/v1/cases/${ID}/shares`,
    { lawyer_id: OTHER, scope: "selected", document_ids: [ID], allow_download: true, expires_at: "2027-01-10T23:59:00+03:30" }],
  ["requestConsultation", { lawyerId: OTHER, date: "2027-01-10", time: "10:30", notes: "پیش از امضا می‌پرسم", caseId: ID }, "POST", "/v1/consultations",
    { lawyerId: OTHER, date: "2027-01-10", time: "10:30", notes: "پیش از امضا می‌پرسم", shareCase: true, caseId: ID }],
  ["answerConsultation", { id: ID, step: "confirm" }, "POST", `/v1/consultations/${ID}/confirm`],
  ["giveOpinion", { share_id: ID, flag_id: OTHER, verdict: "agree", note: "با متن مادهٔ ۷ می‌خواند" }, "PUT", `/v1/shared-cases/${ID}/flags/${OTHER}/opinion`,
    { verdict: "agree", note: "با متن مادهٔ ۷ می‌خواند" }],
  ["declareNoConflict", { id: ID }, "POST", `/v1/shared-cases/${ID}/declaration`, { no_conflict_of_interest: true }],
  ["approve", { kind: "provisions", id: ID }, "POST", `/v1/console/provisions/${ID}/sign-off`],
  ["withdraw", { kind: "rule-sets", id: ID }, "POST", `/v1/console/rule-sets/${ID}/withdraw`],
  ["stopLawyer", { id: ID, step: "suspend", reason: "پروانه تمدید نشده است" }, "POST", `/v1/console/lawyers/${ID}/suspend`, { reason: "پروانه تمدید نشده است" }],
  // what deletes
  ["deleteMyData", {}, "DELETE", "/v1/me/data"],
  ["deleteCase", { id: ID }, "DELETE", `/v1/cases/${ID}`],
  ["deleteLetter", { id: ID }, "DELETE", `/v1/letters/${ID}`],
  ["deleteDraft", { id: ID }, "DELETE", `/v1/negotiation-drafts/${ID}`],
  ["deleteReminder", { id: ID }, "DELETE", `/v1/reminders/${ID}`],
  ["deleteCalculation", { id: ID }, "DELETE", `/v1/calculations/${ID}`],
  ["deleteQuestion", { id: ID }, "DELETE", `/v1/questions/${ID}`],
  ["clearTerms", { id: ID }, "DELETE", `/v1/cases/${ID}/terms`],
  ["clearPlan", { id: ID }, "DELETE", `/v1/cases/${ID}/negotiation`],
  ["endShare", { id: ID }, "DELETE", `/v1/shares/${ID}`],
  // what saves; people write toman, the API counts in rials
  ["createCase", { title: "پیشنهاد شرکت آبان", kind: "offer", employment_type: "employee" }, "POST", "/v1/cases",
    { title: "پیشنهاد شرکت آبان", kind: "offer", employment_type: "employee", reminder_id: null }],
  ["setCaseStatus", { id: ID, status: "archived" }, "PATCH", `/v1/cases/${ID}`, { status: "archived" }],
  ["reviewAgain", { id: ID }, "POST", `/v1/cases/${ID}/reviews`],
  ["markFlag", { review_id: ID, flag_id: OTHER, user_status: "accepted_risk" }, "PATCH", `/v1/reviews/${ID}/flags/${OTHER}`, { user_status: "accepted_risk" }],
  ["draftMessage", { review_id: ID }, "POST", `/v1/reviews/${ID}/negotiation-drafts`, {}],
  ["saveDraft", { id: ID, text: "با سلام، دربارهٔ بند ۴ پرسشی دارم." }, "PUT", `/v1/negotiation-drafts/${ID}`, { text: "با سلام، دربارهٔ بند ۴ پرسشی دارم." }],
  ["saveTerms", { id: ID, monthly_gross_irr: "۹۰٬۰۰۰٬۰۰۰", weekly_hours: "۴۰", insured: "yes", job_title: "توسعه‌دهنده", benefits: ["meals", "loan"] }, "PUT", `/v1/cases/${ID}/terms`,
    { ...TERMS, monthly_gross_irr: 900_000_000, weekly_hours: 40, insured: true, job_title: "توسعه‌دهنده", benefits: ["meals", "loan"] }],
  ["addOffer", { product: "jooya", handover: ID, title: "پیشنهاد شرکت آبان", monthly_gross_irr: "80000000", insured: "no", no_benefits: "on", answer_by: "2027-01-20" }, "POST", "/v1/offers",
    { title: "پیشنهاد شرکت آبان", terms: { ...TERMS, monthly_gross_irr: 800_000_000, insured: false, benefits: [] }, answer_by: "2027-01-20", handover: { product: "jooya", id: ID, token: "token-for-the-sender" } }],
  ["saveWeights", { take_home: "۵", benefits: "2", hours: "", leave: "1", notice: "0" }, "PUT", "/v1/offers/weights", { take_home: 5, benefits: 2, hours: 0, leave: 1, notice: 0 }],
  ["dismissAdvice", { key: `open_risks:${ID}` }, "POST", "/v1/advice/dismissed", { key: `open_risks:${ID}` }],
  ["addReminder", { topic: "answer_offer", due_on: "2027-01-20", days_before: "۳", case_id: ID }, "POST", "/v1/reminders", { topic: "answer_offer", due_on: "2027-01-20", days_before: 3, note: null, case_id: ID }],
  ["markReminder", { id: ID, status: "done" }, "PATCH", `/v1/reminders/${ID}`, { status: "done" }],
  ["rescheduleReminder", { id: ID, due_on: "2027-01-23", days_before: "۵", revision: "۲", approve: "on" }, "POST", `/v1/reminders/${ID}/reschedule`, { due_on: "2027-01-23", days_before: 5, revision: 2, approve: true }],
  ["savePlan", { id: ID, target_monthly_irr: "۲۶٬۰۰۰٬۰۰۰", minimum_monthly_irr: "23000000", reasons: "چهار سال سابقه\n\n گواهی تازه " }, "PUT", `/v1/cases/${ID}/negotiation`,
    { target_monthly_irr: 260_000_000, minimum_monthly_irr: 230_000_000, reasons: ["چهار سال سابقه", "گواهی تازه"] }],
  ["writeMessage", { id: ID, ai: "on" }, "POST", `/v1/cases/${ID}/negotiation/message`, { ai: true }],
  ["saveMessage", { id: ID, text: "متن خودم" }, "PUT", `/v1/cases/${ID}/negotiation/message`, { text: "متن خودم" }],
  ["saveLetter", { id: ID, text: "متن نامه با تغییر خودم" }, "PUT", `/v1/letters/${ID}`, { text: "متن نامه با تغییر خودم" }],
  ["writeLetter", { kind: "resignation", full_name: "سارا رضایی", employer: "شرکت آبان", written_on: "2027-01-10", job_title: "توسعه‌دهنده", last_day: "2027-02-10" }, "POST", "/v1/letters",
    { kind: "resignation", case_id: null, fields: { full_name: "سارا رضایی", employer: "شرکت آبان", written_on: "2027-01-10", job_title: "توسعه‌دهنده", last_day: "2027-02-10", reason: null } }],
  ["saveCalculation", { type: "severance", base_salary: "۱۲٬۰۰۰٬۰۰۰", days_worked: "365", case_id: ID }, "POST", "/v1/calculations",
    { type: "severance", inputs: { base_salary: 120_000_000, days_worked: 365 }, case_id: ID }],
  ["saveLawyer", { full_name: "مینا صادقی", license_number: "12345", license_authority: "کانون وکلای مرکز", hourly_rate_irr: "۵۰۰٬۰۰۰", city: "تهران" }, "PUT", "/v1/lawyers/me",
    { full_name: "مینا صادقی", bio: null, city: "تهران", license_number: "12345", license_authority: "کانون وکلای مرکز", hourly_rate_irr: 5_000_000 }],
  ["saveProvision", { label: "مادهٔ ۷", title: "تعریف قرارداد کار", keywords: "قرارداد، کارگر", content: "خلاصهٔ مادهٔ ۷ برای آزمون فرم است.", text_kind: "summary", source: "قانون کار" }, "POST", "/v1/console/provisions",
    { label: "مادهٔ ۷", title: "تعریف قرارداد کار", keywords: ["قرارداد", "کارگر"], content: "خلاصهٔ مادهٔ ۷ برای آزمون فرم است.", text_kind: "summary", source: "قانون کار" }],
  ["importTables", {}, "POST", "/v1/console/rule-sets/import"],
  // the rest
  ["calculate", { type: "net_pay", gross_salary: "۲۵٬۰۰۰٬۰۰۰", children_count: "۲" }, "POST", "/v1/calculations/net-pay", { gross_salary: 250_000_000, children_count: 2 }],
  ["askQuestion", { text: "سنوات چگونه حساب می‌شود؟" }, "POST", "/v1/questions", { text: "سنوات چگونه حساب می‌شود؟" }],
  ["askAgain", { id: ID }, "POST", `/v1/questions/${ID}/retry`],
];
const run = (name: Name, fields: Fields) => (actions[name] as (data: FormData) => Promise<{ ok: boolean; error?: { title: string; detail?: string; fields?: Record<string, string> } }>)(form(fields));

it("tests every action there is", () => {
  expect(CASES.map(([name]) => name as string).concat("chooseWorkspace", "messageToLetter").sort()).toEqual(Object.keys(actions).sort());
});

describe.each(CASES)("%s", (name, fields, method, path, body) => {
  it("sends what the person gave, as the API takes it", async () => {
    answer(200, {});
    await run(name, fields).catch((left: unknown) => expect(left).toBeInstanceOf(Left));
    expect(request).toMatchObject({ method, path });
    expect(request?.body).toEqual(body);
    expect(request?.headers["Accept-Language"]).toBe("fa");
    expect(request?.headers.Authorization).toBe(name === "calculate" ? undefined : "Bearer person-token");
    expect(differences(method, path, request?.body)).toEqual([]);
    expect(next.refresh).toHaveBeenCalled();
  });

  it("says in the person's language why the API refused, and keeps the page", async () => {
    problem(409, "conflict");
    expect(await run(name, fields)).toMatchObject({ ok: false, error: { title: "الان نمی‌شود این کار را انجام داد" } });
    next.locale = "en";
    const said = await run(name, fields);
    expect(said).toMatchObject({ ok: false, error: { title: translator("errors.codes", "en")("conflict" as never) } });
    expect(JSON.stringify(said)).not.toContain("internal words");
    expect(next.refresh).not.toHaveBeenCalled();
  });

  it("says that nothing was done when the API is down", async () => {
    answer(502, "<html>Bad gateway</html>");
    expect(await run(name, fields)).toMatchObject({ ok: false, error: { title: "مشکلی پیش آمد", detail: "درخواست انجام نشد. کمی بعد دوباره امتحان کنید." } });
  });
});

describe("an id from the page", () => {
  const withId = CASES.flatMap(([name, fields, , path]) =>
    Object.entries(fields).flatMap(([field, value]) => (typeof value === "string" && value && field !== "step" && path.split("/").includes(value) ? [[name, field, fields] as const] : [])),
  );
  it.each(withId)("%s refuses another address as %s", async (name, field, fields) => {
    answer(200, {});
    for (const bad of ["../", "x/../../other", "%2e%2e%2f", "a/b", "a?b", "a#b", ".", "..", ""]) {
      await expect(run(name, { ...fields, [field]: bad })).rejects.toThrow(`Invalid ${field}`);
    }
    expect(fetch).not.toHaveBeenCalled();
  });
});

describe("a wrong field", () => {
  it("is marked where the person typed it", async () => {
    problem(422, "validation_error", [{ loc: ["body", "terms", "weekly_hours"], msg: "x" }, { loc: ["body", "keywords", 0], msg: "x" }]);
    expect(await run("saveTerms", { id: ID })).toMatchObject({
      error: { title: "موردهای مشخص‌شده را بررسی کنید", fields: { weekly_hours: "این مورد درست نیست", keywords: "این مورد درست نیست" } },
    });
  });
});

it("opens what was made, and leaves the page of what is gone", async () => {
  answer(201, { id: OTHER });
  await expect(run("createCase", { title: "x" })).rejects.toThrow(`/cases/${OTHER}`);
  await expect(run("writeLetter", { kind: "resignation" })).rejects.toThrow(`/letters/${OTHER}`);
  next.locale = "en";
  await expect(run("requestConsultation", { lawyerId: ID })).rejects.toThrow("/en/consultations");
  await expect(run("deleteCase", { id: ID })).rejects.toThrow("/en/cases");
  await expect(run("deleteLetter", { id: ID })).rejects.toThrow("/en/letters");
});

it("signs in again when the session is over", async () => {
  problem(401, "unauthenticated");
  await expect(run("deleteCase", { id: ID })).rejects.toThrow("/api/auth/login");
});

it("says that a letter did not go out, and why", async () => {
  problem(409, "email_off");
  expect(await run("sendLetter", { id: ID })).toMatchObject({ ok: false, error: { title: "ارسال ایمیل هنوز در سپر فعال نیست. فایل را دانلود کنید و خودتان بفرستید" } });
  problem(429, "too_many_letters");
  expect(await run("sendLetter", { id: ID })).toMatchObject({ ok: false, error: { title: "امروز ده نامه فرستاده‌اید. فردا دوباره بفرستید" } });
});

it("never sends chosen files when another part of the case is shared", async () => {
  answer(201, {});
  await run("shareCase", { id: ID, lawyer_id: OTHER, scope: "summary", document_ids: [ID] });
  expect(request?.body).toEqual({ lawyer_id: OTHER, scope: "summary", document_ids: [], allow_download: false, expires_at: null });
});

it("takes an opinion back, and books without sharing a case", async () => {
  answer(200, {});
  await run("giveOpinion", { share_id: ID, flag_id: OTHER, verdict: "" });
  expect(request).toMatchObject({ method: "DELETE", path: `/v1/shared-cases/${ID}/flags/${OTHER}/opinion` });
  await run("requestConsultation", { lawyerId: OTHER, date: "2027-01-10", time: "10:30" }).catch(() => undefined);
  expect(request?.body).toMatchObject({ shareCase: false, caseId: null });
});

it("puts a new offer beside the ones that have terms", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (_url: URL, init: RequestInit) =>
      init.method === "POST"
        ? Response.json({ id: ID }, { status: 201 })
        : Response.json({ items: [{ id: ID, has_terms: true }, { id: OTHER, has_terms: true }, { id: "3", has_terms: false }] }),
    ),
  );
  const offer = { product: "jaryan", handover: ID, title: "x", monthly_gross_irr: "1" };
  await expect(run("addOffer", offer)).rejects.toThrow(`/offers?case_id=${ID}&case_id=${OTHER}`);
  await expect(run("addOffer", { ...offer, product: "somebody" })).rejects.toThrow("unknown sender");
});

it("writes each kind of letter with its own fields", async () => {
  answer(201, {});
  const common = { full_name: "سارا رضایی", employer: "شرکت آبان", written_on: "2027-01-10" };
  await run("writeLetter", { ...common, kind: "certificate", job_title: "توسعه‌دهنده", started_on: "2024-01-10", with_salary: "on" }).catch(() => undefined);
  expect(request?.body).toEqual({ kind: "certificate", case_id: null, fields: { ...common, job_title: "توسعه‌دهنده", started_on: "2024-01-10", ended_on: null, purpose: null, with_salary: true } });
  await run("writeLetter", { ...common, kind: "objection", subject: "wage", what_happened: "حقوق آذر پرداخت نشد", request: "پرداخت حقوق" }).catch(() => undefined);
  expect(request?.body).toEqual({ kind: "objection", case_id: null, fields: { ...common, subject: "wage", what_happened: "حقوق آذر پرداخت نشد", request: "پرداخت حقوق" } });
  await run("messageToLetter", { id: ID, full_name: "سارا رضایی", employer: "شرکت آبان", message: "درخواست من ۲۶ میلیون تومان است." }).catch(() => undefined);
  expect(request?.body).toMatchObject({ kind: "offer_reply", case_id: ID, fields: { message: "درخواست من ۲۶ میلیون تومان است.", written_on: expect.stringMatching(/^\d{4}-\d\d-\d\d$/) } });
});

it("calculates for everybody, without the person's sign-in", async () => {
  answer(200, { net_salary: 1 });
  const done = await run("calculate", { type: "scenario", monthly_pay: "30000000", on: "2027-01-10", raise_percent: "20", overtime_hours: "10" });
  expect(done).toEqual({ ok: true, data: { type: "scenario", result: { net_salary: 1 } } });
  expect(request?.headers.Authorization).toBeUndefined();
  expect(request?.headers["X-Resana-Org"]).toBeUndefined();
  expect(request?.body).toMatchObject({ monthly_pay: 300_000_000, weekly_hours: 44, raise_percent: 20, overtime_hours: 10 });
  expect(differences("POST", "/v1/calculations/scenario", request?.body)).toEqual([]);
  problem(409, "no_ruleset_for_date");
  expect(await run("calculate", { type: "eidi", base_salary: "1", days_worked: "1" })).toMatchObject({ ok: false, error: { title: "برای امسال جدول تأییدشده‌ای نداریم و فعلاً نمی‌شود این را حساب کرد" } });
});

it("refuses a step, a kind or a calculation it does not know", async () => {
  answer(200, {});
  await expect(run("answerConsultation", { id: ID, step: "delete" })).rejects.toThrow("Unknown step");
  await expect(run("stopLawyer", { id: ID, step: "delete", reason: "x" })).rejects.toThrow("Unknown step");
  await expect(run("approve", { id: ID, kind: "users" })).rejects.toThrow("Unknown kind");
  await expect(run("calculate", { type: "tax" })).rejects.toThrow("Unknown calculation");
  expect(fetch).not.toHaveBeenCalled();
});

it("changes a provision that is there and rejects a lawyer with a reason", async () => {
  answer(200, {});
  await run("saveProvision", { id: ID, label: "مادهٔ ۷" });
  expect(request).toMatchObject({ method: "PUT", path: `/v1/console/provisions/${ID}` });
  await run("stopLawyer", { id: ID, step: "reject", reason: "شماره پیدا نشد" });
  expect(request).toMatchObject({ path: `/v1/console/lawyers/${ID}/reject`, body: { reason: "شماره پیدا نشد" } });
});

it("remembers only a workspace the person belongs to", async () => {
  expect(await actions.chooseWorkspace(form({ org_id: "org_strange" }))).toMatchObject({ ok: false, error: { status: 403 } });
  expect(next.set).not.toHaveBeenCalled();
  expect(await actions.chooseWorkspace(form({ org_id: "org_2" }))).toEqual({ ok: true });
  expect(next.set).toHaveBeenCalledWith(expect.any(String), "org_2", expect.objectContaining({ httpOnly: true, sameSite: "lax" }));
});

it("has words in both languages for every reason the API refuses with", () => {
  const source = path.resolve(import.meta.dirname, "../../../api/src");
  const code = readdirSync(source, { recursive: true, encoding: "utf8" })
    .filter((file) => file.endsWith(".py"))
    .map((file) => readFileSync(path.join(source, file), "utf8"))
    .join("\n");
  const codes = new Set([...code.matchAll(/Problem\(\s*\d+,\s*"([a-z_-]+)"/g)].map((found) => String(found[1]).replaceAll("-", "_")));
  expect(codes.size).toBeGreaterThan(30);
  // an agent's yes, the text of any 422, and a message that says it in its own place
  const elsewhere = ["rejected", "validation_error", "plan_changed"];
  for (const locale of ["fa", "en"] as const) {
    const t = translator("errors.codes", locale);
    expect([...codes].filter((one) => !elsewhere.includes(one) && !t.has(one as never))).toEqual([]);
  }
});

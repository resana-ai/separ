"use server";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { getLocale, getTranslations } from "next-intl/server";
import { getPathname } from "@/i18n/navigation";
import type { ActionResult } from "./action-result";
import { flag, int, list, pathId, settle, text } from "./actions";
import { call } from "./api/raw";
import { ORG_COOKIE } from "./constants";
import { env } from "./env";
import { latin } from "./form";
import { handoverRef, SENDERS } from "./handover";
import { tehranDay } from "./page";
import { getMe } from "./session";
import { type CalcType, type Case, type Computed, CRITERIA, type LetterKind, type List } from "./types";

type Method = "POST" | "PUT" | "PATCH" | "DELETE";
const send = async <T,>(method: Method, path: string, body?: unknown, timeout?: number) =>
  settle(await call<T>(method, path, { body, timeout }));

async function go(href: string): Promise<never> {
  redirect(getPathname({ href: href as "/", locale: await getLocale() }));
}

/** Blank optional inputs can clear saved values. A mistyped number must never do so. */
function payFields(form: FormData) {
  type Kind = "invalidToman" | "invalidCount" | "invalidPercent";
  const issues = new Map<string, Kind>();
  function read(name: string, kind: Kind) {
    const raw = text(form, name);
    if (raw === undefined) return undefined;
    const value = raw.replace(/[۰-۹٠-٩]/gu, latin).replace("٫", ".").replace("−", "-");
    // Check thousands groups before removing separators. An offer can include tenths of a toman.
    const parts = /^([+-]?)(\d+|\d{1,3}([,٬ \u00a0\u202f])\d{3}(?:\3\d{3})*)(?:\.(\d+))?$/u.exec(value);
    if (parts) {
      const n = Number(latin(value));
      if (kind === "invalidPercent" && Number.isFinite(n)) return n;
      if (parts[1] !== "-") {
        const fraction = (parts[4] ?? "").replace(/0+$/, "");
        if (kind === "invalidCount" && !fraction && Number.isSafeInteger(n)) return n;
        if (kind === "invalidToman" && fraction.length <= 1 && Number.isSafeInteger(n * 10)) return n * 10;
      }
    }
    issues.set(name === "scenario_base" ? "base_salary" : name, kind);
    return undefined;
  }
  return {
    rials: (name: string) => read(name, "invalidToman"),
    count: (name: string) => read(name, "invalidCount"),
    percent: (name: string) => read(name, "invalidPercent"),
    async checked<const T>(data: T): Promise<{ ok: true; data: T } | Extract<ActionResult, { ok: false }>> {
      if (!issues.size) return { ok: true, data };
      const t = await getTranslations("errors");
      const fields = Object.fromEntries(Array.from(issues, ([name, message]) => [name, t(message)]));
      return { ok: false, error: { status: 422, title: t("invalid"), fields } };
    },
  };
}

// ---- cases and reviews

export async function createCase(form: FormData): Promise<ActionResult> {
  const result = await send<{ id: string }>("POST", "/v1/cases", {
    title: text(form, "title") ?? "",
    kind: text(form, "kind"),
    employment_type: text(form, "employment_type"),
    reminder_id: text(form, "reminder_id") ?? null,
  });
  if (result.ok && result.data) await go(`/cases/${result.data.id}`);
  return result;
}
export async function setCaseStatus(form: FormData): Promise<ActionResult> {
  return send("PATCH", `/v1/cases/${pathId(form, "id")}`, { status: text(form, "status") });
}
export async function deleteCase(form: FormData): Promise<ActionResult> {
  const result = await send("DELETE", `/v1/cases/${pathId(form, "id")}`);
  if (result.ok) await go("/cases");
  return result;
}
export async function reviewAgain(form: FormData): Promise<ActionResult> {
  return send("POST", `/v1/cases/${pathId(form, "id")}/reviews`);
}
export async function markFlag(form: FormData): Promise<ActionResult> {
  return send("PATCH", `/v1/reviews/${pathId(form, "review_id")}/flags/${pathId(form, "flag_id")}`, {
    user_status: text(form, "user_status"),
  });
}
export async function draftMessage(form: FormData): Promise<ActionResult> {
  return send("POST", `/v1/reviews/${pathId(form, "review_id")}/negotiation-drafts`, {});
}
export async function saveDraft(form: FormData): Promise<ActionResult> {
  return send("PUT", `/v1/negotiation-drafts/${pathId(form, "id")}`, { text: text(form, "text") ?? "" });
}
export async function deleteDraft(form: FormData): Promise<ActionResult> {
  return send("DELETE", `/v1/negotiation-drafts/${pathId(form, "id")}`);
}

// ---- offers and dates

function terms(form: FormData) {
  const insured = text(form, "insured");
  const fields = payFields(form);
  return fields.checked({
    monthly_gross_irr: fields.rials("monthly_gross_irr"),
    yearly_extra_irr: fields.rials("yearly_extra_irr") ?? null,
    children_count: fields.count("children_count") ?? 0,
    weekly_hours: fields.count("weekly_hours") ?? null,
    contract_months: fields.count("contract_months") ?? null,
    probation_months: fields.count("probation_months") ?? null,
    leave_days: fields.count("leave_days") ?? null,
    remote_days: fields.count("remote_days") ?? null,
    insured: insured === "yes" ? true : insured === "no" ? false : null,
    job_title: text(form, "job_title") ?? null,
    city: text(form, "city") ?? null,
    starts_on: text(form, "starts_on") ?? null,
    notice_days: fields.count("notice_days") ?? null,
    benefits: list(form, "benefits").length ? list(form, "benefits") : flag(form, "no_benefits") ? [] : null,
  });
}
export async function saveTerms(form: FormData): Promise<ActionResult> {
  const checked = await terms(form);
  if (!checked.ok) return checked;
  return send("PUT", `/v1/cases/${pathId(form, "id")}/terms`, checked.data);
}
/** Keeps an offer from Jooya or Jaryan once the person has checked it, then puts it beside their other offers. */
export async function addOffer(form: FormData): Promise<ActionResult> {
  const product = SENDERS.find((name) => name === text(form, "product"));
  if (!product) throw new Error("unknown sender");
  const checked = await terms(form);
  if (!checked.ok) return checked;
  const result = await send<{ id: string }>("POST", "/v1/offers", {
    title: text(form, "title") ?? "",
    terms: checked.data,
    answer_by: text(form, "answer_by") ?? null,
    handover: await handoverRef(product, pathId(form, "handover")),
  });
  if (!result.ok || !result.data) return result;
  const kept = result.data.id;
  const { data } = await call<List<Case>>("GET", "/v1/cases", { query: { status: "open", kind: "offer", limit: 200 } });
  const others = (data?.items ?? []).filter((item) => item.has_terms && item.id !== kept).slice(0, 3);
  if (!others.length) return go(`/cases/${kept}?view=pay`);
  return go(`/offers?${[kept, ...others.map((item) => item.id)].map((id) => `case_id=${id}`).join("&")}`);
}
export async function dismissAdvice(form: FormData): Promise<ActionResult> {
  return send("POST", "/v1/advice/dismissed", { key: text(form, "key") ?? "" });
}
export async function saveWeights(form: FormData): Promise<ActionResult> {
  return send("PUT", "/v1/offers/weights", Object.fromEntries(CRITERIA.map((name) => [name, int(form, name) ?? 0])));
}
export async function clearTerms(form: FormData): Promise<ActionResult> {
  return send("DELETE", `/v1/cases/${pathId(form, "id")}/terms`);
}
export async function addReminder(form: FormData): Promise<ActionResult> {
  return send("POST", "/v1/reminders", {
    topic: text(form, "topic"),
    due_on: text(form, "due_on") ?? "",
    days_before: int(form, "days_before") ?? 2,
    note: text(form, "note") ?? null,
    case_id: text(form, "case_id") ?? null,
    ...(form.get("_openCase") === "1" && text(form, "case_id") ? { require_open_case: true } : {}),
  });
}
export async function markReminder(form: FormData): Promise<ActionResult> {
  return send("PATCH", `/v1/reminders/${pathId(form, "id")}`, { status: text(form, "status") });
}
export async function rescheduleReminder(form: FormData): Promise<ActionResult> {
  return send("POST", `/v1/reminders/${pathId(form, "id")}/reschedule`, {
    due_on: text(form, "due_on"),
    days_before: int(form, "days_before"),
    revision: int(form, "revision"),
    approve: flag(form, "approve"),
  });
}
export async function deleteReminder(form: FormData): Promise<ActionResult> {
  return send("DELETE", `/v1/reminders/${pathId(form, "id")}`);
}

// ---- asking for more

export async function savePlan(form: FormData): Promise<ActionResult> {
  const fields = payFields(form);
  const checked = await fields.checked({
    target_monthly_irr: fields.rials("target_monthly_irr"),
    minimum_monthly_irr: fields.rials("minimum_monthly_irr") ?? null,
    // one reason on each line
    reasons: (text(form, "reasons") ?? "").split("\n").map((line) => line.trim()).filter(Boolean),
  });
  if (!checked.ok) return checked;
  return send("PUT", `/v1/cases/${pathId(form, "id")}/negotiation`, checked.data);
}
export async function clearPlan(form: FormData): Promise<ActionResult> {
  return send("DELETE", `/v1/cases/${pathId(form, "id")}/negotiation`);
}
export async function writeMessage(form: FormData): Promise<ActionResult> {
  return send("POST", `/v1/cases/${pathId(form, "id")}/negotiation/message`, { ai: flag(form, "ai") });
}
export async function saveMessage(form: FormData): Promise<ActionResult> {
  return send("PUT", `/v1/cases/${pathId(form, "id")}/negotiation/message`, { text: text(form, "text") ?? "" });
}

// ---- letters

export async function writeLetter(form: FormData): Promise<ActionResult> {
  const kind = text(form, "kind") as LetterKind;
  const common = {
    full_name: text(form, "full_name") ?? "",
    employer: text(form, "employer") ?? "",
    written_on: text(form, "written_on") ?? "",
  };
  const job = text(form, "job_title") ?? "";
  const fields = {
    resignation: { ...common, job_title: job, last_day: text(form, "last_day") ?? "", reason: text(form, "reason") ?? null },
    certificate: {
      ...common,
      job_title: job,
      started_on: text(form, "started_on") ?? "",
      ended_on: text(form, "ended_on") ?? null,
      purpose: text(form, "purpose") ?? null,
      with_salary: flag(form, "with_salary"),
    },
    objection: { ...common, subject: text(form, "subject"), what_happened: text(form, "what_happened") ?? "", request: text(form, "request") ?? "" },
  }[kind];
  const result = await send<{ id: string }>("POST", "/v1/letters", { kind, fields, case_id: text(form, "case_id") ?? null });
  if (result.ok && result.data) await go(`/letters/${result.data.id}`);
  return result;
}
/** The negotiation message as a letter with a sender, a recipient and a date. */
export async function messageToLetter(form: FormData): Promise<ActionResult> {
  const result = await send<{ id: string }>("POST", "/v1/letters", {
    kind: "offer_reply",
    case_id: pathId(form, "id"),
    fields: {
      full_name: text(form, "full_name") ?? "",
      employer: text(form, "employer") ?? "",
      written_on: tehranDay(),
      message: text(form, "message") ?? "",
    },
  });
  if (result.ok && result.data) await go(`/letters/${result.data.id}`);
  return result;
}
export async function sendLetter(form: FormData): Promise<ActionResult> {
  return send("POST", `/v1/letters/${pathId(form, "id")}/send`, {
    review_id: text(form, "review_id") ?? "",
    to: text(form, "to") ?? "",
    reply_to: text(form, "reply_to") ?? "",
    subject: text(form, "subject") ?? "",
  });
}
export async function saveLetter(form: FormData): Promise<ActionResult> {
  return send("PUT", `/v1/letters/${pathId(form, "id")}`, { text: text(form, "text") ?? "" });
}
export async function deleteLetter(form: FormData): Promise<ActionResult> {
  const result = await send("DELETE", `/v1/letters/${pathId(form, "id")}`);
  if (result.ok) await go("/letters");
  return result;
}

// ---- sharing

export async function shareCase(form: FormData): Promise<ActionResult> {
  const scope = text(form, "scope");
  const until = text(form, "until");
  return send("POST", `/v1/cases/${pathId(form, "id")}/shares`, {
    lawyer_id: text(form, "lawyer_id"),
    scope,
    document_ids: scope === "selected" ? list(form, "document_ids") : [],
    allow_download: flag(form, "allow_download"),
    // the whole last day, in Tehran; Iran has kept one offset all year since 2022
    expires_at: until ? `${until}T23:59:00+03:30` : null,
  });
}
export async function endShare(form: FormData): Promise<ActionResult> {
  return send("DELETE", `/v1/shares/${pathId(form, "id")}`);
}
export async function declareNoConflict(form: FormData): Promise<ActionResult> {
  return send("POST", `/v1/shared-cases/${pathId(form, "id")}/declaration`, { no_conflict_of_interest: true });
}

/** A lawyer's opinion on one finding; without a verdict it is withdrawn. */
export async function giveOpinion(form: FormData): Promise<ActionResult> {
  const path = `/v1/shared-cases/${pathId(form, "share_id")}/flags/${pathId(form, "flag_id")}/opinion`;
  const verdict = text(form, "verdict");
  return verdict ? send("PUT", path, { verdict, note: text(form, "note") ?? null }) : send("DELETE", path);
}

// ---- calculators

const PATHS: Record<CalcType, string> = { net_pay: "net-pay", severance: "severance", eidi: "eidi", scenario: "scenario" };

function calculation(form: FormData) {
  const type = text(form, "type");
  const fields = payFields(form);
  if (type === "net_pay") {
    return fields.checked({ type, inputs: { gross_salary: fields.rials("gross_salary"), children_count: fields.count("children_count") ?? 0 } });
  }
  if (type === "scenario") {
    return fields.checked({
      type,
      inputs: {
        monthly_pay: fields.rials("monthly_pay"),
        base_salary: fields.rials("scenario_base"),
        children_count: fields.count("children_count") ?? 0,
        weekly_hours: fields.count("weekly_hours") ?? 44,
        on: text(form, "on") ?? "",
        raise_percent: fields.percent("raise_percent") ?? 0,
        new_weekly_hours: fields.count("new_weekly_hours"),
        overtime_hours: fields.count("overtime_hours") ?? 0,
        started_on: text(form, "started_on"),
      },
    });
  }
  if (type !== "severance" && type !== "eidi") throw new Error("Unknown calculation");
  return fields.checked({ type, inputs: { base_salary: fields.rials("base_salary"), days_worked: fields.count("days_worked") } });
}

/** Open to everybody and stored nowhere. */
export async function calculate(form: FormData): Promise<ActionResult<Computed>> {
  const checked = await calculation(form);
  if (!checked.ok) return checked;
  const { type, inputs } = checked.data;
  const result = await settle(await call("POST", `/v1/calculations/${PATHS[type]}`, { body: inputs, anonymous: true }));
  return result.ok ? { ok: true, data: { type, result: result.data } as unknown as Computed } : result;
}
export async function saveCalculation(form: FormData): Promise<ActionResult> {
  const checked = await calculation(form);
  if (!checked.ok) return checked;
  return send("POST", "/v1/calculations", { ...checked.data, case_id: text(form, "case_id") ?? null });
}
export async function deleteCalculation(form: FormData): Promise<ActionResult> {
  return send("DELETE", `/v1/calculations/${pathId(form, "id")}`);
}

// ---- questions

export async function askQuestion(form: FormData): Promise<ActionResult> {
  return send("POST", "/v1/questions", { text: text(form, "text") ?? "" });
}
export async function askAgain(form: FormData): Promise<ActionResult> {
  return send("POST", `/v1/questions/${pathId(form, "id")}/retry`);
}
export async function deleteQuestion(form: FormData): Promise<ActionResult> {
  return send("DELETE", `/v1/questions/${pathId(form, "id")}`);
}

// ---- lawyers and consultations

export async function requestConsultation(form: FormData): Promise<ActionResult> {
  const caseId = text(form, "caseId");
  const result = await send("POST", "/v1/consultations", {
    lawyerId: text(form, "lawyerId"),
    date: text(form, "date"),
    time: text(form, "time"),
    notes: text(form, "notes") ?? null,
    shareCase: Boolean(caseId),
    caseId: caseId ?? null,
  });
  if (result.ok) await go("/consultations");
  return result;
}
export async function answerConsultation(form: FormData): Promise<ActionResult> {
  const step = text(form, "step");
  if (step !== "confirm" && step !== "decline" && step !== "cancel") throw new Error("Unknown step");
  return send("POST", `/v1/consultations/${pathId(form, "id")}/${step}`);
}
export async function saveLawyer(form: FormData): Promise<ActionResult> {
  const fields = payFields(form);
  const checked = await fields.checked({
    full_name: text(form, "full_name") ?? "",
    bio: text(form, "bio") ?? null,
    city: text(form, "city") ?? null,
    license_number: text(form, "license_number") ?? "",
    license_authority: text(form, "license_authority") ?? "",
    hourly_rate_irr: fields.rials("hourly_rate_irr") ?? 0,
  });
  if (!checked.ok) return checked;
  return send("PUT", "/v1/lawyers/me", checked.data);
}

// ---- account

export async function chooseWorkspace(form: FormData): Promise<ActionResult> {
  const org = pathId(form, "org_id");
  const me = await getMe();
  if (!me?.orgs.some((o) => o.id === org)) {
    const t = await getTranslations("errors.codes");
    return { ok: false, error: { status: 403, title: t("not_your_workspace") } };
  }
  (await cookies()).set(ORG_COOKIE, org, {
    httpOnly: true,
    secure: env().APP_URL.startsWith("https://"),
    sameSite: "lax",
    path: "/",
    maxAge: 365 * 86400,
  });
  return { ok: true };
}
export async function deleteMyData(): Promise<ActionResult> {
  return send("DELETE", "/v1/me/data");
}

// ---- staff

const KINDS = ["rule-sets", "provisions", "lawyers"];
const record = (form: FormData) => {
  const kind = pathId(form, "kind");
  if (!KINDS.includes(kind)) throw new Error("Unknown kind");
  return `/v1/console/${kind}/${pathId(form, "id")}`;
};

export async function importTables(): Promise<ActionResult> {
  return send("POST", "/v1/console/rule-sets/import");
}
export async function approve(form: FormData): Promise<ActionResult> {
  return send("POST", `${record(form)}/sign-off`);
}
export async function withdraw(form: FormData): Promise<ActionResult> {
  return send("POST", `${record(form)}/withdraw`);
}
export async function saveProvision(form: FormData): Promise<ActionResult> {
  const id = text(form, "id");
  return send(id ? "PUT" : "POST", id ? `/v1/console/provisions/${pathId(form, "id")}` : "/v1/console/provisions", {
    label: text(form, "label") ?? "",
    title: text(form, "title") ?? "",
    keywords: (text(form, "keywords") ?? "")
      .split(/[,،\n]/)
      .map((word) => word.trim())
      .filter(Boolean),
    content: text(form, "content") ?? "",
    text_kind: text(form, "text_kind"),
    source: text(form, "source") ?? "",
  });
}
export async function stopLawyer(form: FormData): Promise<ActionResult> {
  const step = text(form, "step");
  if (step !== "suspend" && step !== "reject") throw new Error("Unknown step");
  return send("POST", `/v1/console/lawyers/${pathId(form, "id")}/${step}`, { reason: text(form, "reason") ?? "" });
}

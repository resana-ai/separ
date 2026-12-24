/** The API's open answers, as the pages read them. Money is in rials. */

export type Severity = "conflict" | "high_risk" | "ambiguous" | "info";
export type CaseKind = "offer" | "contract" | "issue" | "settlement";
export type Coverage = "labor_law" | "not_covered" | "unknown";
export type ReviewStatus = "queued" | "running" | "completed" | "failed";

export const CASE_KINDS: readonly CaseKind[] = ["contract", "offer", "settlement", "issue"];
export const EMPLOYMENT_TYPES = ["employee", "contractor", "government", "unknown"] as const;
export const SEVERITIES: readonly Severity[] = ["conflict", "high_risk", "ambiguous", "info"];

export interface List<T> {
  items: T[];
  next_cursor?: string;
  total?: number;
}

export interface CaseDocument {
  id: string;
  version: number;
  name: string;
  status: "uploaded" | "parsed" | "failed";
  content_type: string;
  size: number;
  created_at: string;
}

export interface Case {
  id: string;
  title: string;
  kind: CaseKind;
  status: "open" | "archived";
  employment_type: (typeof EMPLOYMENT_TYPES)[number];
  coverage: Coverage;
  /** "direct", or the product whose news started the case. */
  source: string;
  has_terms: boolean;
  created_at: string;
  updated_at: string;
  latest_review: { id: string; status: ReviewStatus; counts: (Record<Severity, number> & { missing: number }) | null } | null;
}

/** An offer as the person wrote it down; anything but the pay may be unknown. */
export interface Terms {
  monthly_gross_irr: number;
  yearly_extra_irr: number | null;
  children_count: number;
  weekly_hours: number | null;
  contract_months: number | null;
  probation_months: number | null;
  leave_days: number | null;
  remote_days: number | null;
  insured: boolean | null;
  job_title: string | null;
  city: string | null;
  starts_on: string | null;
  notice_days: number | null;
  /** Empty when there are none, null when the person does not know. */
  benefits: (typeof BENEFITS)[number][] | null;
}

export const BENEFITS = ["meals", "transport", "health", "bonus", "training", "equipment", "flexible", "loan", "stock", "childcare"] as const;
export const CRITERIA = ["take_home", "benefits", "hours", "leave", "notice"] as const;
export type Criterion = (typeof CRITERIA)[number];
/** How much each part of an offer matters to the person, from 0 to 5. */
export type Weights = Record<Criterion, number>;

export interface Ranking {
  weights: Weights;
  pay: "net" | "gross";
  /** Best first; the score is out of 100, and so is each part. */
  items: { id: string; score: number | null; parts: Partial<Record<Criterion, number>> }[];
  /** Left out for every offer, because one of them does not state it. */
  skipped: Criterion[];
}

export interface CaseDetail extends Case {
  documents: CaseDocument[];
  terms: Terms | null;
  calculations: Saved[];
}

/** Pay people reported to Shafaf for a job, or why there is none. */
export type Market =
  | { status: "no_title" | "unknown_title" | "no_data" | "unavailable" }
  | {
      status: "ok";
      role_fa: string | null;
      role_en: string | null;
      low_irr: number;
      high_irr: number;
      place_fa: string | null;
      place_en: string | null;
      /** The figures are for a wider area than the city the person entered. */
      wider: boolean;
      people: string | null;
      published_at: string | null;
      url: string | null;
      position: "below" | "near" | "above" | null;
    };

export interface OfferValue {
  net_monthly_irr: number | null;
  net_hourly_irr: number | null;
  ruleset: { version: string; source: string } | null;
  market: Market;
}

export interface ComparedOffer extends Case {
  terms: Terms | null;
  value: OfferValue | null;
  next_deadline: string | null;
}

export interface Clauses {
  items: { id: string; label: string; text: string; findings: { title: string; severity: Severity; citation: string }[] }[];
  sources: { label: string; title: string; content: string; text_kind: "summary" | "official"; source: string; approved_on: string }[];
}

/** Two versions of a contract. `changed` marks the words that differ. */
export interface ChangeLine {
  kind: "same" | "changed" | "added" | "removed";
  before: { label: string; parts: { text: string; changed: boolean }[] } | null;
  after: ChangeLine["before"];
}
interface Named {
  title: string;
  severity: Severity;
  citation: string;
  evidence?: { version: number; label: string; text: string }[];
}
export interface Changes {
  versions: number[];
  before: number;
  after: number;
  before_review_id: string;
  after_review_id: string;
  lines: ChangeLine[];
  counts: Record<ChangeLine["kind"], number>;
  resolved: Named[];
  new_findings: Named[];
}

export interface Negotiation {
  plan: {
    target_monthly_irr: number;
    minimum_monthly_irr: number | null;
    reasons: string[];
    message: string | null;
    message_by: "template" | "ai" | "person" | null;
    ai_status: "preparing" | "failed" | null;
    ai_error: string | null;
  } | null;
  offer_monthly_irr: number | null;
  job_title: string | null;
  target_net_irr: number | null;
  market: Market | { status: "no_terms" };
}

export const LETTER_KINDS = ["resignation", "certificate", "objection"] as const;
export type LetterKind = (typeof LETTER_KINDS)[number];
export const OBJECTION_SUBJECTS = ["wage", "dismissal", "insurance", "overtime", "other"] as const;

export interface LetterTemplates {
  items: { kind: LetterKind; citation: string; note: string }[];
  written_on: string;
  signed_off: boolean;
}
export interface Letter {
  id: string;
  review_id: string;
  kind: LetterKind | "offer_reply";
  case_id: string | null;
  text: string;
  fields: { employer: string; full_name: string };
  /** Null for a letter that states no law. */
  basis: { citation: string; note: string } | null;
  signed_off: boolean;
  /** Core's word on the last e-mail; null when it did not say. */
  sent: { to: string; at: string; status?: string | null; review_id?: string }[];
  created_at: string;
  updated_at: string;
}

export const TOPICS = ["answer_offer", "sign_contract", "probation_end", "renewal", "notice", "contract_end", "complaint", "other"] as const;

export interface SuggestedDate {
  topic: (typeof TOPICS)[number];
  due_on: string;
}

export interface Reminder {
  id: string;
  kind: "deadline" | "offer_stage" | "offer_accepted";
  topic: (typeof TOPICS)[number] | null;
  note: string | null;
  source: string;
  occurred_at: string | null;
  due_on: string | null;
  remind_on: string | null;
  schedule_history?: { due_on: string; remind_on: string; changed_at: string }[];
  letters?: { id: string; kind: LetterKind | "offer_reply"; created_at: string }[];
  days_left: number | null;
  status: "open" | "done";
  case_id: string | null;
  created_at: string;
}

/** Addresses from Core's registry; null when the product is not there. */
export type Neighbours = Record<"shafaf" | "tajrobe" | "sohbat", string | null>;

export interface Flag {
  id: string;
  rule_id: string;
  severity: Severity;
  title: string;
  clause_label: string;
  clause_quote?: string;
  explanation: string;
  citation: string;
  recommendation: string;
  user_status: "open" | "resolved" | "accepted_risk";
  opinions: Opinion[];
}

export const VERDICTS = ["agree", "disagree", "depends"] as const;

/** What a lawyer the case was shared with says about a finding. */
export interface Opinion {
  lawyer_id: string;
  /** Empty when the lawyer has left Separ. */
  lawyer_name: string | null;
  verdict: (typeof VERDICTS)[number];
  note: string | null;
  at: string;
}

export interface MissingItem {
  item_code: string;
  title: string;
  description: string;
  citation: string;
}

export interface Review {
  id: string;
  document_id: string;
  status: ReviewStatus;
  error_code: string | null;
  coverage: Coverage;
  summary: { conflicts: number; high_risk: number; ambiguous: number; info: number; missing: number } | null;
  flags: Flag[];
  missing_items: MissingItem[];
  unreadable_pages: number[];
  rule_pack_version: string | null;
  rules_written_on: string | null;
  rules_signed_off: boolean;
  completed_at: string | null;
}

export interface Draft {
  id: string;
  text: string;
  created_at: string;
}

export interface Share {
  id: string;
  lawyer_id: string;
  lawyer_name: string;
  scope: "summary" | "selected" | "full";
  document_ids: string[];
  allow_download: boolean;
  expires_at: string;
  status: "active" | "revoked" | "expired";
  accesses: { action: "opened" | "document" | "download"; document_id: string | null; at: string }[];
}

export interface SharedCase {
  id: string;
  scope: Share["scope"];
  allow_download: boolean;
  expires_at: string;
  conflict_declared: boolean;
}

export interface SharedCaseDetail {
  id: string;
  scope: Share["scope"];
  expires_at: string;
  allow_download: boolean;
  kind: CaseKind;
  coverage: Coverage;
  title: string | null;
  documents: { id: string; version: number; status: string }[];
  reviews: Review[];
}

export interface SharedDocument {
  id: string;
  clauses: { label: string; text: string }[];
  download_url: string | null;
}

export type CalcType = "net_pay" | "severance" | "eidi" | "scenario";
export const CALC_TYPES: readonly CalcType[] = ["net_pay", "scenario", "severance", "eidi"];

interface FromTable {
  year: number;
  ruleset: { version: string; source: string; effective_from?: string };
}
export interface NetPay extends FromTable {
  gross_salary: number;
  social_security_employee: number;
  taxable_salary: number;
  tax_amount: number;
  child_allowance: number;
  net_pay: number;
}
export interface Severance {
  base_monthly_salary: number;
  days_worked: number;
  severance_amount: number;
  citation: string;
}
export interface Eidi extends FromTable {
  base_monthly_salary: number;
  days_worked: number;
  annual_full_eidi: number;
  eidi_amount: number;
  legal_ceiling: number;
  citation: string;
}
export interface Scenario extends FromTable {
  on: string;
  /** The year of `on` has no approved table yet, so the last one was used. */
  older_table: boolean;
  before: { gross: number; net: number };
  after: { gross: number; pay: number; hourly: number; overtime: number; net: number };
  net_pay: number;
  difference: number;
  leaving: { days_worked: number; days_this_year: number; severance_amount: number; eidi_amount: number; total: number } | null;
  citations: string[];
}
export type Computed =
  | { type: "net_pay"; result: NetPay }
  | { type: "severance"; result: Severance }
  | { type: "eidi"; result: Eidi }
  | { type: "scenario"; result: Scenario };
export type Saved = Computed & { id: string; case_id: string | null; created_at: string; inputs: Record<string, number | string | null> };

export interface Reviewed {
  approvals: number;
  approvals_needed: number;
  approved_by_me: boolean;
}

export interface RuleSet {
  id: string;
  version: string;
  year: number;
  revision: number;
  effective_from: string;
  source_ref: string;
  values: Record<string, number>;
  status: "draft" | "published" | "withdrawn";
}

export interface Provision {
  id: string;
  label: string;
  title: string;
  keywords: string[];
  content: string;
  text_kind: "summary" | "official";
  source: string;
  status: RuleSet["status"];
}

export interface Question {
  id: string;
  text: string;
  status: "queued" | "running" | "answered" | "no_answer" | "failed";
  answer: string | null;
  claims: { text: string; provision_ids: string[]; citations: string[] }[];
  created_at: string;
}

export interface Usage {
  reviews_per_month: { used: number; limit: number | null };
  questions_per_month: { used: number; limit: number | null };
}

export interface Lawyer {
  id: string;
  fullName: string;
  bio: string | null;
  city: string | null;
  hourlyRate: number;
  licenseAuthority: string;
  verifiedAt: string | null;
}

export interface OwnLawyer extends Lawyer {
  licenseNumber: string;
  status: "pending" | "verified" | "rejected" | "suspended";
  statusReason: string | null;
}

export interface Consultation {
  id: string;
  lawyerId: string;
  lawyerName: string;
  status: "requested" | "confirmed" | "declined" | "cancelled";
  startTime: string;
  endTime: string;
  priceIrr: number;
  sharesCaseWhenConfirmed: boolean;
  notes?: string | null;
}

/** A term read from the person's own file by fixed patterns, with the words it came from. */
export interface FoundTerm {
  field: "monthly_gross_irr" | "weekly_hours" | "contract_months" | "probation_months" | "leave_days" | "notice_days";
  value: number;
  clause: string;
  quote: string;
}

/** A next step the rules found, with the rows it comes from. */
export interface Step {
  key: string;
  kind: "deadline" | "open_risks" | "write_message" | "enter_terms" | "compare_offers";
  case_id: string | null;
  case_title: string | null;
  count: number | null;
  date: string | null;
  topic: (typeof TOPICS)[number] | null;
  case_ids: string[];
}

/** An offer from Jooya or Jaryan; what they do not know is null. */
export type HandedOffer = Partial<Terms> & { title: string; company: string | null; answer_by: string | null };

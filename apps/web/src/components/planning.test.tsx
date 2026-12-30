import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";
import en from "@/i18n/messages/en.json";
import fa from "@/i18n/messages/fa.json";
import type { ComparedOffer, Market, Ranking, Review, Scenario } from "@/lib/types";
import { MarketPay } from "./market";
import { OfferRanking } from "./offer-ranking";
import { Outcome } from "./outcome";
import { ReviewResult } from "./review";
import { TermsFields } from "./terms-fields";

vi.mock("@/i18n/navigation", () => ({ Link: "a", useRouter: () => ({ refresh: vi.fn() }) }));
vi.mock("@/lib/mutations", () => ({ saveWeights: vi.fn(), giveOpinion: vi.fn(), markFlag: vi.fn() }));

const texts = { fa, en };
const show = (node: ReactNode, locale: "fa" | "en") =>
  render(
    <NextIntlClientProvider locale={locale} messages={texts[locale]} timeZone="Asia/Tehran">
      {node}
    </NextIntlClientProvider>,
  );

const offers = [
  { id: "a", title: "آبان" },
  { id: "b", title: "مهر" },
] as ComparedOffer[];
const ranking: Ranking = {
  weights: { take_home: 5, benefits: 3, hours: 3, leave: 0, notice: 3 },
  pay: "gross",
  items: [
    { id: "b", score: 96, parts: { take_home: 100, hours: 90 } },
    { id: "a", score: 88, parts: { take_home: 80, hours: 100 } },
  ],
  skipped: ["benefits", "notice"],
};

describe.each(["fa", "en"] as const)("offers in the person's own order (%s)", (locale) => {
  const t = texts[locale].ranking;
  it("puts the best first, says what was left out and that gross pay was compared", () => {
    const { container } = show(<OfferRanking ranking={ranking} offers={offers} />, locale);
    expect([...container.querySelectorAll("[data-rank] bdi")].map((node) => node.textContent)).toEqual(["مهر", "آبان"]);
    expect(screen.getByText(t.bodyGross)).toBeInTheDocument();
    expect(container).toHaveTextContent(t.criteria.notice);
    expect(container.querySelectorAll("input[type=range]")).toHaveLength(5);
  });
  it("shows where the points come from", async () => {
    show(<OfferRanking ranking={ranking} offers={offers} />, locale);
    const [first] = screen.getAllByRole("button", { expanded: false });
    await userEvent.click(first!);
    expect(first).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("list")).toHaveTextContent(t.criteria.hours);
  });
  it("says so when nothing can be scored", () => {
    show(<OfferRanking ranking={{ ...ranking, items: ranking.items.map((item) => ({ ...item, score: null, parts: {} })) }} offers={offers} />, locale);
    expect(screen.getByText(t.nothing)).toBeInTheDocument();
  });
});

const scenario: Scenario = {
  year: 1405,
  on: "2027-03-25",
  older_table: true,
  before: { gross: 250_000_000, net: 225_000_000 },
  after: { gross: 300_000_000, pay: 300_000_000, hourly: 1_363_636, overtime: 19_090_909, net: 268_000_000 },
  net_pay: 268_000_000,
  difference: 43_000_000,
  leaving: { days_worked: 400, days_this_year: 5, severance_amount: 270_000_000, eidi_amount: 8_000_000, total: 278_000_000 },
  citations: ["ماده ۵۹ قانون کار"],
  ruleset: { version: "1405.1", source: "جدول آزمایشی" },
};

it.each(["fa", "en"] as const)("a scenario names its older table and its unsigned formula (%s)", (locale) => {
  const { container } = show(<Outcome type="scenario" result={scenario} />, locale);
  const t = texts[locale].calculators;
  expect(container.querySelector("[data-total]")).toHaveAttribute("data-total", "268000000");
  for (const text of [t.rowDifference, t.rowOvertime, t.rowSeverance, t.unsigned]) expect(screen.getByText(text)).toBeInTheDocument();
  expect(screen.getByRole("status")).toHaveTextContent(locale === "fa" ? "۱۴۰۵" : "1405");
  expect(container).toHaveTextContent("ماده ۵۹ قانون کار");
});

const market = {
  status: "ok",
  role_fa: "کارشناس فروش",
  role_en: "Sales specialist",
  low_irr: 200_000_000,
  high_irr: 260_000_000,
  place_fa: "سراسر ایران",
  place_en: "All of Iran",
  wider: true,
  people: "10-19",
  published_at: "2026-12-01T00:00:00Z",
  url: null,
  position: null,
} satisfies Market;

it.each(["fa", "en"] as const)("reported pay names the actual region and flags a missing city match (%s)", (locale) => {
  const { container, unmount } = show(<MarketPay market={market} />, locale);
  const wider = locale === "fa" ? "نتیجه‌ای برای شهر شما پیدا نشد." : "A city-specific match was unavailable.";
  expect(container).toHaveTextContent(locale === "fa" ? market.place_fa : market.place_en);
  expect(container).toHaveTextContent(wider);
  unmount();
  const exact = show(<MarketPay market={{ ...market, place_fa: "تهران", place_en: "Tehran", wider: false }} />, locale);
  expect(exact.container).toHaveTextContent(locale === "fa" ? "تهران" : "Tehran");
  expect(exact.container).not.toHaveTextContent(wider);
});

const flag = {
  id: "f1",
  rule_id: "R1",
  title: "سفته",
  severity: "high_risk",
  user_status: "open",
  clause_label: "ماده ۳",
  clause_quote: "تحویل سفته",
  explanation: "…",
  recommendation: "…",
  citation: "ماده ۱۰ قانون کار",
  opinions: [{ lawyer_id: "l1", lawyer_name: "آرش کیانی", verdict: "agree", note: "این بند را نپذیرید.", at: "2026-12-23T08:00:00Z" }],
};
const review = {
  id: "r1",
  status: "completed",
  rule_pack_version: "rp-1",
  rules_written_on: "2026-12-23",
  rules_signed_off: false,
  coverage: "covered",
  unreadable_pages: [],
  summary: { conflicts: 0, high_risk: 1, ambiguous: 0, info: 0, missing: 0 },
  flags: [flag],
  missing_items: [],
} as unknown as Review;

describe.each(["fa", "en"] as const)("a lawyer's opinion (%s)", (locale) => {
  const t = texts[locale].review;
  it("is shown to the person with the lawyer's name, and never as a sign-off of the rules", () => {
    show(<ReviewResult review={review} editable />, locale);
    expect(screen.getByText("آرش کیانی")).toBeInTheDocument();
    expect(screen.getByText(t.verdicts.agree)).toBeInTheDocument();
    expect(screen.getByText(t.unsignedTitle)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: t.saveOpinion })).toBeNull();
  });
  it("can be changed or withdrawn by the lawyer", () => {
    show(<ReviewResult review={review} shareId="s1" />, locale);
    expect(screen.getByRole("button", { name: t.saveOpinion })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: t.withdrawOpinion })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: t.choices.accepted_risk })).toBeNull();
  });
});

it.each(["fa", "en"] as const)("an offer from another product leaves what is not known empty (%s)", (locale) => {
  const { container } = show(
    <form>
      <TermsFields terms={{ job_title: "کارشناس فروش", city: "شیراز", monthly_gross_irr: undefined }} />
    </form>,
    locale,
  );
  const field = (name: string) => container.querySelector<HTMLInputElement>(`[name=${name}]`)!;
  expect(field("city")).toHaveValue("شیراز");
  expect(field("monthly_gross_irr")).toHaveValue("");
  expect(field("weekly_hours")).toHaveValue("");
});

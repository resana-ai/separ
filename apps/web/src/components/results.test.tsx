import { render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";
import en from "@/i18n/messages/en.json";
import fa from "@/i18n/messages/fa.json";
import type { Review } from "@/lib/types";
import { Figures } from "./figures";
import { Outcome } from "./outcome";
import { ReviewResult } from "./review";
import { UsageLine } from "./usage";

vi.mock("@/i18n/navigation", () => ({ Link: "a", useRouter: () => ({ refresh: vi.fn() }) }));
vi.mock("@/lib/mutations", () => ({ markFlag: vi.fn(), giveOpinion: vi.fn() }));

const show = (node: ReactNode, locale: "fa" | "en" = "en") =>
  render(
    <NextIntlClientProvider locale={locale} messages={locale === "fa" ? fa : en} timeZone="Asia/Tehran">
      {node}
    </NextIntlClientProvider>,
  );

const review = {
  id: "r1",
  status: "completed",
  error_code: null,
  rule_pack_version: "rp-1",
  rules_written_on: "2026-12-23",
  rules_signed_off: false,
  coverage: "covered",
  completed_at: "2026-12-23T08:00:00Z",
  unreadable_pages: [],
  summary: { conflicts: 1, high_risk: 0, ambiguous: 0, info: 0, missing: 0 },
  flags: [
    {
      id: "f1",
      rule_id: "R1",
      title: "دورهٔ آزمایشی",
      severity: "conflict",
      user_status: "open",
      clause_label: "ماده ۲",
      clause_quote: "شش ماه",
      explanation: "بیش از حد قانونی",
      recommendation: "اصلاح شود",
      citation: "ماده ۱۱ قانون کار",
      opinions: [],
    },
  ],
  missing_items: [],
} as unknown as Review;

describe("a finished review", () => {
  it("says the rules are unsigned until a legal reviewer signs them", () => {
    show(<ReviewResult review={review} />);
    expect(screen.getByText(en.review.unsignedTitle)).toBeInTheDocument();
    expect(screen.getByText("ماده ۱۱ قانون کار")).toBeInTheDocument();
  });
  it("lets only the owner change a finding", () => {
    const { unmount } = show(<ReviewResult review={review} />);
    expect(screen.queryByRole("button")).toBeNull();
    unmount();
    show(<ReviewResult review={review} editable />);
    expect(screen.getByRole("button", { name: en.review.choices.open })).toHaveAttribute("aria-pressed", "true");
  });
  it("does not call a contract without findings safe", () => {
    show(<ReviewResult review={{ ...review, flags: [] }} />);
    expect(screen.getByText(en.review.cleanBody)).toBeInTheDocument();
  });
});

it("shows amounts in toman with the figures of the language", () => {
  const result = { base_monthly_salary: 250_000_000, days_worked: 365, severance_amount: 250_000_000, citation: "ماده ۲۴ قانون کار" };
  const { container } = show(<Outcome type="severance" result={result as never} />, "fa");
  expect(container.querySelector("[data-total]")).toHaveTextContent("۲۵٬۰۰۰٬۰۰۰");
});

it.each([
  ["fa", "۰٫۷ تومان", "۲٫۷۲۵٪"],
  ["en", "0.7 Toman", "2.725%"],
] as const)("retains individual rials and fractional rates in %s tables", (locale, money, rate) => {
  const { container } = show(<Figures values={{ minimum_daily_wage_irr: 7, tax_bracket_1_rate: 0.02725 }} />, locale);
  expect(container).toHaveTextContent(money);
  expect(container).toHaveTextContent(rate);
});

it("names the figures of a table and keeps one it does not know", () => {
  show(<Figures values={{ insurance_employee_rate: 0.07, tax_bracket_2_rate: 0.1, new_key: 3 }} />);
  expect(screen.getByText("Employee insurance")).toBeInTheDocument();
  expect(screen.getByText("Tax bracket 2, rate")).toBeInTheDocument();
  expect(screen.getByText("new_key")).toBeInTheDocument();
});

it("says when this month’s share is used up", () => {
  const { container, unmount } = show(<UsageLine used={2} limit={2} kind="reviews" />);
  expect(container).toHaveTextContent(en.usage.full);
  unmount();
  expect(show(<UsageLine used={9} limit={null} kind="reviews" />).container).toBeEmptyDOMElement();
});

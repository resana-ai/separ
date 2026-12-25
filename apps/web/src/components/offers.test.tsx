import { render, screen, within } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";
import en from "@/i18n/messages/en.json";
import fa from "@/i18n/messages/fa.json";
import type { ComparedOffer, Market } from "@/lib/types";
import { MarketPay } from "./market";
import { OfferTable } from "./offer-table";

vi.mock("@/i18n/navigation", () => ({ Link: "a" }));

const show = (node: ReactNode, locale: "fa" | "en" = "en") =>
  render(
    <NextIntlClientProvider locale={locale} messages={locale === "fa" ? fa : en} timeZone="Asia/Tehran">
      {node}
    </NextIntlClientProvider>,
  );

const reported: Market = {
  status: "ok",
  role_fa: "کارشناس فروش",
  role_en: "Sales specialist",
  low_irr: 200_000_000,
  high_irr: 260_000_000,
  place_fa: "سراسر ایران",
  place_en: "All of Iran",
  wider: false,
  people: "10-19",
  published_at: "2026-12-01T00:00:00Z",
  url: "https://shafaf.example/salaries/sales",
  position: "below",
};

const offer = (id: string, net: number | null) =>
  ({
    id,
    title: id,
    latest_review: null,
    next_deadline: null,
    terms: { monthly_gross_irr: 250_000_000, yearly_extra_irr: null, children_count: 0, weekly_hours: 44, contract_months: 12, probation_months: null, leave_days: null, remote_days: null, insured: null, job_title: null, city: null, starts_on: null, notice_days: null, benefits: null },
    value: { net_monthly_irr: net, net_hourly_irr: null, ruleset: null, market: { status: "no_title" } },
  }) as unknown as ComparedOffer;

const row = (name: string) => within(screen.getByRole("rowheader", { name }).closest("tr") as HTMLElement);

describe("pay from Shafaf", () => {
  it("comes with its sample size, date and link", () => {
    show(<MarketPay market={reported} />);
    expect(screen.getByText(/10-19 people/)).toBeInTheDocument();
    expect(screen.getByText(/below the middle range/)).toBeInTheDocument();
    expect(screen.getByText(/10-19 people/)).toHaveTextContent(/published \S+/);
    expect(screen.getByText(/Middle range/)).toHaveTextContent("20,000,000 Toman to 26,000,000 Toman");
    expect(screen.getByRole("link", { name: "See it in Shafaf" })).toHaveAttribute("href", reported.url);
  });

  it.each(["no_title", "unknown_title", "no_data", "unavailable"] as const)("says why there is none: %s", (status) => {
    show(<MarketPay market={{ status }} />, "fa");
    expect(screen.getByText(fa.market[status])).toBeInTheDocument();
    expect(screen.queryByRole("link")).toBeNull();
  });
});

describe("offers side by side", () => {
  it.each(["en", "fa"] as const)("distinguishes a published range without net pay from no job title in %s", (locale) => {
    const first = offer("a", null);
    if (!first.value || reported.status !== "ok") throw new Error("Missing published range fixture");
    first.value.market = { ...reported, position: null };
    show(<OfferTable offers={[first, offer("b", 220_000_000)]} />, locale);
    const messages = locale === "fa" ? fa.offers : en.offers;
    const market = row(messages.rows.market);
    expect(market.getByText(messages.marketShort.rangeOnly)).toBeInTheDocument();
    expect(market.getByText(messages.marketShort.no_title)).toBeInTheDocument();
    expect(market.queryByText(messages.marketShort.below)).toBeNull();
  });

  it("marks the highest net pay only when both are known and differ", () => {
    show(<OfferTable offers={[offer("a", 200_000_000), offer("b", 220_000_000)]} />);
    expect(row("Monthly net").getAllByText("Highest")).toHaveLength(1);
    expect(row("Monthly gross").queryByText("Highest")).toBeNull();
  });

  it("shows what the offer does not state instead of a guess", () => {
    show(<OfferTable offers={[offer("a", null), offer("b", 220_000_000)]} />);
    expect(screen.queryByText("Highest")).toBeNull();
    expect(row("Yearly leave").getAllByText("Not stated")).toHaveLength(2);
    expect(row("Missing").getAllByText("Not reviewed")).toHaveLength(2);
  });
});

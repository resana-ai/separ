import { Badge } from "@resana/ui/badge";
import { useLocale, useTranslations } from "next-intl";
import { formatter } from "@/lib/format";
import type { ComparedOffer } from "@/lib/types";
import { AppLink } from "./app-link";
import { ComparisonRegion } from "./comparison-region";

type Row = { key: string; show: (offer: ComparedOffer) => string; rank?: (offer: ComparedOffer) => number | null | undefined };

/** Offers side by side, one column each. The highest net pay is marked; the rest is for the person to weigh. */
export function OfferTable({ offers }: { offers: ComparedOffer[] }) {
  const t = useTranslations("offers");
  const terms = useTranslations("terms");
  const f = formatter(useLocale());
  const months = (n: number | null | undefined) => (n == null ? terms("unknown") : t("monthsValue", { n: f.number(n) }));
  const days = (n: number | null | undefined) => (n == null ? terms("unknown") : t("daysValue", { n: f.number(n) }));
  const rows: Row[] = [
    { key: "gross", show: (o) => f.money(o.terms?.monthly_gross_irr) },
    { key: "net", show: (o) => f.money(o.value?.net_monthly_irr), rank: (o) => o.value?.net_monthly_irr },
    { key: "hourly", show: (o) => f.money(o.value?.net_hourly_irr), rank: (o) => o.value?.net_hourly_irr },
    { key: "extra", show: (o) => (o.terms?.yearly_extra_irr == null ? terms("unknown") : f.money(o.terms.yearly_extra_irr)) },
    { key: "hours", show: (o) => (o.terms?.weekly_hours == null ? terms("unknown") : f.number(o.terms.weekly_hours)) },
    { key: "months", show: (o) => months(o.terms?.contract_months) },
    { key: "probation", show: (o) => months(o.terms?.probation_months) },
    { key: "leave", show: (o) => days(o.terms?.leave_days) },
    { key: "notice", show: (o) => days(o.terms?.notice_days) },
    { key: "benefits", show: (o) => (o.terms?.benefits == null ? terms("unknown") : o.terms.benefits.length ? f.list(o.terms.benefits.map((b) => terms(`benefitNames.${b}`))) : terms("noBenefits")) },
    { key: "remote", show: (o) => days(o.terms?.remote_days) },
    { key: "insured", show: (o) => (o.terms?.insured == null ? terms("unknown") : terms(o.terms.insured ? "insuredYes" : "insuredNo")) },
    {
      key: "market",
      show: (o) => {
        const market = o.value?.market;
        if (!market) return terms("unknown");
        if (market.status !== "ok") return t(`marketShort.${market.status}`);
        return t(`marketShort.${market.position ?? "rangeOnly"}`);
      },
    },
    { key: "findings", show: (o) => (o.latest_review?.counts ? f.number(o.latest_review.counts.conflict + o.latest_review.counts.high_risk) : t("notReviewed")) },
    { key: "missing", show: (o) => (o.latest_review?.counts ? f.number(o.latest_review.counts.missing) : t("notReviewed")) },
    { key: "deadline", show: (o) => f.date(o.next_deadline) },
  ];
  return (
    <ComparisonRegion label={t("title")}>
      <table className="w-full min-w-[36rem] text-sm" data-offers={offers.length}>
        <thead>
          <tr className="border-b border-line">
            <th scope="col" className="p-4 text-start font-medium text-muted">
              {t("offer")}
            </th>
            {offers.map((offer) => (
              <th key={offer.id} scope="col" className="p-4 text-start font-semibold">
                <AppLink href={`/cases/${offer.id}?view=pay`} className="inline-block max-w-60 underline underline-offset-4 [overflow-wrap:anywhere]">
                  <bdi>{offer.title}</bdi>
                </AppLink>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => {
            const ranks = offers.map((offer) => row.rank?.(offer) ?? null).filter((n): n is number => n !== null);
            const best = ranks.length > 1 && new Set(ranks).size > 1 ? Math.max(...ranks) : null;
            return (
              <tr key={row.key} data-row={row.key} className="border-b border-line last:border-0">
                <th scope="row" className="p-4 text-start font-normal text-muted">
                  {t(`rows.${row.key}` as "rows.net")}
                </th>
                {offers.map((offer) => (
                  <td key={offer.id} className="p-4">
                    <span className="inline-flex flex-wrap items-center gap-2">
                      {row.show(offer)}
                      {best !== null && row.rank?.(offer) === best ? <Badge tone="product">{t("best")}</Badge> : null}
                    </span>
                  </td>
                ))}
              </tr>
            );
          })}
        </tbody>
      </table>
    </ComparisonRegion>
  );
}

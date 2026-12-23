import { Button } from "@resana/ui/button";
import { ExternalLink } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { formatter } from "@/lib/format";
import type { Market } from "@/lib/types";

/** Pay reported in Shafaf for the job, with its sample size and date, or the plain reason there is none. */
export function MarketPay({ market }: { market: Market }) {
  const t = useTranslations("market");
  const f = formatter(useLocale());
  if (market.status !== "ok") {
    return (
      <p className="text-sm text-muted" data-market={market.status}>
        {t(market.status)}
      </p>
    );
  }
  return (
    <div className="grid gap-2 text-sm" data-market="ok">
      <p className="font-medium">{f.locale === "en" ? (market.role_en ?? market.role_fa) : (market.role_fa ?? market.role_en)}</p>
      <p className="text-lg font-semibold">{t("range", { low: f.money(market.low_irr), high: f.money(market.high_irr) })}</p>
      <p>{t(market.wider ? "placeWider" : "place", { place: (f.locale === "en" ? (market.place_en ?? market.place_fa) : (market.place_fa ?? market.place_en)) ?? "—" })}</p>
      {market.position ? <p>{t(market.position)}</p> : null}
      <p className="text-muted">{t("sample", { people: f.digits(market.people ?? "—"), date: f.date(market.published_at) })}</p>
      {market.url ? (
        <Button asChild variant="outline" size="sm" className="justify-self-start">
          <a href={market.url} rel="noreferrer"><ExternalLink aria-hidden /> {t("open")}</a>
        </Button>
      ) : null}
    </div>
  );
}

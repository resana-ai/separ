import { useLocale, useTranslations } from "next-intl";
import { formatter } from "@/lib/format";
import type { RuleSet } from "@/lib/types";

/** Wages first, then insurance and the tax brackets in order. */
const ORDER = ["minimum_daily", "minimum_monthly", "child_", "insurance_"];
function rank(key: string): number {
  const at = ORDER.findIndex((start) => key.startsWith(start));
  if (at >= 0) return at;
  const bracket = /^tax_bracket_(\d+)_(up_to|rate)/.exec(key);
  return bracket ? 10 + Number(bracket[1]) * 2 + (bracket[2] === "rate" ? 1 : 0) : 1000;
}

/** The numbers of one year. Unknown keys of a newer table are shown under their own name instead of hidden. */
export function Figures({ values }: { values: RuleSet["values"] }) {
  const t = useTranslations("figures");
  const f = formatter(useLocale());
  // Reviewers need to see individual rials and fractional percentages before approving a table.
  const numbers = new Intl.NumberFormat(f.locale, { maximumFractionDigits: 18 });
  const rates = new Intl.NumberFormat(f.locale, { style: "percent", maximumFractionDigits: 18 });
  const amount = (key: string, value: number) => {
    if (key.endsWith("_irr")) return t("toman", { amount: numbers.format(value / 10) });
    return key.endsWith("_rate") ? rates.format(value) : numbers.format(value);
  };
  const label = (key: string) => {
    const bracket = /^tax_bracket_(\d+)_(up_to_irr|rate)$/.exec(key);
    if (bracket) return t(bracket[2] === "rate" ? "bracketRate" : "bracketLimit", { n: f.number(Number(bracket[1])) });
    const known = `keys.${key}` as "keys.minimum_daily_wage_irr";
    return t.has(known) ? t(known) : key;
  };
  return (
    <dl className="grid gap-x-8 gap-y-2 text-sm sm:grid-cols-2">
      {Object.entries(values).sort(([a], [b]) => rank(a) - rank(b)).map(([key, value]) => (
        <div key={key} className="flex min-w-0 flex-wrap items-baseline justify-between gap-x-4 gap-y-1 border-b border-line pb-2">
          <dt className="text-muted [overflow-wrap:anywhere]">{label(key)}</dt>
          <dd className="font-medium tabular-nums [overflow-wrap:anywhere]">{amount(key, value)}</dd>
        </div>
      ))}
    </dl>
  );
}

import { Alert } from "@resana/ui/alert";
import { useLocale, useTranslations } from "next-intl";
import { formatter } from "@/lib/format";
import type { Computed } from "@/lib/types";

/** What a calculator answered: the amount first, then how it came about and the table or article it rests on. */
export function Outcome({ type, result }: Computed) {
  const t = useTranslations("calculators");
  const f = formatter(useLocale());
  // results kept before this was recorded were not signed off either
  const { formulas_signed_off } = result as { formulas_signed_off?: boolean };
  let total: number;
  let rows: [string, number][];
  let source: string;
  if (type === "net_pay") {
    total = result.net_pay;
    rows = [
      [t("rowGross"), result.gross_salary],
      [t("rowInsurance"), -result.social_security_employee],
      [t("rowTax"), -result.tax_amount],
      [t("rowChildren"), result.child_allowance],
    ];
    source = t("fromTable", { year: f.digits(result.year), source: result.ruleset.source });
  } else if (type === "severance") {
    total = result.severance_amount;
    rows = [[t("rowBase"), result.base_monthly_salary]];
    source = result.citation;
  } else if (type === "scenario") {
    total = result.net_pay;
    rows = [
      [t("rowBefore"), result.before.net],
      [t("rowDifference"), result.difference],
      [t("rowNewGross"), result.after.pay],
      ...(result.after.overtime ? ([[t("rowOvertime"), result.after.overtime]] as [string, number][]) : []),
      ...(result.leaving
        ? ([
            [t("rowSeverance"), result.leaving.severance_amount],
            [t("rowEidi"), result.leaving.eidi_amount],
          ] as [string, number][])
        : []),
    ];
    source = f.list([...result.citations, t("fromTable", { year: f.digits(result.year), source: result.ruleset.source })]);
  } else {
    total = result.eidi_amount;
    rows = [
      [t("rowBase"), result.base_monthly_salary],
      [t("rowFullEidi"), result.annual_full_eidi],
      [t("rowCeiling"), result.legal_ceiling],
    ];
    source = `${result.citation} · ${t("fromTable", { year: f.digits(result.year), source: result.ruleset.source })}`;
  }
  return (
    <div className="grid min-w-0 gap-4">
      <p className="text-2xl font-bold tracking-normal proportional-nums [unicode-bidi:isolate] sm:text-3xl" data-total={total}>
        {f.money(total)}
      </p>
      <dl className="grid gap-2 border-t border-line pt-4 text-sm">
        {rows.map(([label, amount]) => (
          <div key={label} className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
            <dt className="text-muted">{label}</dt>
            <dd className="ms-auto font-medium tracking-normal proportional-nums [unicode-bidi:isolate]">{f.money(amount)}</dd>
          </div>
        ))}
        {"days_worked" in result ? (
          <div className="flex items-baseline justify-between gap-4">
            <dt className="text-muted">{t("rowDays")}</dt>
            <dd className="font-medium">{f.number(result.days_worked)}</dd>
          </div>
        ) : null}
      </dl>
      {type === "scenario" ? (
        <p className="text-sm">
          {t("from", { date: f.date(result.on) })}
          {result.leaving ? ` · ${t("worked", { n: f.number(result.leaving.days_worked) })}` : null}
        </p>
      ) : null}
      {type === "scenario" && result.older_table ? <Alert tone="warning">{t("olderTable", { year: f.digits(result.year) })}</Alert> : null}
      <p dir="auto" className="text-sm text-muted">
        {source}
      </p>
      {formulas_signed_off ? null : <p className="text-sm text-muted">{t("unsigned")}</p>}
    </div>
  );
}

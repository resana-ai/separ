import { Button } from "@resana/ui/button";
import { Banknote, Calculator, ChartNoAxesColumn, Save, ScanText, Wallet, X } from "lucide-react";
import { getLocale, getTranslations } from "next-intl/server";
import { call } from "@/lib/api/raw";
import { unwrap } from "@/lib/api/server";
import { formatter } from "@/lib/format";
import { clearTerms, saveTerms } from "@/lib/mutations";
import type { CaseDetail, ComparedOffer, FoundTerm, List } from "@/lib/types";
import { ActionButton, ActionForm, SubmitButton } from "./action-form";
import { AppLink } from "./app-link";
import { MarketPay } from "./market";
import { Outcome } from "./outcome";
import { Section } from "./parts";
import { TermsFields } from "./terms-fields";

/** The offer's numbers, what they are worth after deductions, and the calculations kept with the case. */
export async function Pay({ item }: { item: CaseDetail }) {
  const t = await getTranslations("terms");
  const market = await getTranslations("market");
  const calculators = await getTranslations("calculators");
  const f = formatter(await getLocale());
  const { terms, calculations } = item;
  const value = terms ? unwrap(await call<List<ComparedOffer>>("GET", `/v1/offers/compare?case_id=${item.id}`)).items[0]?.value : null;
  // only until the person saves: after that their own numbers count, not the file
  const found = terms || !item.documents.length ? [] : unwrap(await call<List<FoundTerm>>("GET", `/v1/cases/${item.id}/terms/found`)).items;
  const read = found.length ? Object.fromEntries(found.map((one) => [one.field, one.value])) : null;
  return (
    <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
      <Section icon={<Banknote />} title={t("title")} description={t("body")}>
        <ActionForm action={saveTerms} success={t("saved")} className="grid items-start gap-4 sm:grid-cols-2">
          <input type="hidden" name="id" value={item.id} />
          <TermsFields key={terms ? "saved" : "read"} terms={terms ?? read} />
          <div className="flex flex-wrap gap-2 sm:col-span-2">
            <SubmitButton><Save aria-hidden /> {(await getTranslations("common"))("save")}</SubmitButton>
            {terms ? (
              <ActionButton action={clearTerms} fields={{ id: item.id }} variant="ghost" confirm={{ title: t("clear"), description: t("clearBody"), label: t("clear"), tone: "danger" }}>
                <X aria-hidden /> {t("clear")}
              </ActionButton>
            ) : null}
          </div>
        </ActionForm>
      </Section>
      <div className="grid gap-5">
        {found.length ? (
          <Section icon={<ScanText />} title={t("foundTitle")} description={t("foundBody")}>
            <ul className="grid gap-3">
              {found.map((one) => (
                <li key={one.field} className="grid gap-1 border-t border-line pt-3 first:border-0 first:pt-0" data-found={one.field}>
                  <span className="flex flex-wrap justify-between gap-2 text-sm">
                    <span>{t(`found.${one.field}`)}</span>
                    <span className="font-medium">{one.field === "monthly_gross_irr" ? f.money(one.value) : f.number(one.value)}</span>
                  </span>
                  <blockquote lang="fa" dir="rtl" className="text-sm text-muted">
                    {one.quote}
                  </blockquote>
                </li>
              ))}
            </ul>
          </Section>
        ) : null}
        {value ? (
          <>
            <Section icon={<Wallet />} title={t("net")}>
              {value.net_monthly_irr === null ? (
                <p className="text-sm text-muted">{t("noTable")}</p>
              ) : (
                <div className="grid gap-2">
                  <p className="text-3xl font-bold" data-net={value.net_monthly_irr}>
                    {f.money(value.net_monthly_irr)}
                  </p>
                  {value.net_hourly_irr === null ? null : (
                    <p className="text-sm">
                      {t("hourly")}: {f.money(value.net_hourly_irr)}
                    </p>
                  )}
                  <p className="text-sm text-muted">{t("basis", { source: value.ruleset?.source ?? "" })}</p>
                </div>
              )}
            </Section>
            <Section icon={<ChartNoAxesColumn />} title={market("title")}>
              <MarketPay market={value.market} />
            </Section>
          </>
        ) : null}
        <Section icon={<Calculator />} title={t("calculations")} description={calculations.length ? undefined : t("noCalculations")}>
          {calculations.map((saved) => (
            <article key={saved.id} className="grid gap-3 border-t border-line pt-4 first:border-0 first:pt-0">
              <h3 className="text-sm font-medium">
                {calculators(saved.type)} · {f.date(saved.created_at)}
              </h3>
              <Outcome {...saved} />
            </article>
          ))}
          <Button asChild variant="outline" className="justify-self-start">
            <AppLink href="/calculators"><Calculator aria-hidden /> {t("calculate")}</AppLink>
          </Button>
        </Section>
      </div>
    </div>
  );
}

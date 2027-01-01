"use client";

import { signInHref } from "@/lib/sign-in-link";
import { Alert } from "@resana/ui/alert";
import { Button } from "@resana/ui/button";
import { Calculator as CalculatorIcon, Save } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useState } from "react";
import type { ActionResult } from "@/lib/action-result";
import { formatter } from "@/lib/format";
import { calculate, saveCalculation } from "@/lib/mutations";
import type { CalcType, Computed } from "@/lib/types";
import { ActionForm, SubmitButton } from "./action-form";
import { DateField, SelectField, TextField } from "./form-field";
import { Outcome } from "./outcome";
import { Section } from "./parts";
import { Signed } from "@/components/signs";

/** One calculator. The amount goes to the API in the request body, never into the address. */
export function Calculator({ type, signedIn, cases = [], today }: { type: CalcType; signedIn: boolean; cases?: { value: string; label: string }[]; today?: string }) {
  const t = useTranslations("calculators");
  const common = useTranslations("common");
  const reminders = useTranslations("reminders");
  const f = formatter(useLocale());
  const [done, setDone] = useState<{ computed: Computed; sent: Record<string, string> } | null>(null);
  // React clears a form after its action; what the person typed stays beside the result
  const typed = (name: string) => done?.sent[name];
  const run = async (form: FormData): Promise<ActionResult<Computed>> => {
    const result = await calculate(form);
    const sent: Record<string, string> = {};
    for (const [name, value] of form) if (typeof value === "string" && !name.startsWith("_")) sent[name] = value;
    setDone(result.ok && result.data ? { computed: result.data, sent } : null);
    return result;
  };
  return (
    <div className="grid items-start gap-5 lg:grid-cols-2">
      <Section icon={<CalculatorIcon />} title={t(type)} description={t(`${type}Body`)}>
        <ActionForm action={run} className="grid gap-4">
          <input type="hidden" name="type" value={type} />
          {type === "net_pay" ? (
            <>
              <TextField name="gross_salary" label={t("gross")} defaultValue={typed("gross_salary")} required inputMode="numeric" autoComplete="off" />
              <TextField name="children_count" label={t("children")} defaultValue={typed("children_count") ?? f.digits(0)} required inputMode="numeric" />
            </>
          ) : type === "scenario" ? (
            <div className="grid items-start gap-4 sm:grid-cols-2">
              <TextField name="monthly_pay" label={t("now")} defaultValue={typed("monthly_pay")} required inputMode="numeric" autoComplete="off" />
              <TextField name="weekly_hours" label={t("hoursNow")} defaultValue={typed("weekly_hours") ?? f.digits(44)} required inputMode="numeric" />
              <DateField name="on" label={t("on")} hint={t("onHint")} defaultValue={typed("on") ?? today ?? null} className="sm:col-span-2" />
              <TextField name="raise_percent" label={t("raise")} defaultValue={typed("raise_percent") ?? f.digits(0)} inputMode="decimal" />
              <TextField name="new_weekly_hours" label={t("hoursThen")} hint={t("hoursThenHint")} defaultValue={typed("new_weekly_hours")} inputMode="numeric" />
              <TextField name="overtime_hours" label={t("overtime")} defaultValue={typed("overtime_hours") ?? f.digits(0)} inputMode="numeric" />
              <TextField name="children_count" label={t("children")} defaultValue={typed("children_count") ?? f.digits(0)} inputMode="numeric" />
              <TextField name="scenario_base" field="base_salary" label={t("base")} hint={t("scenarioBaseHint")} defaultValue={typed("scenario_base")} inputMode="numeric" autoComplete="off" />
              <DateField name="started_on" label={t("startedOn")} hint={t("startedOnHint")} defaultValue={typed("started_on") || null} />
            </div>
          ) : (
            <>
              <TextField name="base_salary" label={t("base")} defaultValue={typed("base_salary")} required inputMode="numeric" autoComplete="off" />
              <TextField name="days_worked" label={t("days")} defaultValue={typed("days_worked")} hint={type === "eidi" ? t("daysYear") : undefined} required inputMode="numeric" />
            </>
          )}
          <SubmitButton className="justify-self-start"><CalculatorIcon aria-hidden /> {t("calculate")}</SubmitButton>
        </ActionForm>
      </Section>
      <div aria-live="polite">
        {done ? (
          <Section
            title={t("result")}
            actions={
              signedIn ? null : (
                <Button asChild variant="outline" size="sm">
                  <a href={signInHref(f.locale, `/calculators?type=${type}`)}>
                    <Signed>{t("signInToSave")}</Signed>
                  </a>
                </Button>
              )
            }
          >
            <Outcome {...done.computed} />
            <p className="text-sm text-muted">{t("estimate")}</p>
            {signedIn ? (
              <ActionForm action={saveCalculation} success={common("saved")} className="flex flex-wrap items-end gap-3 border-t border-line pt-4">
                {Object.entries(done.sent)
                  .filter(([name]) => name !== "case_id")
                  .map(([name, value]) => (
                    <input key={name} type="hidden" name={name} value={value} />
                  ))}
                {cases.length ? (
                  <SelectField name="case_id" label={t("addTo")} options={[{ value: "", label: reminders("noCase") }, ...cases]} className="min-w-48 flex-1" />
                ) : null}
                <SubmitButton variant="outline"><Save aria-hidden /> {common("save")}</SubmitButton>
              </ActionForm>
            ) : null}
          </Section>
        ) : (
          <Alert tone="info">{t("waiting")}</Alert>
        )}
      </div>
    </div>
  );
}

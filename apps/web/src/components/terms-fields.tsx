import { CheckboxField } from "@resana/ui/checkbox";
import { useLocale, useTranslations } from "next-intl";
import { formatter } from "@/lib/format";
import { BENEFITS, type Terms } from "@/lib/types";
import { DateField, SelectField, TextField } from "./form-field";

/** The fields of an offer's terms, for a case and for an offer that comes from another product. */
export function TermsFields({ terms }: { terms: Partial<Terms> | null }) {
  const t = useTranslations("terms");
  const f = formatter(useLocale());
  const shown = (n: number | null | undefined) => (n == null ? undefined : f.number(n));
  const toman = (irr: number | null | undefined) => (irr == null ? undefined : f.number(irr / 10));
  const amount = { inputMode: "decimal", autoComplete: "off" } as const;
  const whole = { inputMode: "numeric", autoComplete: "off" } as const;
  return (
    <>
      <TextField name="monthly_gross_irr" label={t("gross")} defaultValue={toman(terms?.monthly_gross_irr)} required {...amount} />
      <TextField name="yearly_extra_irr" label={t("extra")} defaultValue={toman(terms?.yearly_extra_irr)} {...amount} />
      <TextField name="job_title" label={t("job")} defaultValue={terms?.job_title ?? undefined} maxLength={120} />
      <TextField name="city" label={t("city")} defaultValue={terms?.city ?? undefined} maxLength={60} />
      <p className="-mt-2 text-sm text-muted sm:col-span-2">{t("jobHint")}</p>
      <TextField name="weekly_hours" label={t("hours")} defaultValue={shown(terms?.weekly_hours)} {...whole} />
      <TextField name="contract_months" label={t("months")} defaultValue={shown(terms?.contract_months)} {...whole} />
      <TextField name="probation_months" label={t("probation")} defaultValue={shown(terms?.probation_months)} {...whole} />
      <TextField name="leave_days" label={t("leave")} defaultValue={shown(terms?.leave_days)} {...whole} />
      <TextField name="remote_days" label={t("remote")} defaultValue={shown(terms?.remote_days)} {...whole} />
      <TextField name="children_count" label={t("children")} defaultValue={shown(terms?.children_count ?? 0)} {...whole} />
      <TextField name="notice_days" label={t("notice")} hint={t("noticeHint")} defaultValue={shown(terms?.notice_days)} {...whole} />
      <DateField name="starts_on" label={t("startsOn")} hint={t("startsOnHint")} defaultValue={terms?.starts_on ?? null} />
      <SelectField
        name="insured"
        label={t("insured")}
        defaultValue={terms?.insured == null ? "" : terms.insured ? "yes" : "no"}
        options={[
          { value: "", label: t("unknown") },
          { value: "yes", label: t("insuredYes") },
          { value: "no", label: t("insuredNo") },
        ]}
      />
      <fieldset className="sm:col-span-2">
        <legend className="mb-3 text-sm font-medium">{t("benefits")}</legend>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {BENEFITS.map((benefit) => (
            <CheckboxField key={benefit} name="benefits" value={benefit} defaultChecked={terms?.benefits?.includes(benefit)} label={t(`benefitNames.${benefit}`)} />
          ))}
          <CheckboxField name="no_benefits" defaultChecked={terms?.benefits?.length === 0} label={t("noBenefits")} />
        </div>
      </fieldset>
    </>
  );
}

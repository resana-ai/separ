import { signInHref } from "@/lib/sign-in-link";
import { Alert } from "@resana/ui/alert";
import { Badge } from "@resana/ui/badge";
import { Button } from "@resana/ui/button";
import { PageHeader } from "@resana/ui/page-header";
import { CalendarPlus, Info, LogIn } from "lucide-react";
import { getLocale, getTranslations } from "next-intl/server";
import { ActionForm, SubmitButton } from "@/components/action-form";
import { AppLink } from "@/components/app-link";
import { AreaField, DateField, SelectField } from "@/components/form-field";
import { Facts, Section } from "@/components/parts";
import { call } from "@/lib/api/raw";
import { unwrap } from "@/lib/api/server";
import { formatter } from "@/lib/format";
import { requestConsultation } from "@/lib/mutations";
import { pageLocale, recordId, type RecordProps, titled } from "@/lib/page";
import { getMe } from "@/lib/session";
import type { Case, Lawyer, List } from "@/lib/types";

export const generateMetadata = titled("lawyers");

/** Half-hour starts from 08:00 to 20:30. */
const TIMES = Array.from({ length: 26 }, (_, i) => `${String(8 + Math.floor(i / 2)).padStart(2, "0")}:${i % 2 ? "30" : "00"}`);

export default async function LawyerPage({ params }: RecordProps) {
  await pageLocale(params);
  const id = await recordId(params);
  const t = await getTranslations("lawyers");
  const common = await getTranslations("common");
  const f = formatter(await getLocale());
  const lawyer = unwrap(await call<Lawyer>("GET", `/v1/lawyers/${id}`, { anonymous: true }));
  const me = await getMe();
  const cases = me ? unwrap(await call<List<Case>>("GET", "/v1/cases", { query: { status: "open", limit: 200 } })).items : [];
  return (
    <>
      <PageHeader
        breadcrumbs={[{ label: t("title"), href: "/lawyers" }, { label: lawyer.fullName }]}
        renderLink={(crumb, children) => <AppLink href={crumb.href}>{children}</AppLink>}
        title={<bdi>{lawyer.fullName}</bdi>}
        description={lawyer.city}
        meta={<Badge tone="product">{t("verified", { date: f.date(lawyer.verifiedAt) })}</Badge>}
      />
      <div className="grid items-start gap-5 lg:grid-cols-2">
        <Section icon={<Info />} title={t("about")}>
          {lawyer.bio ? (
            <p dir="auto" className="whitespace-pre-line">
              {lawyer.bio}
            </p>
          ) : null}
          <Facts
            items={[
              [t("session"), f.money(Math.floor(lawyer.hourlyRate / 2))],
              [t("hour"), f.money(lawyer.hourlyRate)],
              [t("authority"), <bdi key="authority">{lawyer.licenseAuthority}</bdi>],
            ]}
          />
          <Alert tone="info">{t("noPayment")}</Alert>
        </Section>
        <Section icon={<CalendarPlus />} title={t("book")} description={t("bookBody")}>
          {me ? (
            <ActionForm action={requestConsultation} className="grid gap-4">
              <input type="hidden" name="lawyerId" value={lawyer.id} />
              <div className="grid gap-4 sm:grid-cols-2">
                <DateField name="date" label={t("date")} />
                <SelectField name="time" label={t("time")} hint={common("tehran")} defaultValue="10:00" options={TIMES.map((value) => ({ value, label: f.digits(value) }))} />
              </div>
              <AreaField name="notes" label={t("notes")} hint={t("notesHint")} maxLength={2000} rows={4} />
              <SelectField
                name="caseId"
                label={t("case")}
                hint={t("caseHint")}
                options={[{ value: "", label: t("noCase") }, ...cases.map((item) => ({ value: item.id, label: item.title }))]}
              />
              <SubmitButton className="justify-self-start"><CalendarPlus aria-hidden /> {t("request")}</SubmitButton>
            </ActionForm>
          ) : (
            <Button asChild className="justify-self-start">
              <a href={signInHref(f.locale, `/lawyers/${id}`)}><LogIn aria-hidden /> {common("signIn")}</a>
            </Button>
          )}
        </Section>
      </div>
    </>
  );
}

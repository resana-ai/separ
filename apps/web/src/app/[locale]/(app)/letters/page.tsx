import { Alert } from "@resana/ui/alert";
import { Card } from "@resana/ui/card";
import { CheckboxField } from "@resana/ui/checkbox";
import { EmptyState } from "@resana/ui/empty-state";
import { PageHeader } from "@resana/ui/page-header";
import { BadgeCheck, BookOpenText, DoorOpen, Files, Gavel, MailPlus, PenLine } from "lucide-react";
import { getLocale, getTranslations } from "next-intl/server";
import { ActionForm, SubmitButton } from "@/components/action-form";
import { AppLink } from "@/components/app-link";
import { AreaField, DateField, SelectField, TextField } from "@/components/form-field";
import { Pager, param } from "@/components/pager";
import { Section } from "@/components/parts";
import { PrivateHistory } from "@/components/private-history";
import { ProductFigure } from "@/components/product-figure";
import { ViewTabs } from "@/components/view-tabs";
import { call } from "@/lib/api/raw";
import { unwrap } from "@/lib/api/server";
import { BRAND_ID } from "@/lib/constants";
import { formatter } from "@/lib/format";
import { writeLetter } from "@/lib/mutations";
import { pageLocale, type PageProps, tehranDay, titled } from "@/lib/page";
import { getMe } from "@/lib/session";
import { type Letter, LETTER_KINDS, type LetterTemplates, type List, OBJECTION_SUBJECTS } from "@/lib/types";

export const generateMetadata = titled("letters");

const ICONS = { resignation: <DoorOpen aria-hidden />, certificate: <BadgeCheck aria-hidden />, objection: <Gavel aria-hidden /> };

export default async function LettersPage({ params, searchParams }: PageProps) {
  await pageLocale(params);
  const sp = await searchParams;
  const chosen = param(sp, "kind");
  const kind = LETTER_KINDS.find((value) => value === chosen) ?? "resignation";
  const t = await getTranslations("letters");
  const f = formatter(await getLocale());
  const [me, templates, letters] = await Promise.all([
    getMe(),
    call<LetterTemplates>("GET", "/v1/letters/templates", { anonymous: true }).then(unwrap),
    call<List<Letter>>("GET", "/v1/letters", { query: { cursor: param(sp, "cursor") } }).then(unwrap),
  ]);
  const basis = templates.items.find((item) => item.kind === kind);
  const line = { required: true, maxLength: 160, autoComplete: "off" } as const;
  return (
    <>
      <div className="workspace-intro">
        <PageHeader title={t("title")} description={t("description")} />
        <ProductFigure panel scene="letters" />
      </div>
      <ViewTabs
        label={t("title")}
        current={kind}
        items={LETTER_KINDS.map((value) => ({ value, icon: ICONS[value], label: t(`kinds.${value}`), href: value === "resignation" ? "/letters" : `/letters?kind=${value}` }))}
      />
      <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <Section icon={<MailPlus />} title={t(`kinds.${kind}`)} description={t("formBody")}>
          <ActionForm key={kind} action={writeLetter} className="grid items-start gap-4 sm:grid-cols-2">
            <input type="hidden" name="kind" value={kind} />
            <TextField name="full_name" label={t("fullName")} defaultValue={me?.name} {...line} />
            <TextField name="employer" label={t("employer")} {...line} />
            {kind === "objection" ? (
              <SelectField name="subject" label={t("subject")} options={OBJECTION_SUBJECTS.map((value) => ({ value, label: t(`subjects.${value}`) }))} />
            ) : (
              <TextField name="job_title" label={t("job")} {...line} />
            )}
            <DateField name="written_on" label={t("writtenOn")} defaultValue={tehranDay()} />
            {kind === "resignation" ? (
              <>
                <DateField name="last_day" label={t("lastDay")} />
                <TextField name="reason" label={t("reason")} maxLength={500} className="sm:col-span-2" />
              </>
            ) : null}
            {kind === "certificate" ? (
              <>
                <DateField name="started_on" label={t("startedOn")} />
                <DateField name="ended_on" label={t("endedOn")} hint={t("endedOnHint")} />
                <TextField name="purpose" label={t("purpose")} hint={t("purposeHint")} maxLength={160} className="sm:col-span-2" />
                <CheckboxField name="with_salary" label={t("withSalary")} className="sm:col-span-2" />
              </>
            ) : null}
            {kind === "objection" ? (
              <>
                <AreaField name="what_happened" label={t("what")} hint={t("whatHint")} rows={5} required minLength={10} maxLength={2000} className="sm:col-span-2" />
                <AreaField name="request" label={t("request")} rows={3} required minLength={10} maxLength={2000} className="sm:col-span-2" />
              </>
            ) : null}
            <SubmitButton className="justify-self-start"><PenLine aria-hidden /> {t("write")}</SubmitButton>
          </ActionForm>
        </Section>
        <div className="grid gap-5">
          {basis ? (
            <Section icon={<BookOpenText />} title={t("basis")}>
              <div lang="fa" dir="rtl" className="grid gap-1 text-sm">
                <h3 className="font-medium">{basis.citation}</h3>
                <p>{basis.note}</p>
              </div>
              {templates.signed_off ? null : <Alert tone="warning">{t("unsigned", { date: f.date(templates.written_on) })}</Alert>}
            </Section>
          ) : null}
          <Section icon={<Files />} title={t("mine")}>
            <PrivateHistory
              key={me?.id}
              label={f.locale === "fa" ? "جست‌وجو در همهٔ نامه‌ها" : "Search all letters"}
              hint={f.locale === "fa" ? "کارفرما، نوع یا متن نامه" : "Employer, kind or wording"}
              searchAction={searchLetters}
            >
              {letters.items.length ? (
                <LetterRows items={letters.items} />
              ) : (
                <Card>
                  <EmptyState art="document" product={BRAND_ID} locale={f.locale} title={t("empty")} description={t("emptyBody")} />
                </Card>
              )}
              <Pager path="/letters" params={{ kind: chosen, cursor: param(sp, "cursor") }} next={letters.next_cursor} />
            </PrivateHistory>
          </Section>
        </div>
      </div>
    </>
  );
}

type LetterSummary = Pick<Letter, "id" | "kind" | "created_at"> & { fields: Pick<Letter["fields"], "employer"> };

async function searchLetters(words: string, cursor: string | null) {
  "use server";
  if (typeof words !== "string" || words.length > 200 || (cursor !== null && typeof cursor !== "string")) return null;
  const { data } = await call<List<LetterSummary>>("POST", "/v1/letters/search", {
    personal: true,
    body: { q: words, cursor },
  });
  if (!data) return null;
  return {
    count: data.items.length,
    next: data.next_cursor,
    content: data.items.length ? <LetterRows items={data.items} /> : null,
  };
}

async function LetterRows({ items }: { items: LetterSummary[] }) {
  const t = await getTranslations("letters");
  const f = formatter(await getLocale());
  return (
    <ul className="grid gap-3">
      {items.map((letter) => (
        <li key={letter.id} className="border-t border-line pt-3 first:border-0 first:pt-0">
          <AppLink href={`/letters/${letter.id}`} className="grid gap-0.5 underline-offset-4 hover:underline">
            <span className="font-medium">{t(`kinds.${letter.kind}`)}</span>
            <span className="text-sm text-muted">
              <bdi>{letter.fields.employer}</bdi> · {f.date(letter.created_at)}
            </span>
          </AppLink>
        </li>
      ))}
    </ul>
  );
}

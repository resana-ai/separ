import { Button } from "@resana/ui/button";
import { Card } from "@resana/ui/card";
import { EmptyState } from "@resana/ui/empty-state";
import { BellPlus, BellRing, CalendarPlus, Check, FolderOpen, Lightbulb, Save, Trash2 } from "lucide-react";
import { getLocale, getTranslations } from "next-intl/server";
import { call } from "@/lib/api/raw";
import { unwrap } from "@/lib/api/server";
import { BRAND_ID } from "@/lib/constants";
import { type Formatter, formatter } from "@/lib/format";
import { addReminder, deleteReminder, markReminder, rescheduleReminder } from "@/lib/mutations";
import { type List, type Reminder, type SuggestedDate, TOPICS } from "@/lib/types";
import { ActionButton, ActionForm, SubmitButton } from "./action-form";
import { AppLink } from "./app-link";
import { DateField, SelectField, TextField } from "./form-field";
import { Section } from "./parts";
import { ReminderCase, type CaseChoice } from "./reminder-case";
import { PrivateHistory } from "./private-history";
import { Pager } from "./pager";
import { getMe } from "@/lib/session";
import { Signed } from "@/components/signs";

/** Dates of one case, or all of them with the news other products sent. */
export async function Dates({ caseId, offset = 0, week }: { caseId?: string; offset?: number; week?: number }) {
  const t = await getTranslations("reminders");
  const f = formatter(await getLocale());
  const [batch, cases, suggested, me] = await Promise.all([
    call<List<Reminder>>("GET", "/v1/reminders", { query: { case_id: caseId, offset, week } }).then((r) => unwrap(r).items),
    caseId ? null : call<List<CaseChoice>>("POST", "/v1/cases/options", { personal: true, body: {} }).then(unwrap),
    caseId ? call<List<SuggestedDate>>("GET", `/v1/cases/${caseId}/date-suggestions`).then((r) => unwrap(r).items) : [],
    getMe(),
  ]);
  const reminders = caseId ? batch : batch.slice(0, 100);
  const next = reminders.length < batch.length && offset < 100_000 ? String(offset + 100) : undefined;
  const fa = f.locale === "fa";
  return (
    <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,2fr)]">
      <section id="add-date" tabIndex={-1} aria-label={t("add")} className="min-w-0 scroll-mt-24">
        <Section icon={<CalendarPlus />} title={t("add")} description={t("addBody")}>
          <ActionForm action={addReminder} success={t("saved")} reset className="grid gap-4">
            {caseId ? <input type="hidden" name="case_id" value={caseId} /> : <input type="hidden" name="_openCase" value="1" />}
            <SelectField name="topic" label={t("topic")} options={TOPICS.map((value) => ({ value, label: t(`topics.${value}`) }))} />
            <DateField name="due_on" label={t("date")} />
            <SelectField name="days_before" label={t("before")} defaultValue="2" options={[0, 1, 2, 3, 7, 14].map((n) => ({ value: String(n), label: f.number(n) }))} />
            {cases && cases.items.length > 0 && <ReminderCase key={me?.id} first={cases} findAction={findCases} />}
            <TextField name="note" label={t("note")} hint={t("noteHint")} maxLength={300} />
            <SubmitButton className="justify-self-start"><Save aria-hidden /> {t("save")}</SubmitButton>
          </ActionForm>
        </Section>
      </section>
      <section id="dates-and-news" tabIndex={-1} aria-label={t("title")} className="grid min-w-0 scroll-mt-24 gap-4">
      {!caseId ? <nav aria-label={fa ? "هفتهٔ سررسید" : "Due week"} className="flex flex-wrap gap-2">
        {[undefined, -1, 0, 1, 2].map((value, i) => (
          <Button key={value ?? "all"} size="sm" variant={week === value ? "primary" : "outline"} asChild>
            <AppLink href={value === undefined ? "/reminders" : `/reminders?week=${value}`} aria-current={week === value ? "page" : undefined}>
              {(fa ? ["همهٔ تاریخ‌ها", "هفتهٔ قبل", "این هفته", "هفتهٔ بعد", "دو هفتهٔ دیگر"]
                : ["All dates", "Last week", "This week", "Next week", "In two weeks"])[i]}
            </AppLink>
          </Button>
        ))}
      </nav> : null}
      <PrivateHistory
        key={`${me?.id}-${caseId ?? "all"}-${week ?? "all"}`}
        label={caseId
          ? (fa ? "جست‌وجو در یادآورهای این پرونده" : "Search reminders for this case")
          : week !== undefined ? (fa ? "جست‌وجو در هفتهٔ انتخابی" : "Search the selected week")
          : (fa ? "جست‌وجو در همهٔ یادآورها" : "Search all reminders")}
        hint={fa ? "موضوع، تاریخ، یادداشت یا منبع" : "Topic, date, note or source"}
        searchAction={searchReminders.bind(null, caseId ?? null, week ?? null)}
      >
        <ReminderRows items={reminders} suggested={suggested} caseId={caseId} />
        {!caseId && <Pager path="/reminders" params={{ week: week?.toString(), cursor: offset ? String(offset) : undefined }} next={next} />}
      </PrivateHistory>
      </section>
    </div>
  );
}

async function findCases(words: string, cursor: string | null) {
  "use server";
  if (typeof words !== "string" || words.length > 200 || (cursor !== null && typeof cursor !== "string")) return null;
  const { data } = await call<List<CaseChoice>>("POST", "/v1/cases/options", {
    personal: true,
    body: { q: words.trim() || null, cursor },
  });
  return data ?? null;
}

async function searchReminders(caseId: string | null, week: number | null, words: string, cursor: string | null) {
  "use server";
  if (typeof words !== "string" || words.length > 200 || (cursor !== null && typeof cursor !== "string")) return null;
  const { data } = await call<List<Reminder>>("POST", "/v1/reminders/search", {
    personal: true,
    body: { q: words, cursor, case_id: caseId, week },
  });
  if (!data) return null;
  return {
    count: data.items.length,
    next: data.next_cursor,
    content: data.items.length ? <ReminderRows items={data.items} caseId={caseId ?? undefined} /> : null,
  };
}

async function ReminderRows({ items, caseId, suggested = [] }: { items: Reminder[]; caseId?: string; suggested?: SuggestedDate[] }) {
  const t = await getTranslations("reminders");
  const f = formatter(await getLocale());
  const news = items.filter((item) => item.kind !== "deadline");
  const dates = items.filter((item) => item.kind === "deadline");
  return (
    <div className="grid gap-5">
      {news.length ? (
        <Section icon={<BellRing />} title={t("news")}>
          <ul className="grid gap-4">
            {news.map((item) => (
              <News key={item.id} item={item} f={f} />
            ))}
          </ul>
        </Section>
      ) : null}
      {suggested.length ? (
        <Section icon={<Lightbulb />} title={t("suggested")} description={t("suggestedBody")}>
          <ul className="grid gap-4">
            {suggested.map((item) => (
              <li key={item.topic} className={ROW} data-suggested={item.topic}>
                <div className="grid gap-1">
                  <h3 className="font-medium">{t(`topics.${item.topic}`)}</h3>
                  <p className="text-sm">{f.date(item.due_on)}</p>
                </div>
                <ActionButton action={addReminder} fields={{ topic: item.topic, due_on: item.due_on, days_before: "7", case_id: caseId ?? "" }} success={t("saved")} variant="outline" size="sm">
                  <BellPlus aria-hidden /> {t("keep")}
                </ActionButton>
              </li>
            ))}
          </ul>
        </Section>
      ) : null}
      {dates.length ? (
        <Section
          title={t("dates")}
          actions={
            dates.some((item) => item.status === "open") ? (
              <Button asChild variant="outline" size="sm">
                <a href={`/api/open/reminders/calendar?lang=${f.locale}${caseId ? `&case_id=${caseId}` : ""}`}>
                  <CalendarPlus aria-hidden /> {t("calendarFile")}
                </a>
              </Button>
            ) : null
          }
        >
          <ul className="grid gap-4">
            {dates.map((item) => (
              <Deadline key={item.id} item={item} f={f} linked={!caseId} />
            ))}
          </ul>
        </Section>
      ) : news.length || suggested.length ? null : (
        <Card>
          <EmptyState art="calendar" product={BRAND_ID} locale={f.locale} title={t("empty")} description={t("emptyBody")} />
        </Card>
      )}
    </div>
  );
}

const ROW = "flex flex-wrap items-start justify-between gap-3 border-t border-line pt-4 first:border-0 first:pt-0";

async function News({ item, f }: { item: Reminder; f: Formatter }) {
  const t = await getTranslations("reminders");
  const kind = item.kind as "offer_stage" | "offer_accepted";
  const product = `products.${item.source}` as "products.core";
  return (
    <li className={ROW} data-news={item.kind}>
      <div className="grid min-w-0 gap-1">
        <h3 className="font-medium">{t(kind)}</h3>
        <p className="text-sm">{t(`${kind}Body`)}</p>
        {item.due_on ? <p className="text-sm">{t("startsOn", { date: f.date(item.due_on) })}</p> : null}
        {/* where it came from and when */}
        <p className="text-sm text-muted">{t("sourceAt", { product: t.has(product) ? t(product) : item.source, date: f.dateTime(item.occurred_at) })}</p>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        {item.case_id ? (
          <Button asChild variant="outline" size="sm">
            <AppLink href={`/cases/${item.case_id}`}><FolderOpen aria-hidden /> {t("openCase")}</AppLink>
          </Button>
        ) : item.status === "open" ? (
          <Button asChild size="sm">
            <AppLink href={`/cases?new=${kind === "offer_stage" ? "offer" : "contract"}&reminder=${item.id}`}>
              <Signed>{t("start")}</Signed>
            </AppLink>
          </Button>
        ) : null}
        <Mark item={item} />
      </div>
    </li>
  );
}

async function Deadline({ item, f, linked }: { item: Reminder; f: Formatter; linked: boolean }) {
  const t = await getTranslations("reminders");
  const letters = await getTranslations("letters");
  const fa = f.locale === "fa";
  const history = item.schedule_history ?? [];
  const left = item.days_left ?? 0;
  return (
    <li className={ROW} data-deadline={item.topic}>
      <div className="grid min-w-0 gap-1">
        <h3 className={item.status === "done" ? "font-medium text-muted line-through" : "font-medium"}>{t(`topics.${item.topic ?? "other"}`)}</h3>
        <p className="text-sm">
          {f.date(item.due_on)}
          {item.status === "open" ? ` · ${left < 0 ? t("past") : left === 0 ? t("today") : left === 1 ? t("tomorrow") : t("left", { n: f.number(left) })}` : null}
        </p>
        {item.note ? (
          <p dir="auto" className="text-sm">
            {item.note}
          </p>
        ) : null}
        <p className="text-sm text-muted">{t("notice", { date: f.date(item.remind_on) })}</p>
        {item.letters?.map(letter => (
          <AppLink key={letter.id} href={`/letters/${letter.id}`} className="py-1 text-sm underline underline-offset-4">
            {letters(`mailSubjects.${letter.kind}`)} · {f.date(letter.created_at)}
          </AppLink>
        ))}
        {history.length ? (
          <details className="text-sm">
            <summary className="cursor-pointer py-2">{fa ? "تاریخ‌های قبلی" : "Previous deadlines"}</summary>
            <ol className="grid gap-2 border-s border-line ps-3">
              {history.map((entry, i) => <li key={i}>
                {f.date(entry.due_on)} · {t("notice", { date: f.date(entry.remind_on) })}
                <time className="block text-xs text-muted" dateTime={entry.changed_at}>
                  {fa ? "زمان تغییر" : "Changed"} · {f.dateTime(entry.changed_at)}
                </time>
              </li>)}
            </ol>
          </details>
        ) : null}
      </div>
      <div className="flex flex-wrap items-center gap-2">
        {linked && item.case_id ? (
          <Button asChild variant="outline" size="sm">
            <AppLink href={`/cases/${item.case_id}`}><FolderOpen aria-hidden /> {t("openCase")}</AppLink>
          </Button>
        ) : null}
        <Mark item={item} />
      </div>
      {item.status === "open" && item.schedule_history ? (
        <details key={history.length} className="w-full min-w-0 text-sm">
          <summary className="cursor-pointer py-2 font-medium">{fa ? "تغییر تاریخ و یادآوری" : "Reschedule deadline"}</summary>
          <ActionForm action={rescheduleReminder} success={t("saved")} className="grid gap-3 rounded-xl border border-line p-4">
            <input type="hidden" name="id" value={item.id} />
            <input type="hidden" name="revision" value={history.length} />
            <DateField name="due_on" label={t("date")} defaultValue={item.due_on} />
            <SelectField name="days_before" label={t("before")}
              defaultValue={String(item.due_on && item.remind_on ? (Date.parse(item.due_on) - Date.parse(item.remind_on)) / 86400000 : 2)}
              options={Array.from({ length: 61 }, (_, n) => ({ value: String(n), label: f.number(n) }))} />
            <label className="flex items-start gap-2">
              <input name="approve" type="checkbox" required className="mt-1 size-4 shrink-0 accent-fg" />
              {fa ? "فقط یادآوری جدید را بفرست. تاریخ قبلی در سابقه بماند." : "Send only the new reminder and keep the previous deadline in history."}
            </label>
            <SubmitButton className="justify-self-start"><Check aria-hidden />{fa ? "تأیید تاریخ جدید" : "Approve new date"}</SubmitButton>
          </ActionForm>
        </details>
      ) : null}
    </li>
  );
}

async function Mark({ item }: { item: Reminder }) {
  const t = await getTranslations("reminders");
  return (
    <>
      {item.kind === "deadline" || !item.case_id ? (
        <ActionButton action={markReminder} fields={{ id: item.id, status: item.status === "open" ? "done" : "open" }} variant="ghost" size="sm">
          <Check aria-hidden /> {t(item.status === "open" ? "done" : "reopen")}
        </ActionButton>
      ) : null}
      <ActionButton
        action={deleteReminder}
        fields={{ id: item.id }}
        variant="ghost"
        size="sm"
        aria-label={t("delete")}
        className="max-sm:size-10 max-sm:p-0"
        confirm={{ title: t("deleteTitle"), description: t("deleteBody"), label: t("delete"), tone: "danger" }}
      >
        <Trash2 aria-hidden /> <span className="max-sm:sr-only">{t("delete")}</span>
      </ActionButton>
    </>
  );
}

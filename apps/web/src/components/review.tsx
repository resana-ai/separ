import { Alert } from "@resana/ui/alert";
import { Badge } from "@resana/ui/badge";
import { SectionTitle } from "@resana/ui/section-title";
import { CircleCheck, FileQuestionMark, Save, Scale, Undo2 } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { clauseText, formatter } from "@/lib/format";
import { giveOpinion, markFlag } from "@/lib/mutations";
import { type Flag, type Review, VERDICTS } from "@/lib/types";
import { ActionButton, ActionForm, SubmitButton } from "./action-form";
import { AreaField, SelectField } from "./form-field";
import { Section } from "./parts";
import { Status } from "./status";

const CHOICES = ["open", "resolved", "accepted_risk"] as const;

function Finding({ flag, reviewId, editable, shareId }: { flag: Flag; reviewId: string; editable: boolean; shareId?: string }) {
  const t = useTranslations("review");
  const f = formatter(useLocale());
  const [mine] = shareId ? flag.opinions : [];
  return (
    <li className="grid gap-3 rounded-card border border-line bg-surface p-5" data-flag={flag.rule_id}>
      {/* the finding is Persian, so its whole upper part reads from the right in either language */}
      <div dir="rtl" className="flex flex-wrap items-center justify-between gap-2">
        <h3 lang="fa" className="font-semibold">
          {flag.title}
        </h3>
        <div className="flex flex-wrap gap-2">
          <Status value={flag.severity} />
          {flag.user_status !== "open" ? <Badge>{t(`choices.${flag.user_status}`)}</Badge> : null}
        </div>
      </div>
      <div lang="fa" dir="rtl" className="grid gap-3 text-sm">
        {flag.clause_quote ? (
          <blockquote className="border-s-2 border-line-strong ps-3 text-muted">
            <span className="block font-medium text-fg">{flag.clause_label}</span>
            {clauseText(flag.clause_label ?? "", flag.clause_quote)}
          </blockquote>
        ) : null}
        <p>{flag.explanation}</p>
        <p>{flag.recommendation}</p>
        <p className="text-muted">{flag.citation}</p>
      </div>
      {shareId ? null : flag.opinions.length ? (
        <ul className="grid gap-3 border-t border-line pt-3 text-sm" aria-label={t("opinions")}>
          {flag.opinions.map((opinion) => (
            <li key={opinion.lawyer_id} className="grid gap-1" data-opinion={opinion.verdict}>
              <p className="flex flex-wrap items-center gap-2">
                <Scale aria-hidden className="size-4 text-muted" />
                <bdi className="font-medium">{opinion.lawyer_name ?? t("formerLawyer")}</bdi>
                <Badge>{t(`verdicts.${opinion.verdict}`)}</Badge>
                <span className="text-muted">{f.date(opinion.at)}</span>
              </p>
              {opinion.note ? <p dir="auto">{opinion.note}</p> : null}
            </li>
          ))}
        </ul>
      ) : null}
      {shareId ? (
        <ActionForm action={giveOpinion} success={t("opinionSaved")} className="grid items-start gap-3 border-t border-line pt-4 sm:grid-cols-[minmax(0,1fr)_minmax(0,2fr)]">
          <input type="hidden" name="share_id" value={shareId} />
          <input type="hidden" name="flag_id" value={flag.id} />
          <SelectField name="verdict" label={t("yourOpinion")} defaultValue={mine?.verdict ?? "agree"} options={VERDICTS.map((value) => ({ value, label: t(`verdicts.${value}`) }))} />
          <AreaField name="note" label={t("opinionNote")} defaultValue={mine?.note ?? undefined} rows={2} maxLength={1500} />
          <div className="flex flex-wrap gap-2 sm:col-span-2">
            <SubmitButton size="sm"><Save aria-hidden /> {t("saveOpinion")}</SubmitButton>
            {mine ? (
              <ActionButton action={giveOpinion} fields={{ share_id: shareId, flag_id: flag.id }} variant="ghost" size="sm">
                <Undo2 aria-hidden /> {t("withdrawOpinion")}
              </ActionButton>
            ) : null}
          </div>
        </ActionForm>
      ) : null}
      {editable ? (
        <div role="group" aria-label={t("mark")} className="flex flex-wrap gap-2 border-t border-line pt-3">
          {CHOICES.map((choice) => (
            <ActionButton
              key={choice}
              action={markFlag}
              fields={{ review_id: reviewId, flag_id: flag.id, user_status: choice }}
              variant={flag.user_status === choice ? "secondary" : "ghost"}
              size="sm"
              aria-pressed={flag.user_status === choice}
            >
              {t(`choices.${choice}`)}
            </ActionButton>
          ))}
        </div>
      ) : null}
    </li>
  );
}

/** A finished review. Its texts are Persian, like the contract and the law they speak about. A lawyer who has the
 * case through `shareId` can give an opinion on each finding. */
export function ReviewResult({ review, editable = false, shareId }: { review: Review; editable?: boolean; shareId?: string }) {
  const t = useTranslations("review");
  const f = formatter(useLocale());
  const s = review.summary;
  if (!s) return null;
  const counts = [
    ["conflicts", s.conflicts],
    ["high_risk", s.high_risk],
    ["ambiguous", s.ambiguous],
    ["info", s.info],
    ["missing", s.missing],
  ] as const;
  return (
    <div className="grid gap-5">
      <Alert tone={review.rules_signed_off ? "info" : "warning"} title={review.rules_signed_off ? undefined : t("unsignedTitle")}>
        {review.rules_signed_off ? t("notAdvice") : t("unsignedBody", { date: f.date(review.rules_written_on) })}
      </Alert>
      {review.coverage === "not_covered" ? <Alert tone="warning">{t("notCovered")}</Alert> : null}
      {review.coverage === "unknown" ? <Alert tone="info">{t("unknownCoverage")}</Alert> : null}
      {review.unreadable_pages.length ? (
        <Alert tone="warning">{t("unreadable", { pages: f.list(review.unreadable_pages.map((page) => f.number(page))) })}</Alert>
      ) : null}
      <dl className="grid grid-cols-2 gap-px overflow-hidden rounded-card border border-line bg-line sm:grid-cols-5">
        {counts.map(([key, value]) => (
          <div key={key} className="bg-surface p-4 last:max-sm:col-span-2">
            <dt className="text-sm text-muted">{t(`counts.${key}`)}</dt>
            <dd className="mt-1 text-2xl font-bold tabular-nums">{f.number(value)}</dd>
          </div>
        ))}
      </dl>
      {review.flags.length ? (
        <section aria-labelledby="findings" className="grid gap-3">
          <SectionTitle id="findings" className="font-semibold">
            {t("findings")}
          </SectionTitle>
          <ul className="grid gap-3">
            {review.flags.map((flag) => (
              <Finding key={flag.id} flag={flag} reviewId={review.id} editable={editable} shareId={shareId} />
            ))}
          </ul>
        </section>
      ) : (
        <Section icon={<CircleCheck />} title={t("clean")} description={t("cleanBody")} />
      )}
      {review.missing_items.length ? (
        <Section icon={<FileQuestionMark />} title={t("missing")} description={t("missingBody")}>
          <ul lang="fa" dir="rtl" className="grid gap-4 text-sm">
            {review.missing_items.map((item) => (
              <li key={item.item_code} className="grid gap-1 border-t border-line pt-4 first:border-0 first:pt-0">
                <h3 className="font-medium">{item.title}</h3>
                <p>{item.description}</p>
                <p className="text-muted">{item.citation}</p>
              </li>
            ))}
          </ul>
        </Section>
      ) : null}
    </div>
  );
}

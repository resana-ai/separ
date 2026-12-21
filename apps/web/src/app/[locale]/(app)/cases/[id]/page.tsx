import { Alert } from "@resana/ui/alert";
import { Badge } from "@resana/ui/badge";
import { Button } from "@resana/ui/button";
import { Card } from "@resana/ui/card";
import { CheckboxField } from "@resana/ui/checkbox";
import { CopyButton } from "@resana/ui/copy-button";
import { EmptyState } from "@resana/ui/empty-state";
import { PageHeader } from "@resana/ui/page-header";
import { Archive, Ban, Banknote, CalendarClock, Download, FileSearch, FileText, Files, Info, ListOrdered, LoaderCircle, MessageSquareText, MessagesSquare, PenLine, RefreshCw, Save, Search, Share2, Trash2, Upload as UploadIcon, UsersRound } from "lucide-react";
import { getLocale, getTranslations } from "next-intl/server";
import { ActionButton, ActionForm, SubmitButton } from "@/components/action-form";
import { Advice } from "@/components/advice";
import { AppLink } from "@/components/app-link";
import { ContractChanges } from "@/components/changes";
import { ClauseList } from "@/components/clause-list";
import { Dates } from "@/components/dates";
import { AreaField, DateField, SelectField } from "@/components/form-field";
import { Refresh } from "@/components/live";
import { NegotiationDesk } from "@/components/negotiation";
import { param } from "@/components/pager";
import { Facts, Section } from "@/components/parts";
import { Pay } from "@/components/pay";
import { ProductFigure } from "@/components/product-figure";
import { RefineHere } from "@/components/refine-here";
import { ReviewResult } from "@/components/review";
import { Status } from "@/components/status";
import { ContractUpload } from "@/components/upload";
import { UsageLine } from "@/components/usage";
import { ViewTabs } from "@/components/view-tabs";
import { call } from "@/lib/api/raw";
import { optional, unwrap } from "@/lib/api/server";
import { BRAND_ID } from "@/lib/constants";
import { type Formatter, formatter } from "@/lib/format";
import { deleteCase, deleteDraft, draftMessage, endShare, reviewAgain, saveDraft, setCaseStatus, shareCase } from "@/lib/mutations";
import { pageLocale, recordId, type RecordProps, titled } from "@/lib/page";
import type { CaseDetail, Consultation, Draft, List, Neighbours, Review, Share, Usage } from "@/lib/types";
import { Signed } from "@/components/signs";

export const generateMetadata = titled("cases");

const VIEWS = ["review", "clauses", "pay", "negotiate", "dates", "documents", "share"] as const;
const SCOPES = ["summary", "selected", "full"] as const;

const ICONS = { review: <FileSearch aria-hidden />, clauses: <ListOrdered aria-hidden />, pay: <Banknote aria-hidden />, negotiate: <MessagesSquare aria-hidden />, dates: <CalendarClock aria-hidden />, documents: <Files aria-hidden />, share: <Share2 aria-hidden /> };

export default async function CasePage({ params, searchParams }: RecordProps) {
  await pageLocale(params);
  const id = await recordId(params);
  const chosen = param(await searchParams, "view");
  const view = VIEWS.find((value) => value === chosen) ?? "review";
  const t = await getTranslations("case");
  const cases = await getTranslations("cases");
  const products = await getTranslations("reminders.products");
  const f = formatter(await getLocale());
  const item = unwrap(await call<CaseDetail>("GET", `/v1/cases/${id}`));
  const archived = item.status === "archived";
  const header = (
    <PageHeader
      breadcrumbs={[{ label: cases("title"), href: "/cases" }, { label: item.title }]}
      renderLink={(crumb, children) => <AppLink href={crumb.href}>{children}</AppLink>}
      title={<bdi>{item.title}</bdi>}
      description={`${cases(`kinds.${item.kind}`)} · ${cases(`employments.${item.employment_type}`)}`}
      meta={
        archived || item.source !== "direct" ? (
          <>
            {archived ? <Badge>{cases("archived")}</Badge> : null}
            {item.source !== "direct" ? <Badge>{t("from", { product: products.has(item.source) ? products(item.source as "core") : item.source })}</Badge> : null}
          </>
        ) : null
      }
      actions={
        <>
          {item.terms || item.calculations.length || item.documents.some((document) => document.status === "parsed") ? (
            <Button asChild variant="outline">
              <a href={`/api/open/cases/${id}/report`}>
                <Download aria-hidden /> {t("report")}
              </a>
            </Button>
          ) : null}
          <ActionButton action={setCaseStatus} fields={{ id, status: archived ? "open" : "archived" }} variant="outline">
            <Archive aria-hidden /> {t(archived ? "restore" : "archive")}
          </ActionButton>
          <ActionButton
            action={deleteCase}
            fields={{ id }}
            variant="ghost"
            confirm={{ title: t("deleteTitle"), description: t("deleteBody"), label: t("delete"), tone: "danger" }}
          >
            <Trash2 aria-hidden /> {t("delete")}
          </ActionButton>
        </>
      }
    />
  );
  return (
    <>
      {/* the picture helps while there is nothing to read yet; afterwards the result comes first */}
      {item.documents.length ? (
        header
      ) : (
        <div className="workspace-intro">
          {header}
          <ProductFigure panel scene="review" />
        </div>
      )}
      <ViewTabs
        label={item.title}
        current={view}
        items={VIEWS.map((value) => ({ value, icon: ICONS[value], label: t(`views.${value}`), href: value === "review" ? `/cases/${id}` : `/cases/${id}?view=${value}` }))}
      />
      {view === "review" ? <Advice caseId={id} /> : null}
      {view === "review" ? (
        <ReviewView item={item} f={f} />
      ) : view === "clauses" ? (
        <ClauseList id={id} />
      ) : view === "pay" ? (
        <Pay item={item} />
      ) : view === "negotiate" ? (
        <NegotiationDesk id={id} />
      ) : view === "dates" ? (
        <Dates caseId={id} />
      ) : view === "documents" ? (
        <div className="grid gap-5">
          <Documents item={item} f={f} />
          {item.documents.length > 1 ? <ContractChanges id={id} query={await searchParams} /> : null}
        </div>
      ) : (
        <Sharing item={item} f={f} />
      )}
    </>
  );
}

async function Upload({ item }: { item: CaseDetail }) {
  const t = await getTranslations("case");
  const usage = unwrap(await call<Usage>("GET", "/v1/usage")).reviews_per_month;
  const full = usage.limit !== null && usage.used >= usage.limit;
  return (
    <Section icon={<UploadIcon />} title={t(item.documents.length ? "newVersion" : "upload")} description={t("uploadBody")}>
      {full ? null : <ContractUpload caseId={item.id} />}
      <UsageLine {...usage} kind="reviews" />
    </Section>
  );
}

async function ReviewView({ item, f }: { item: CaseDetail; f: Formatter }) {
  const t = await getTranslations("case");
  if (!item.documents.length) return <Upload item={item} />;
  const review = optional(await call<Review>("GET", `/v1/cases/${item.id}/review`));
  const again = (
    <ActionButton action={reviewAgain} fields={{ id: item.id }} variant="outline" confirm={{ title: t("again"), description: t("againBody"), label: t("again") }}>
      <RefreshCw aria-hidden /> {t("again")}
    </ActionButton>
  );
  if (!review) return <Section icon={<FileSearch />} title={t("noReview")}>{again}</Section>;
  if (review.status === "queued" || review.status === "running") {
    return (
      <Section icon={<LoaderCircle />} title={t("working")} description={t("workingBody")} actions={<Status value={review.status} />}>
        <Refresh />
      </Section>
    );
  }
  if (review.status === "failed") {
    const reason = `failures.${(review.error_code ?? "").replaceAll("-", "_")}` as "failures.other";
    return (
      <Alert tone="danger" title={t("failed")} action={again}>
        {t(t.has(reason) ? reason : "failures.other")}
      </Alert>
    );
  }
  const [drafts, neighbours] = await Promise.all([
    call<List<Draft>>("GET", `/v1/reviews/${review.id}/negotiation-drafts`).then((r) => unwrap(r).items),
    call<Neighbours>("GET", "/v1/neighbours", { anonymous: true }).then(unwrap),
  ]);
  const open =
    review.missing_items.length > 0 ||
    review.flags.some((flag) => flag.user_status === "open" && (flag.severity === "conflict" || flag.severity === "high_risk"));
  return (
    <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
      <ReviewResult review={review} editable />
      <aside className="grid gap-5">
        <Section icon={<MessageSquareText />} title={t("message")} description={t(open ? "messageBody" : "messageNone")}>
          {open ? (
            <ActionForm action={draftMessage}>
              <input type="hidden" name="review_id" value={review.id} />
              <SubmitButton><PenLine aria-hidden /> {t("write")}</SubmitButton>
            </ActionForm>
          ) : null}
          {drafts.map((draft) => (
            <article key={draft.id} className="grid gap-3 border-t border-line pt-4" data-draft>
              <p className="text-sm text-muted">{f.dateTime(draft.created_at)}</p>
              <ActionForm key={draft.text} action={saveDraft} success={t("draftSaved")} className="grid gap-3">
                <input type="hidden" name="id" value={draft.id} />
                <AreaField name="text" label={t("draftText")} defaultValue={draft.text} rows={9} required maxLength={8000} lang="fa" dir="rtl" />
                <RefineHere target="text" surface="case.negotiation-draft" field="Questions and requests about a contract, to the employer" />
                <SubmitButton size="sm" variant="outline" className="justify-self-start">
                  <Save aria-hidden /> {t("saveDraft")}
                </SubmitButton>
              </ActionForm>
              <div className="flex flex-wrap gap-2">
                <CopyButton text={draft.text} size="sm" />
                <ActionButton
                  action={deleteDraft}
                  fields={{ id: draft.id }}
                  variant="ghost"
                  size="sm"
                  confirm={{ title: t("deleteDraft"), description: t("deleteDraftBody"), label: t("delete"), tone: "danger" }}
                >
                  <Trash2 aria-hidden /> {t("delete")}
                </ActionButton>
              </div>
            </article>
          ))}
        </Section>
        {neighbours.tajrobe ? (
          <Section icon={<UsersRound />} title={t("practise")} description={t("practiseBody")}>
            <Button asChild variant="outline" className="justify-self-start">
              <a href={`${neighbours.tajrobe}/${f.locale === "en" ? "en/" : ""}mentors?skill=${encodeURIComponent("مذاکره")}`}>
                <Signed>{t("mentors")}</Signed>
              </a>
            </Button>
          </Section>
        ) : null}
        <Section icon={<Info />} title={t("about")} description={t("method")}>
          <Facts
            items={[
              [t("reviewed"), f.dateTime(review.completed_at)],
              [t("rules"), <bdi key="rules">{review.rule_pack_version}</bdi>],
              [t("rulesDate"), f.date(review.rules_written_on)],
              [t("rulesState"), t(review.rules_signed_off ? "rulesSigned" : "rulesUnsigned")],
            ]}
          />
          <div>{again}</div>
        </Section>
      </aside>
    </div>
  );
}

async function Documents({ item, f }: { item: CaseDetail; f: Formatter }) {
  const t = await getTranslations("case");
  return (
    <div className="grid items-start gap-5 lg:grid-cols-2">
      <Upload item={item} />
      {item.documents.length ? (
        <Section icon={<Files />} title={t("views.documents")}>
          <ul className="grid gap-3">
            {item.documents.map((document) => (
              <li key={document.id} className="flex flex-wrap items-center gap-3 border-t border-line pt-3 first:border-0 first:pt-0">
                <FileText aria-hidden className="size-5 text-muted" />
                <span className="grid min-w-0 flex-1 gap-0.5">
                  <bdi className="truncate font-medium">{document.name}</bdi>
                  <span className="text-sm text-muted">{t("version", { n: f.number(document.version), date: f.date(document.created_at) })}</span>
                </span>
                {document.status === "failed" ? <Status value="failed" /> : null}
                <Button asChild variant="ghost" size="sm">
                  {/* the route handler checks the person and sends them to a short-lived address */}
                  <a href={`/api/open/cases/${item.id}/documents/${document.id}?download`}>
                    <Download aria-hidden /> {t("download")}
                  </a>
                </Button>
              </li>
            ))}
          </ul>
        </Section>
      ) : null}
    </div>
  );
}

async function Sharing({ item, f }: { item: CaseDetail; f: Formatter }) {
  const t = await getTranslations("share");
  const [shares, consultations] = await Promise.all([
    call<List<Share>>("GET", `/v1/cases/${item.id}/shares`).then(unwrap),
    call<List<Consultation>>("GET", "/v1/consultations").then(unwrap),
  ]);
  const lawyers = [...new Map(consultations.items.filter((c) => c.status === "confirmed").map((c) => [c.lawyerId, c.lawyerName]))];
  return (
    <div className="grid items-start gap-5 lg:grid-cols-2">
      {lawyers.length ? (
        <Section icon={<Share2 />} title={t("title")} description={t("body")}>
          <ActionForm action={shareCase} success={t("done")} className="grid gap-4">
            <input type="hidden" name="id" value={item.id} />
            <SelectField name="lawyer_id" label={t("lawyer")} options={lawyers.map(([value, label]) => ({ value, label }))} />
            <SelectField name="scope" label={t("scope")} options={SCOPES.map((value) => ({ value, label: t(`scopes.${value}`) }))} />
            {item.documents.length ? (
              <fieldset className="grid gap-2">
                <legend className="mb-2 text-sm font-medium">{t("choose")}</legend>
                {item.documents.map((document) => (
                  <CheckboxField key={document.id} name="document_ids" value={document.id} label={<bdi>{document.name}</bdi>} />
                ))}
              </fieldset>
            ) : null}
            <CheckboxField name="allow_download" label={t("allowDownload")} />
            <DateField name="until" label={t("until")} hint={t("untilHint")} />
            <SubmitButton className="justify-self-start"><Share2 aria-hidden /> {t("submit")}</SubmitButton>
          </ActionForm>
        </Section>
      ) : (
        <Card>
          <EmptyState
            art="people"
            product={BRAND_ID}
            locale={f.locale}
            title={t("none")}
            description={t("noneBody")}
            actions={
              <Button asChild>
                <AppLink href="/lawyers"><Search aria-hidden /> {t("find")}</AppLink>
              </Button>
            }
          />
        </Card>
      )}
      {shares.items.length ? (
        <div className="grid gap-4">
          {shares.items.map((share) => (
            <Section
              key={share.id}
              title={<bdi>{share.lawyer_name}</bdi>}
              description={t("ends", { date: f.dateTime(share.expires_at) })}
              actions={<Status value={share.status} />}
            >
              <Facts
                items={[
                  [t("scope"), t(`scopes.${share.scope}`)],
                  [t("allowDownload"), t(share.allow_download ? "yes" : "no")],
                ]}
              />
              {share.accesses.length ? (
                <ul className="grid gap-1 text-sm text-muted" aria-label={t("log")}>
                  {share.accesses.map((access, index) => (
                    <li key={index}>
                      {t(`actions.${access.action}`)} · {f.dateTime(access.at)}
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-sm text-muted">{t("notOpened")}</p>
              )}
              {share.status === "active" ? (
                <ActionButton
                  action={endShare}
                  fields={{ id: share.id }}
                  variant="outline"
                  className="justify-self-start"
                  confirm={{ title: t("end"), description: t("endBody"), label: t("end"), tone: "danger" }}
                >
                  <Ban aria-hidden /> {t("end")}
                </ActionButton>
              ) : null}
            </Section>
          ))}
        </div>
      ) : null}
    </div>
  );
}

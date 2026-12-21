import { Alert } from "@resana/ui/alert";
import { Button } from "@resana/ui/button";
import { PageHeader } from "@resana/ui/page-header";
import { Download, ShieldCheck } from "lucide-react";
import { getLocale, getTranslations } from "next-intl/server";
import type { ReactNode } from "react";
import { ActionButton } from "@/components/action-form";
import { AppLink } from "@/components/app-link";
import { param } from "@/components/pager";
import { Section } from "@/components/parts";
import { ReviewResult } from "@/components/review";
import { ViewTabs } from "@/components/view-tabs";
import { call } from "@/lib/api/raw";
import { unwrap } from "@/lib/api/server";
import { clauseText, formatter } from "@/lib/format";
import { declareNoConflict } from "@/lib/mutations";
import { pageLocale, recordId, type RecordProps, titled } from "@/lib/page";
import type { SharedCaseDetail, SharedDocument } from "@/lib/types";

export const generateMetadata = titled("shared");

/** A case somebody shared with this lawyer. Every opening is recorded for its owner. */
export default async function SharedCasePage({ params, searchParams }: RecordProps) {
  await pageLocale(params);
  const id = await recordId(params);
  const chosen = param(await searchParams, "document");
  const t = await getTranslations("shared");
  const desk = await getTranslations("desk");
  const cases = await getTranslations("cases");
  const f = formatter(await getLocale());
  const result = await call<SharedCaseDetail>("GET", `/v1/shared-cases/${id}`);
  const crumbs = {
    breadcrumbs: [{ label: desk("shared"), href: "/desk?view=shared" }, { label: t("title") }],
    renderLink: (crumb: { href: string }, children: ReactNode) => <AppLink href={crumb.href}>{children}</AppLink>,
  };
  if (result.response.status === 428) {
    return (
      <>
        <PageHeader {...crumbs} title={t("title")} />
        <Section icon={<ShieldCheck />} title={t("declare")} description={t("declareBody")}>
          <ActionButton action={declareNoConflict} fields={{ id }} className="justify-self-start">
            <ShieldCheck aria-hidden /> {t("declareButton")}
          </ActionButton>
        </Section>
      </>
    );
  }
  if (result.response.status === 403) {
    return (
      <>
        <PageHeader {...crumbs} title={t("title")} />
        <Alert tone="info">{t("ended")}</Alert>
      </>
    );
  }
  const item = unwrap(result);
  const current = item.documents.find((document) => document.id === chosen);
  const document = current ? unwrap(await call<SharedDocument>("GET", `/v1/shared-cases/${id}/documents/${current.id}`)) : null;
  const [review] = item.reviews;
  return (
    <>
      <PageHeader
        {...crumbs}
        title={item.title ? <bdi>{item.title}</bdi> : t("title")}
        description={`${cases(`kinds.${item.kind}`)} · ${t("until", { date: f.dateTime(item.expires_at) })}`}
      />
      {item.documents.length ? (
        <ViewTabs
          label={t("title")}
          current={current?.id ?? ""}
          items={[
            { value: "", label: t("review"), href: `/desk/shared/${id}` },
            ...item.documents.map((d) => ({ value: d.id, label: t("document", { n: f.number(d.version) }), href: `/desk/shared/${id}?document=${d.id}` })),
          ]}
        />
      ) : null}
      {document ? (
        <Section
          title={t("text")}
          actions={
            document.download_url ? (
              <Button asChild variant="outline" size="sm">
                <a href={document.download_url}>
                  <Download aria-hidden /> {t("download")}
                </a>
              </Button>
            ) : null
          }
        >
          {document.clauses.length ? (
            <ol lang="fa" dir="rtl" className="grid gap-4">
              {document.clauses.map((clause, index) => (
                <li key={index}>
                  <h3 className="font-medium">{clause.label}</h3>
                  <p className="mt-1 whitespace-pre-line text-sm">{clauseText(clause.label, clause.text)}</p>
                </li>
              ))}
            </ol>
          ) : (
            <p className="text-sm text-muted">{t("noText")}</p>
          )}
        </Section>
      ) : review?.status === "completed" ? (
        <ReviewResult review={review} shareId={id} />
      ) : (
        <Alert tone="info">{t("noReview")}</Alert>
      )}
    </>
  );
}

import { Card } from "@resana/ui/card";
import { EmptyState } from "@resana/ui/empty-state";
import { BookOpenText, ListOrdered } from "lucide-react";
import { getLocale, getTranslations } from "next-intl/server";
import { call } from "@/lib/api/raw";
import { optional } from "@/lib/api/server";
import { BRAND_ID } from "@/lib/constants";
import { clauseText, formatter } from "@/lib/format";
import type { Clauses } from "@/lib/types";
import { Section } from "./parts";
import { Status } from "./status";

/** Every clause of the latest review in order. Contract and law are Persian, so the list reads from the right. */
export async function ClauseList({ id }: { id: string }) {
  const t = await getTranslations("clauses");
  const f = formatter(await getLocale());
  const clauses = optional(await call<Clauses>("GET", `/v1/cases/${id}/clauses`));
  if (!clauses?.items.length) {
    return (
      <Card>
        <EmptyState art="search" product={BRAND_ID} locale={f.locale} title={t("empty")} description={t("emptyBody")} />
      </Card>
    );
  }
  const cited = [...new Set(clauses.items.flatMap((clause) => clause.findings.map((finding) => finding.citation)))];
  return (
    <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
      <Section icon={<ListOrdered />} title={t("title")} description={t("description")}>
        <ol lang="fa" dir="rtl" className="grid gap-4 text-sm" data-clauses>
          {clauses.items.map((clause) => (
            <li key={clause.id} className="grid gap-2 border-t border-line pt-4 first:border-0 first:pt-0">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="font-medium">{clause.label}</h3>
                {clause.findings.length ? null : <span className="text-muted">{t("none")}</span>}
              </div>
              <p className={clause.findings.length ? "border-s-2 border-line-strong ps-3" : "text-muted"}>{clauseText(clause.label, clause.text)}</p>
              {clause.findings.map((finding) => (
                <p key={finding.title} className="flex flex-wrap items-center gap-2">
                  <Status value={finding.severity} />
                  <span className="font-medium">{finding.title}</span>
                  <span className="text-muted">{finding.citation}</span>
                </p>
              ))}
            </li>
          ))}
        </ol>
      </Section>
      {cited.length ? (
        <Section icon={<BookOpenText />} title={t("source")} description={t("sources")}>
          <ul lang="fa" dir="rtl" className="grid gap-4 text-sm">
            {cited.map((label) => {
              const source = clauses.sources.find((item) => item.label === label);
              return (
                <li key={label} className="grid gap-1 border-t border-line pt-4 first:border-0 first:pt-0">
                  <h3 className="font-medium">{label}</h3>
                  {source ? (
                    <>
                      <p>{source.content}</p>
                      <p className="text-muted">
                        {t(source.text_kind)} · {source.source} · {t("approvedOn", { date: f.date(source.approved_on) })}
                      </p>
                    </>
                  ) : (
                    <p className="text-muted">{t("noSource")}</p>
                  )}
                </li>
              );
            })}
          </ul>
        </Section>
      ) : null}
    </div>
  );
}

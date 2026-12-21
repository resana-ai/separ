import { Card } from "@resana/ui/card";
import { EmptyState } from "@resana/ui/empty-state";
import { PageHeader } from "@resana/ui/page-header";
import { FolderPlus } from "lucide-react";
import { getLocale, getTranslations } from "next-intl/server";
import { ActionForm, SubmitButton } from "@/components/action-form";
import { Advice } from "@/components/advice";
import { AppLink } from "@/components/app-link";
import { CopilotReview } from "@/components/copilot-review";
import { FilterBar } from "@/components/filter-bar";
import { SelectField, TextField } from "@/components/form-field";
import { Pager, param } from "@/components/pager";
import { Section } from "@/components/parts";
import { ProductFigure } from "@/components/product-figure";
import { Status } from "@/components/status";
import { UsageLine } from "@/components/usage";
import { call } from "@/lib/api/raw";
import { unwrap } from "@/lib/api/server";
import { BRAND_ID } from "@/lib/constants";
import { copilotContext } from "@/lib/copilot";
import { formatter } from "@/lib/format";
import { createCase } from "@/lib/mutations";
import { pageLocale, type PageProps, titled } from "@/lib/page";
import { getMe } from "@/lib/session";
import { type Case, CASE_KINDS, EMPLOYMENT_TYPES, type List, type Usage } from "@/lib/types";

export const generateMetadata = titled("cases");

export default async function CasesPage({ params, searchParams }: PageProps) {
  await pageLocale(params);
  const sp = await searchParams;
  const t = await getTranslations("cases");
  const f = formatter(await getLocale());
  const kind = CASE_KINDS.find((value) => value === param(sp, "kind"));
  const status = param(sp, "status") === "archived" ? "archived" : "open";
  // another product, or a reminder, may send the person here to start a case of one kind
  const starting = CASE_KINDS.find((value) => value === param(sp, "new"));
  const news = param(sp, "reminder");
  const q = param(sp, "q")?.slice(0, 200);
  const filtered = Boolean(kind || q) || status === "archived";
  const [me, cases, usage] = await Promise.all([
    getMe(),
    call<List<Case>>("GET", "/v1/cases", { query: { kind, status, q, sort: param(sp, "sort") === "oldest" ? "oldest" : undefined, cursor: param(sp, "cursor") } }).then(unwrap),
    call<Usage>("GET", "/v1/usage").then(unwrap),
  ]);
  const kinds = CASE_KINDS.map((value) => ({ value, label: t(`kinds.${value}`) }));
  return (
    <>
      <div className="workspace-intro">
        <PageHeader title={t("title")} description={t("description")} />
        <ProductFigure panel scene="cases" />
      </div>
      <Advice />
      <CopilotReview locale={f.locale} context={copilotContext(me?.org_id, me?.orgs)} />
      <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,2fr)]">
        <Section icon={<FolderPlus />} title={t("new")} description={t("newBody")}>
          <ActionForm action={createCase} className="grid gap-4">
            {news ? <input type="hidden" name="reminder_id" value={news} /> : null}
            <TextField name="title" label={t("name")} hint={t("nameHint")} required maxLength={255} />
            <SelectField name="kind" label={t("kind")} options={kinds} defaultValue={starting} />
            <SelectField
              name="employment_type"
              label={t("employment")}
              hint={t("employmentHint")}
              options={EMPLOYMENT_TYPES.map((value) => ({ value, label: t(`employments.${value}`) }))}
            />
            <SubmitButton className="justify-self-start"><FolderPlus aria-hidden /> {t("create")}</SubmitButton>
          </ActionForm>
          <UsageLine {...usage.reviews_per_month} kind="reviews" />
        </Section>
        <div className="min-w-0">
          <FilterBar
            search={t("search")}
            selects={[
              { name: "kind", label: t("allKinds"), options: kinds },
              { name: "status", label: t("open"), options: [{ value: "archived", label: t("archived") }] },
              { name: "sort", label: t("newestFirst"), options: [{ value: "oldest", label: t("oldestFirst") }] },
            ]}
          />
          {cases.items.length ? (
            <>
              <p role="status" className="mb-3 text-sm text-muted">
                {t("found", { n: cases.total ?? 0, shown: f.number(cases.total ?? 0) })}
              </p>
              <ul className="grid gap-3">
                {cases.items.map((item) => (
                  <li key={item.id}>
                    <AppLink
                      href={`/cases/${item.id}`}
                      className="flex flex-wrap items-center justify-between gap-3 rounded-card border border-line bg-surface p-5 transition-colors hover:bg-surface-2"
                    >
                      <span className="grid min-w-0 gap-1">
                        <bdi className="font-semibold">{item.title}</bdi>
                        <span className="text-sm text-muted">
                          {t(`kinds.${item.kind}`)} · {f.date(item.updated_at)}
                        </span>
                      </span>
                      <span className="flex flex-wrap items-center gap-2">
                        {item.latest_review?.counts ? (
                          <span className="text-sm text-muted">
                            {t("counts", {
                              risks: f.number(item.latest_review.counts.conflict + item.latest_review.counts.high_risk),
                              missing: f.number(item.latest_review.counts.missing),
                            })}
                          </span>
                        ) : null}
                        <Status value={item.latest_review?.status ?? "no_document"} />
                      </span>
                    </AppLink>
                  </li>
                ))}
              </ul>
              <Pager path="/cases" params={sp} next={cases.next_cursor} />
            </>
          ) : (
            <Card>
              <EmptyState
                art={filtered ? "search" : "inbox"}
                product={BRAND_ID}
                locale={f.locale}
                title={t(filtered ? "noMatch" : "empty")}
                description={t(filtered ? "noMatchBody" : "emptyBody")}
              />
            </Card>
          )}
        </div>
      </div>
    </>
  );
}

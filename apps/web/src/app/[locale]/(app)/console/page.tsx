import { Alert } from "@resana/ui/alert";
import { Badge } from "@resana/ui/badge";
import { Card } from "@resana/ui/card";
import { EmptyState } from "@resana/ui/empty-state";
import { PageHeader } from "@resana/ui/page-header";
import { Ban, BookOpenText, Check, Download, Save, Scale, Table2, Undo2 } from "lucide-react";
import { notFound } from "next/navigation";
import { getLocale, getTranslations } from "next-intl/server";
import type { ReactNode } from "react";
import { ActionButton, ActionForm, SubmitButton } from "@/components/action-form";
import { Figures } from "@/components/figures";
import { AreaField, SelectField, TextField } from "@/components/form-field";
import { param } from "@/components/pager";
import { Disclosure, Facts, Section } from "@/components/parts";
import { ProductFigure } from "@/components/product-figure";
import { Status } from "@/components/status";
import { ViewTabs } from "@/components/view-tabs";
import { call } from "@/lib/api/raw";
import { unwrap } from "@/lib/api/server";
import { BRAND_ID } from "@/lib/constants";
import { type Formatter, formatter } from "@/lib/format";
import { approve, importTables, saveProvision, stopLawyer, withdraw } from "@/lib/mutations";
import { pageLocale, type PageProps, titled } from "@/lib/page";
import { getMe } from "@/lib/session";
import type { List, OwnLawyer, Provision, Reviewed, RuleSet } from "@/lib/types";

export const generateMetadata = titled("console");

const VIEWS = ["rule-sets", "provisions", "lawyers"] as const;
const LAWYERS = ["pending", "verified", "rejected", "suspended"] as const;
const TEXT_KINDS = ["summary", "official"] as const;

const ICONS = { "rule-sets": <Table2 aria-hidden />, provisions: <BookOpenText aria-hidden />, lawyers: <Scale aria-hidden /> };

export default async function ConsolePage({ params, searchParams }: PageProps) {
  await pageLocale(params);
  const me = await getMe();
  if (!me?.is_staff) notFound();
  const sp = await searchParams;
  const t = await getTranslations("console");
  const f = formatter(await getLocale());
  const view = VIEWS.find((value) => value === param(sp, "view")) ?? "rule-sets";
  const status = LAWYERS.find((value) => value === param(sp, "status")) ?? "pending";
  return (
    <>
      <div className="workspace-intro">
        <PageHeader title={t("title")} description={t("description")} />
        <ProductFigure panel scene="console" />
      </div>
      <ViewTabs
        label={t("title")}
        current={view}
        items={VIEWS.map((value) => ({ value, icon: ICONS[value], label: t(`views.${value}`), href: value === "rule-sets" ? "/console" : `/console?view=${value}` }))}
      />
      {view === "rule-sets" ? <Tables f={f} /> : view === "provisions" ? <Provisions f={f} /> : <Lawyers f={f} status={status} />}
    </>
  );
}

async function None({ f }: { f: Formatter }) {
  const t = await getTranslations("console");
  return (
    <Card>
      <EmptyState art="inbox" product={BRAND_ID} locale={f.locale} title={t("empty")} />
    </Card>
  );
}

/** How many of the two needed people approved, and the buttons for this one. */
async function Decision({ kind, id, seen, f, live }: { kind: (typeof VIEWS)[number]; id: string; seen: Reviewed; f: Formatter; live: boolean }) {
  const t = await getTranslations("console");
  return (
    <div className="flex flex-wrap items-center gap-3">
      <Badge tone={seen.approvals >= seen.approvals_needed ? "product" : "neutral"}>
        {t("approvals", { n: f.number(Math.min(seen.approvals, seen.approvals_needed)), needed: f.number(seen.approvals_needed) })}
      </Badge>
      {live ? null : seen.approved_by_me ? (
        <span className="text-sm text-muted">{t("byMe")}</span>
      ) : (
        <ActionButton action={approve} fields={{ kind, id }} confirm={{ title: t("approve"), description: t(`approveBody.${kind}`), label: t("approve") }}>
          <Check aria-hidden /> {t("approve")}
        </ActionButton>
      )}
      {kind !== "lawyers" ? (
        <ActionButton
          action={withdraw}
          fields={{ kind, id }}
          variant="outline"
          confirm={{ title: t("withdraw"), description: t("withdrawBody"), label: t("withdraw"), tone: "danger" }}
        >
          <Undo2 aria-hidden /> {t("withdraw")}
        </ActionButton>
      ) : null}
    </div>
  );
}

const Grid = ({ children }: { children: ReactNode }) => <div className="cards grid items-start gap-4 xl:grid-cols-2">{children}</div>;

async function Tables({ f }: { f: Formatter }) {
  const t = await getTranslations("console");
  const figures = await getTranslations("figures");
  const { items } = unwrap(await call<List<RuleSet & Reviewed>>("GET", "/v1/console/rule-sets"));
  return (
    <div className="grid gap-5">
      <Section
        title={t("import")}
        description={t("importBody")}
        actions={
          <ActionButton action={importTables} variant="outline" success={t("imported")}>
            <Download aria-hidden /> {t("import")}
          </ActionButton>
        }
      />
      {items.length ? (
        <Grid>
          {items.map((table) => (
            <Section
              key={table.id}
              title={figures("year", { year: f.digits(table.year) })}
              description={figures("meta", { date: f.date(table.effective_from), source: table.source_ref })}
              actions={<Status value={table.status} />}
            >
              <Figures values={table.values} />
              {table.status !== "withdrawn" ? <Decision kind="rule-sets" id={table.id} seen={table} f={f} live={table.status === "published"} /> : null}
            </Section>
          ))}
        </Grid>
      ) : (
        <None f={f} />
      )}
    </div>
  );
}

async function ProvisionForm({ provision, f }: { provision?: Provision; f: Formatter }) {
  const t = await getTranslations("console");
  const common = await getTranslations("common");
  return (
    <ActionForm action={saveProvision} success={common("saved")} reset={!provision} className="grid gap-4">
      {provision ? <input type="hidden" name="id" value={provision.id} /> : null}
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField name="label" label={t("label")} hint={t("labelHint")} defaultValue={provision?.label} required minLength={2} maxLength={255} />
        <TextField name="title" label={t("subject")} defaultValue={provision?.title} required minLength={2} maxLength={255} />
        <SelectField
          name="text_kind"
          label={t("textKind")}
          defaultValue={provision?.text_kind ?? "summary"}
          options={TEXT_KINDS.map((value) => ({ value, label: t(`textKinds.${value}`) }))}
        />
        <TextField name="keywords" label={t("keywords")} hint={t("keywordsHint")} defaultValue={provision ? f.list(provision.keywords) : undefined} required />
      </div>
      <AreaField name="content" label={t("content")} defaultValue={provision?.content} required minLength={10} maxLength={10_000} rows={6} />
      <TextField name="source" label={t("source")} defaultValue={provision?.source} required minLength={3} maxLength={1024} />
      <SubmitButton className="justify-self-start"><Save aria-hidden /> {common("save")}</SubmitButton>
    </ActionForm>
  );
}

async function Provisions({ f }: { f: Formatter }) {
  const t = await getTranslations("console");
  const { items } = unwrap(await call<List<Provision & Reviewed>>("GET", "/v1/console/provisions"));
  return (
    <div className="grid gap-5">
      <Alert tone="info">{t("provisionsBody")}</Alert>
      <Disclosure title={t("add")}>
        <ProvisionForm f={f} />
      </Disclosure>
      {items.length ? (
        <Grid>
          {items.map((provision) => (
            <Section
              key={provision.id}
              title={<span dir="auto">{provision.label}</span>}
              description={<span dir="auto">{provision.title}</span>}
              actions={<Status value={provision.status} />}
            >
              <p dir="auto" className="whitespace-pre-line text-sm">
                {provision.content}
              </p>
              <Facts
                items={[
                  [t("textKind"), t(`textKinds.${provision.text_kind}`)],
                  [t("source"), <bdi key="source" className="break-all">{provision.source}</bdi>],
                ]}
              />
              {provision.status !== "withdrawn" ? (
                <>
                  <Decision kind="provisions" id={provision.id} seen={provision} f={f} live={provision.status === "published"} />
                  <Disclosure title={t("edit")} description={t("editBody")}>
                    <ProvisionForm provision={provision} f={f} />
                  </Disclosure>
                </>
              ) : null}
            </Section>
          ))}
        </Grid>
      ) : (
        <None f={f} />
      )}
    </div>
  );
}

async function Lawyers({ f, status }: { f: Formatter; status: (typeof LAWYERS)[number] }) {
  const t = await getTranslations("console");
  const desk = await getTranslations("desk");
  const names = await getTranslations("status");
  const { items } = unwrap(await call<List<OwnLawyer & Reviewed>>("GET", "/v1/console/lawyers", { query: { status } }));
  const step = status === "verified" ? "suspend" : "reject";
  return (
    <>
      <ViewTabs
        label={t("views.lawyers")}
        current={status}
        items={LAWYERS.map((value) => ({ value, label: names(value), href: `/console?view=lawyers&status=${value}` }))}
      />
      {items.length ? (
        <Grid>
          {items.map((lawyer) => (
            <Section key={lawyer.id} icon={<Scale />} title={<bdi>{lawyer.fullName}</bdi>} description={lawyer.city} actions={<Status value={lawyer.status} />}>
              {lawyer.bio ? (
                <p dir="auto" className="whitespace-pre-line text-sm">
                  {lawyer.bio}
                </p>
              ) : null}
              <Facts
                items={[
                  [desk("licence"), <bdi key="licence">{lawyer.licenseNumber}</bdi>],
                  [desk("authority"), <bdi key="authority">{lawyer.licenseAuthority}</bdi>],
                  ...(lawyer.statusReason ? ([[t("reason"), <bdi key="reason">{lawyer.statusReason}</bdi>]] as [string, ReactNode][]) : []),
                ]}
              />
              {status === "pending" || status === "verified" ? (
                <>
                  <Decision kind="lawyers" id={lawyer.id} seen={lawyer} f={f} live={status === "verified"} />
                  <Disclosure title={t(step)} description={t(`${step}Body`)}>
                    <ActionForm action={stopLawyer} className="grid gap-4">
                      <input type="hidden" name="id" value={lawyer.id} />
                      <input type="hidden" name="step" value={step} />
                      <AreaField name="reason" label={t("reason")} hint={t("reasonHint")} required minLength={3} maxLength={500} />
                      <SubmitButton variant="danger" className="justify-self-start">
                        <Ban aria-hidden /> {t(step)}
                      </SubmitButton>
                    </ActionForm>
                  </Disclosure>
                </>
              ) : null}
            </Section>
          ))}
        </Grid>
      ) : (
        <None f={f} />
      )}
    </>
  );
}

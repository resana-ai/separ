import { Button } from "@resana/ui/button";
import { PageHeader } from "@resana/ui/page-header";
import { SectionTitle } from "@resana/ui/section-title";
import { Clock3, Download, Gift, HandCoins, Trash2, Wallet } from "lucide-react";
import { connection } from "next/server";
import { getLocale, getTranslations } from "next-intl/server";
import { ActionButton } from "@/components/action-form";
import { AppLink } from "@/components/app-link";
import { Calculator } from "@/components/calculator";
import { Outcome } from "@/components/outcome";
import { param } from "@/components/pager";
import { Section } from "@/components/parts";
import { ProductFigure } from "@/components/product-figure";
import { ViewTabs } from "@/components/view-tabs";
import { call } from "@/lib/api/raw";
import { unwrap } from "@/lib/api/server";
import { formatter } from "@/lib/format";
import { deleteCalculation } from "@/lib/mutations";
import { pageLocale, type PageProps, tehranDay, titled } from "@/lib/page";
import { getMe } from "@/lib/session";
import { CALC_TYPES, type Case, type List, type Saved } from "@/lib/types";

export const generateMetadata = titled("calculators");

const ICONS = { net_pay: <Wallet aria-hidden />, scenario: <Clock3 aria-hidden />, severance: <HandCoins aria-hidden />, eidi: <Gift aria-hidden /> };

export default async function CalculatorsPage({ params, searchParams }: PageProps) {
  await pageLocale(params);
  const t = await getTranslations("calculators");
  const f = formatter(await getLocale());
  const chosen = param(await searchParams, "type");
  const type = CALC_TYPES.find((value) => value === chosen) ?? "net_pay";
  await connection(); // the form starts at today, which a page made in advance does not know
  const me = await getMe();
  const [saved, cases] = me
    ? await Promise.all([
        call<List<Saved>>("GET", "/v1/calculations").then((r) => unwrap(r).items),
        call<List<Case>>("GET", "/v1/cases", { query: { status: "open", limit: 200 } }).then((r) => unwrap(r).items),
      ])
    : [[], []];
  return (
    <>
      <div className="workspace-intro">
        <PageHeader title={t("title")} description={t("description")} />
        <ProductFigure panel scene="calculators" />
      </div>
      <ViewTabs
        label={t("title")}
        current={type}
        items={CALC_TYPES.map((value) => ({ value, icon: ICONS[value], label: t(value), href: value === "net_pay" ? "/calculators" : `/calculators?type=${value}` }))}
      />
      <Calculator key={type} type={type} signedIn={Boolean(me)} cases={cases.map((item) => ({ value: item.id, label: item.title }))} today={tehranDay()} />
      <p className="mt-5 text-sm">
        <AppLink href="/rule-sets" className="underline underline-offset-4">
          {t("seeFigures")}
        </AppLink>
      </p>
      {saved.length ? (
        <section aria-labelledby="saved" className="mt-8 grid gap-4">
          <SectionTitle id="saved" className="font-semibold">
            {t("saved")}
          </SectionTitle>
          <div className="cards grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {saved.map((item) => (
              <Section
                key={item.id}
                title={t(item.type)}
                description={f.date(item.created_at)}
                actions={
                  <div className="flex flex-wrap gap-1">
                  <Button asChild variant="ghost" size="sm">
                    <a href={`/api/open/calculations/${item.id}/report`}>
                      <Download aria-hidden /> {t("report")}
                    </a>
                  </Button>
                  <ActionButton
                    action={deleteCalculation}
                    fields={{ id: item.id }}
                    variant="ghost"
                    size="sm"
                    confirm={{ title: t("deleteTitle"), description: t("deleteBody"), label: t("delete"), tone: "danger" }}
                  >
                    <Trash2 aria-hidden /> {t("delete")}
                  </ActionButton>
                  </div>
                }
              >
                <Outcome {...item} />
              </Section>
            ))}
          </div>
        </section>
      ) : null}
    </>
  );
}

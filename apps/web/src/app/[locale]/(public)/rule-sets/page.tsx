import { Card } from "@resana/ui/card";
import { EmptyState } from "@resana/ui/empty-state";
import { PageHeader } from "@resana/ui/page-header";
import { getLocale, getTranslations } from "next-intl/server";
import { Figures } from "@/components/figures";
import { Section } from "@/components/parts";
import { ProductFigure } from "@/components/product-figure";
import { call } from "@/lib/api/raw";
import { unwrap } from "@/lib/api/server";
import { BRAND_ID } from "@/lib/constants";
import { formatter } from "@/lib/format";
import { pageLocale, type PageProps, titled } from "@/lib/page";
import type { List, RuleSet } from "@/lib/types";

export const generateMetadata = titled("figures");

export default async function FiguresPage({ params }: PageProps) {
  await pageLocale(params);
  const t = await getTranslations("figures");
  const f = formatter(await getLocale());
  const { items } = unwrap(await call<List<RuleSet>>("GET", "/v1/rule-sets", { anonymous: true }));
  return (
    <>
      <div className="workspace-intro">
        <PageHeader title={t("title")} description={t("description")} />
        <ProductFigure panel scene="calculators" />
      </div>
      {items.length ? (
        <div className="grid gap-5">
          {items.map((table) => (
            <Section
              key={table.id}
              title={t("year", { year: f.digits(table.year) })}
              description={t("meta", { date: f.date(table.effective_from), source: table.source_ref })}
            >
              <Figures values={table.values} />
            </Section>
          ))}
        </div>
      ) : (
        <Card>
          <EmptyState art="inbox" product={BRAND_ID} locale={f.locale} title={t("empty")} description={t("emptyBody")} />
        </Card>
      )}
    </>
  );
}

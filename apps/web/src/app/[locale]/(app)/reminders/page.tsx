import { PageHeader } from "@resana/ui/page-header";
import { getTranslations } from "next-intl/server";
import { Dates } from "@/components/dates";
import { param } from "@/components/pager";
import { ProductFigure } from "@/components/product-figure";
import { pageLocale, type PageProps, titled } from "@/lib/page";

export const generateMetadata = titled("reminders");

export default async function RemindersPage({ params, searchParams }: PageProps) {
  await pageLocale(params);
  const filters = await searchParams;
  const cursor = Number(param(filters, "cursor"));
  const value = param(filters, "week");
  const week = value && ["-1", "0", "1", "2"].includes(value) ? Number(value) : undefined;
  const offset = Number.isInteger(cursor) && cursor >= 0 && cursor <= 100_000 ? cursor : 0;
  const t = await getTranslations("reminders");
  return (
    <>
      <div className="workspace-intro">
        <PageHeader title={t("title")} description={t("description")} />
        <ProductFigure panel scene="reminders" />
      </div>
      <Dates offset={offset} week={week} />
    </>
  );
}

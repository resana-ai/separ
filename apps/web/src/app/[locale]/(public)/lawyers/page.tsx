import { Button } from "@resana/ui/button";
import { Card } from "@resana/ui/card";
import { EmptyState } from "@resana/ui/empty-state";
import { PageHeader } from "@resana/ui/page-header";
import { CalendarPlus, Scale } from "lucide-react";
import { getLocale, getTranslations } from "next-intl/server";
import { AppLink } from "@/components/app-link";
import { FilterBar } from "@/components/filter-bar";
import { Pager, param } from "@/components/pager";
import { Facts, Section } from "@/components/parts";
import { ProductFigure } from "@/components/product-figure";
import { call } from "@/lib/api/raw";
import { unwrap } from "@/lib/api/server";
import { BRAND_ID } from "@/lib/constants";
import { formatter } from "@/lib/format";
import { pageLocale, type PageProps, titled } from "@/lib/page";
import type { Lawyer } from "@/lib/types";

export const generateMetadata = titled("lawyers");

/** How many lawyers the API lists at once. */
const PAGE = 50;

/** Most a person wants to pay for an hour, in rials. */
const PRICES = [10_000_000, 20_000_000, 50_000_000];

export default async function LawyersPage({ params, searchParams }: PageProps) {
  await pageLocale(params);
  const sp = await searchParams;
  const t = await getTranslations("lawyers");
  const f = formatter(await getLocale());
  const price = param(sp, "price");
  const q = param(sp, "q")?.slice(0, 200);
  const answer = await call<Lawyer[]>("GET", "/v1/lawyers", {
    anonymous: true,
    query: { q, sort: param(sp, "sort") === "price" ? "price" : undefined, max_price_irr: price && /^\d{1,12}$/.test(price) ? price : undefined, after: param(sp, "cursor") },
  });
  const lawyers = unwrap(answer);
  const total = Number(answer.response.headers.get("x-total-count") ?? lawyers.length);
  return (
    <>
      <div className="workspace-intro">
        <PageHeader title={t("title")} description={t("description")} />
        <ProductFigure panel scene="lawyers" />
      </div>
      <FilterBar
        search={t("search")}
        selects={[
          { name: "price", label: t("price"), options: PRICES.map((value) => ({ value: String(value), label: t("upTo", { price: f.money(value) }) })) },
          { name: "sort", label: t("sortVerified"), options: [{ value: "price", label: t("sortPrice") }] },
        ]}
      />
      {lawyers.length ? (
        <p role="status" className="mb-3 text-sm text-muted">
          {t("found", { n: total, shown: f.number(total) })}
        </p>
      ) : null}
      {lawyers.length ? (
        <div className="cards grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {lawyers.map((lawyer) => (
            <Section key={lawyer.id} icon={<Scale />} title={<bdi>{lawyer.fullName}</bdi>} description={lawyer.city}>
              {lawyer.bio ? (
                <p dir="auto" className="line-clamp-3 text-sm">
                  {lawyer.bio}
                </p>
              ) : null}
              <Facts
                items={[
                  [t("session"), f.money(Math.floor(lawyer.hourlyRate / 2))],
                  [t("authority"), <bdi key="authority">{lawyer.licenseAuthority}</bdi>],
                ]}
              />
              <Button asChild variant="outline" className="justify-self-start">
                <AppLink href={`/lawyers/${lawyer.id}`}><CalendarPlus aria-hidden /> {t("open")}</AppLink>
              </Button>
            </Section>
          ))}
        </div>
      ) : (
        <Card>
          <EmptyState
            art={q || price ? "search" : "people"}
            product={BRAND_ID}
            locale={f.locale}
            title={t(q || price ? "noMatch" : "empty")}
            description={t(q || price ? "noMatchBody" : "emptyBody")}
          />
        </Card>
      )}
      <Pager path="/lawyers" params={sp} next={lawyers.length === PAGE ? lawyers.at(-1)?.id : null} />
    </>
  );
}

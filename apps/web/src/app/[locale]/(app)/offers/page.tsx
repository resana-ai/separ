import { Alert } from "@resana/ui/alert";
import { Button } from "@resana/ui/button";
import { Card } from "@resana/ui/card";
import { EmptyState } from "@resana/ui/empty-state";
import { PageHeader } from "@resana/ui/page-header";
import { ChartNoAxesColumn, ListChecks, Plus } from "lucide-react";
import { getLocale, getTranslations } from "next-intl/server";
import { AppLink } from "@/components/app-link";
import { Handover } from "@/components/handover";
import { MarketPay } from "@/components/market";
import { ReviewLink } from "@/components/copilot-review";
import { copilotContext } from "@/lib/copilot";
import { OfferChoices, OfferPicker, type OfferOption } from "@/components/offer-picker";
import { PrivateHistory } from "@/components/private-history";
import { OfferRanking } from "@/components/offer-ranking";
import { OfferTable } from "@/components/offer-table";
import { param } from "@/components/pager";
import { Section } from "@/components/parts";
import { ProductFigure } from "@/components/product-figure";
import { call } from "@/lib/api/raw";
import { unwrap } from "@/lib/api/server";
import { BRAND_ID } from "@/lib/constants";
import { SENDERS } from "@/lib/handover";
import { pageLocale, type PageProps, titled } from "@/lib/page";
import { getMe } from "@/lib/session";
import type { ComparedOffer, List, Ranking } from "@/lib/types";

// a handover's id is in the address for a moment; it must not travel on
export const generateMetadata = async (props: PageProps) => ({ ...(await titled("offers")(props)), referrer: "no-referrer" as const });

const UUID = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;

export default async function OffersPage({ params, searchParams }: PageProps) {
  await pageLocale(params);
  const query = await searchParams;
  const sender = SENDERS.find((name) => name === param(query, "from"));
  const handover = param(query, "handover");
  const requested = [query.case_id].flat().filter((id): id is string => typeof id === "string" && UUID.test(id));
  const asked = Array.from(new Set(requested)).slice(0, 4);
  const t = await getTranslations("offers");
  const market = await getTranslations("market");
  const [me, page] = await Promise.all([
    getMe(),
    call<List<OfferOption> & { selected?: OfferOption[] }>("POST", "/v1/offers/search", {
      personal: true,
      body: { selected: asked },
    }).then(unwrap),
  ]);
  const chosen = page.selected ?? [];
  const fa = (await getLocale()) === "fa";
  const { items: offers, ranking } =
    chosen.length > 1
      ? unwrap(await call<List<ComparedOffer> & { ranking: Ranking | null }>("GET", `/v1/offers/compare?${chosen.map((item) => `case_id=${item.id}`).join("&")}`))
      : { items: [], ranking: null };
  return (
    <>
      <div className="workspace-intro">
        <PageHeader
          title={t("title")}
          description={t("description")}
          actions={
            <Button asChild variant="outline">
              <AppLink href="/cases?new=offer"><Plus aria-hidden /> {t("add")}</AppLink>
            </Button>
          }
        />
        <ProductFigure panel scene="offers" />
      </div>
      {sender && handover && UUID.test(handover) ? <Handover product={sender} id={handover} /> : null}
      {page.items.length > 1 ? (
        <div className="grid gap-5">
          <Section icon={<ListChecks />} title={t("choose")} description={t("chooseBody")}>
            <OfferPicker key={`${me?.id}-${chosen.map((item) => item.id).join("-")}`} initial={chosen}>
              <PrivateHistory
                label={fa ? "جست‌وجو در همهٔ آفرها" : "Search all offers"}
                hint={fa ? "عنوان پروندهٔ دارای شرایط و حقوق" : "Case title"}
                initialNext={page.next_cursor}
                searchAction={searchOffers}
              >
                <OfferChoices items={page.items} />
              </PrivateHistory>
            </OfferPicker>
          </Section>
          {asked.length && chosen.length < 2 ? <Alert tone="info">{t("pickTwo")}</Alert> : null}
          {offers.length ? (
            <>
              {ranking ? <OfferRanking ranking={ranking} offers={offers} /> : null}
              <OfferTable offers={offers} />
              <ReviewLink locale={fa ? "fa" : "en"} context={copilotContext(me?.org_id, me?.orgs)} topic="offer_review" />
              <div className="cards grid gap-4 md:grid-cols-2">
                {offers.map((offer) =>
                  offer.value ? (
                    <Section key={offer.id} icon={<ChartNoAxesColumn />} title={<bdi>{offer.title}</bdi>} description={market("title")}>
                      <MarketPay market={offer.value.market} />
                    </Section>
                  ) : null,
                )}
              </div>
            </>
          ) : null}
        </div>
      ) : (
        <Card>
          <EmptyState art="chart" product={BRAND_ID} locale={fa ? "fa" : "en"} title={t("empty")} description={t("emptyBody")} />
        </Card>
      )}
    </>
  );
}

async function searchOffers(words: string, cursor: string | null) {
  "use server";
  if (typeof words !== "string" || words.length > 200 || (cursor !== null && typeof cursor !== "string")) return null;
  const { data } = await call<List<OfferOption>>("POST", "/v1/offers/search", {
    personal: true,
    body: { q: words || null, cursor },
  });
  if (!data) return null;
  return {
    count: data.items.length,
    next: data.next_cursor,
    content: data.items.length ? <OfferChoices items={data.items} /> : null,
  };
}

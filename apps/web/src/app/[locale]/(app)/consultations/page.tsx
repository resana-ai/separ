import { Button } from "@resana/ui/button";
import { Card } from "@resana/ui/card";
import { EmptyState } from "@resana/ui/empty-state";
import { PageHeader } from "@resana/ui/page-header";
import { Scale, Search, X } from "lucide-react";
import { getLocale, getTranslations } from "next-intl/server";
import { ActionButton } from "@/components/action-form";
import { AppLink } from "@/components/app-link";
import { Pager, param } from "@/components/pager";
import { Facts, Section } from "@/components/parts";
import { PrivateHistory } from "@/components/private-history";
import { ProductFigure } from "@/components/product-figure";
import { ResultFilters } from "@/components/result-filters";
import { Status } from "@/components/status";
import { call } from "@/lib/api/raw";
import { unwrap } from "@/lib/api/server";
import { BRAND_ID } from "@/lib/constants";
import { formatter } from "@/lib/format";
import { answerConsultation } from "@/lib/mutations";
import { pageLocale, type PageProps, rightNow, titled } from "@/lib/page";
import { getMe } from "@/lib/session";
import type { Consultation, List } from "@/lib/types";

export const generateMetadata = titled("consultations");

export default async function ConsultationsPage({ params, searchParams }: PageProps) {
  await pageLocale(params);
  const t = await getTranslations("consultations");
  const f = formatter(await getLocale());
  const me = await getMe();
  const fa = f.locale === "fa";
  const sp = await searchParams;
  const cursor = Number(param(sp, "cursor"));
  const offset = Number.isInteger(cursor) && cursor >= 0 && cursor <= 100_000 ? cursor : 0;
  // The API returns up to 200 rows. Keep a lookahead so a full page never links to an empty one.
  const batch = unwrap(await call<List<Consultation>>("GET", "/v1/consultations", { query: { offset } }));
  const items = batch.items.slice(0, 100);
  const next = batch.items.length > items.length && offset < 100_000 ? String(offset + 100) : undefined;
  const find = (
    <Button asChild>
      <AppLink href="/lawyers"><Search aria-hidden /> {t("find")}</AppLink>
    </Button>
  );
  return (
    <>
      <div className="workspace-intro">
        <PageHeader title={t("title")} description={t("description")} actions={items.length ? find : null} />
        <ProductFigure panel scene="lawyers" />
      </div>
      <PrivateHistory
        key={me?.id}
        label={fa ? "جست‌وجو در همهٔ مشاوره‌ها" : "Search all consultations"}
        hint={fa ? "نام وکیل، تاریخ مثل ۱۴۰۵/۰۸/۰۳ یا ساعت" : "Lawyer, date (YYYY-MM-DD) or time"}
        searchAction={searchConsultations}
      >
        {items.length ? (
          <ConsultationRows items={items} />
        ) : (
          <Card>
            <EmptyState art="people" product={BRAND_ID} locale={f.locale} title={t("empty")} description={t("emptyBody")} actions={find} />
          </Card>
        )}
        <Pager path="/consultations" params={{ cursor: param(sp, "cursor") }} next={next} />
      </PrivateHistory>
    </>
  );
}

async function searchConsultations(words: string, cursor: string | null) {
  "use server";
  if (typeof words !== "string" || words.length > 200 || (cursor !== null && typeof cursor !== "string")) return null;
  const { data } = await call<List<Consultation>>("POST", "/v1/consultations/search", {
    personal: true,
    body: { q: words, cursor },
  });
  if (!data) return null;
  return {
    count: data.items.length,
    next: data.next_cursor,
    content: data.items.length ? <ConsultationRows items={data.items} /> : null,
  };
}

async function ConsultationRows({ items }: { items: Consultation[] }) {
  const t = await getTranslations("consultations");
  const status = await getTranslations("status");
  const f = formatter(await getLocale());
  const fa = f.locale === "fa";
  const now = rightNow();
  return (
    <ResultFilters
      fa={fa}
      layout="grid"
      title={t("title")}
      search={fa ? "نام وکیل یا تاریخ" : "Lawyer or date"}
      labels={[fa ? "وضعیت" : "Status"]}
      maximum={fa ? "سقف هزینه (تومان)" : "Maximum fee (toman)"}
      order={fa ? ["کمترین هزینه", "بیشترین هزینه"] : ["Lowest fee", "Highest fee"]}
      rows={items.map(item => ({
        text: [item.lawyerName, f.day(item.startTime), f.time(item.startTime)].join(" "),
        facets: [status.has(item.status) ? status(item.status) : item.status],
        amount: item.priceIrr / 10,
      }))}
    >
      {items.map((item) => (
        <li key={item.id} className="min-w-0">
          <Section icon={<Scale />} title={<bdi>{item.lawyerName}</bdi>} description={`${f.day(item.startTime)} · ${f.time(item.startTime)}`} actions={<Status value={item.status} />}>
            <Facts
              items={[
                [t("price"), f.money(item.priceIrr)],
                [t("payment"), t("noPayment")],
              ]}
            />
            {item.sharesCaseWhenConfirmed ? <p className="text-sm text-muted">{t("willShare")}</p> : null}
            {(item.status === "requested" || item.status === "confirmed") && Date.parse(item.endTime) > now ? (
              <ActionButton
                action={answerConsultation}
                fields={{ id: item.id, step: "cancel" }}
                variant="outline"
                className="justify-self-start"
                confirm={{ title: t("cancel"), description: t("cancelBody"), label: t("cancel"), tone: "danger" }}
              >
                <X aria-hidden /> {t("cancel")}
              </ActionButton>
            ) : null}
          </Section>
        </li>
      ))}
    </ResultFilters>
  );
}

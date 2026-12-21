import { Alert } from "@resana/ui/alert";
import { Button } from "@resana/ui/button";
import { Card } from "@resana/ui/card";
import { EmptyState } from "@resana/ui/empty-state";
import { PageHeader } from "@resana/ui/page-header";
import { CalendarClock, Check, FolderOpen, Save, UserRound, X } from "lucide-react";
import { getLocale, getTranslations } from "next-intl/server";
import { ActionButton, ActionForm, SubmitButton } from "@/components/action-form";
import { AppLink } from "@/components/app-link";
import { AreaField, TextField } from "@/components/form-field";
import { param } from "@/components/pager";
import { Facts, Section } from "@/components/parts";
import { ProductFigure } from "@/components/product-figure";
import { Status } from "@/components/status";
import { ViewTabs } from "@/components/view-tabs";
import { call } from "@/lib/api/raw";
import { optional, unwrap } from "@/lib/api/server";
import { BRAND_ID } from "@/lib/constants";
import { type Formatter, formatter } from "@/lib/format";
import { answerConsultation, saveLawyer } from "@/lib/mutations";
import { pageLocale, type PageProps, rightNow, titled } from "@/lib/page";
import type { Consultation, List, OwnLawyer, SharedCase } from "@/lib/types";

export const generateMetadata = titled("desk");

const VIEWS = ["requests", "shared", "profile"] as const;

const ICONS = { requests: <CalendarClock aria-hidden />, shared: <FolderOpen aria-hidden />, profile: <UserRound aria-hidden /> };

export default async function DeskPage({ params, searchParams }: PageProps) {
  await pageLocale(params);
  const t = await getTranslations("desk");
  const f = formatter(await getLocale());
  const chosen = param(await searchParams, "view");
  const lawyer = optional(await call<OwnLawyer>("GET", "/v1/lawyers/me"));
  const view = lawyer ? (VIEWS.find((value) => value === chosen) ?? "requests") : "profile";
  return (
    <>
      <div className="workspace-intro">
        <PageHeader
          title={t(lawyer ? "title" : "joinTitle")}
          description={t(lawyer ? "description" : "joinBody")}
          meta={lawyer ? <Status value={lawyer.status} /> : null}
        />
        <ProductFigure panel scene="desk" />
      </div>
      {lawyer ? (
        <>
          <ViewTabs
            label={t("title")}
            current={view}
            items={VIEWS.map((value) => ({ value, icon: ICONS[value], label: t(value), href: value === "requests" ? "/desk" : `/desk?view=${value}` }))}
          />
          {lawyer.status !== "verified" ? (
            <Alert tone={lawyer.status === "pending" ? "info" : "danger"} title={t(`states.${lawyer.status}`)} className="mb-5">
              {lawyer.statusReason ? <bdi>{lawyer.statusReason}</bdi> : null}
            </Alert>
          ) : null}
        </>
      ) : null}
      {view === "requests" ? <Requests f={f} /> : view === "shared" ? <Shared f={f} /> : <Profile lawyer={lawyer} f={f} />}
    </>
  );
}

async function Requests({ f }: { f: Formatter }) {
  const t = await getTranslations("desk");
  const { items } = unwrap(await call<List<Consultation>>("GET", "/v1/lawyers/me/consultations"));
  const now = rightNow();
  if (!items.length) {
    return (
      <Card>
        <EmptyState art="inbox" product={BRAND_ID} locale={f.locale} title={t("noRequests")} description={t("noRequestsBody")} />
      </Card>
    );
  }
  return (
    <div className="cards grid gap-4 md:grid-cols-2">
      {items.map((item) => {
        const ahead = Date.parse(item.startTime) > now;
        return (
          <Section key={item.id} icon={<CalendarClock />} title={f.day(item.startTime)} description={`${f.time(item.startTime)} · ${f.money(item.priceIrr)}`} actions={<Status value={item.status} />}>
            {item.notes ? (
              <p dir="auto" className="whitespace-pre-line">
                {item.notes}
              </p>
            ) : null}
            {item.sharesCaseWhenConfirmed ? <p className="text-sm text-muted">{t("willShare")}</p> : null}
            {item.status === "requested" && ahead ? (
              <div className="flex flex-wrap gap-2">
                <ActionButton action={answerConsultation} fields={{ id: item.id, step: "confirm" }}>
                  <Check aria-hidden /> {t("confirm")}
                </ActionButton>
                <ActionButton
                  action={answerConsultation}
                  fields={{ id: item.id, step: "decline" }}
                  variant="outline"
                  confirm={{ title: t("decline"), description: t("declineBody"), label: t("decline"), tone: "danger" }}
                >
                  <X aria-hidden /> {t("decline")}
                </ActionButton>
              </div>
            ) : null}
            {item.status === "confirmed" && ahead ? (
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
        );
      })}
    </div>
  );
}

async function Shared({ f }: { f: Formatter }) {
  const t = await getTranslations("desk");
  const share = await getTranslations("share");
  const { items } = unwrap(await call<List<SharedCase>>("GET", "/v1/shared-cases"));
  if (!items.length) {
    return (
      <Card>
        <EmptyState art="inbox" product={BRAND_ID} locale={f.locale} title={t("noShared")} description={t("noSharedBody")} />
      </Card>
    );
  }
  return (
    <div className="cards grid gap-4 md:grid-cols-2">
      {items.map((item) => (
        <Section key={item.id} icon={<FolderOpen />} title={share(`scopes.${item.scope}`)} description={share("ends", { date: f.dateTime(item.expires_at) })}>
          <Facts items={[[share("allowDownload"), share(item.allow_download ? "yes" : "no")]]} />
          <Button asChild variant="outline" className="justify-self-start">
            <AppLink href={`/desk/shared/${item.id}`}><FolderOpen aria-hidden /> {t("openCase")}</AppLink>
          </Button>
        </Section>
      ))}
    </div>
  );
}

async function Profile({ lawyer, f }: { lawyer: OwnLawyer | null; f: Formatter }) {
  const t = await getTranslations("desk");
  const common = await getTranslations("common");
  if (lawyer?.status === "suspended") return null;
  return (
    <div className="max-w-3xl">
      <Section icon={<UserRound />} title={t("profile")} description={t("profileBody")}>
        <ActionForm action={saveLawyer} success={common("saved")} className="grid gap-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <TextField name="full_name" label={t("name")} defaultValue={lawyer?.fullName} required minLength={3} maxLength={255} />
            <TextField name="city" label={t("city")} defaultValue={lawyer?.city ?? undefined} maxLength={120} />
            <TextField name="license_number" label={t("licence")} defaultValue={lawyer?.licenseNumber} required maxLength={64} />
            <TextField name="license_authority" label={t("authority")} hint={t("authorityHint")} defaultValue={lawyer?.licenseAuthority} required minLength={2} maxLength={255} />
            <TextField
              name="hourly_rate_irr"
              label={t("rate")}
              hint={t("rateHint")}
              defaultValue={lawyer ? f.number(lawyer.hourlyRate / 10) : undefined}
              required
              inputMode="numeric"
            />
          </div>
          <AreaField name="bio" label={t("bio")} defaultValue={lawyer?.bio ?? undefined} maxLength={2000} rows={5} />
          <SubmitButton className="justify-self-start"><Save aria-hidden /> {lawyer ? common("save") : t("apply")}</SubmitButton>
        </ActionForm>
      </Section>
    </div>
  );
}

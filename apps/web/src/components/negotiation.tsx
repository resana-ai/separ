import { Alert } from "@resana/ui/alert";
import { Badge } from "@resana/ui/badge";
import { Button } from "@resana/ui/button";
import { CopyButton } from "@resana/ui/copy-button";
import { SectionTitle } from "@resana/ui/section-title";
import { Banknote, ChartNoAxesColumn, MailPlus, Mic, PenLine, Save, Sparkles, Target, X } from "lucide-react";
import { getLocale, getTranslations } from "next-intl/server";
import { call } from "@/lib/api/raw";
import { unwrap } from "@/lib/api/server";
import { formatter } from "@/lib/format";
import { clearPlan, messageToLetter, saveMessage, savePlan, writeMessage } from "@/lib/mutations";
import { getMe } from "@/lib/session";
import type { Negotiation, Neighbours, Usage } from "@/lib/types";
import { ActionButton, ActionForm, SubmitButton } from "./action-form";
import { AppLink } from "./app-link";
import { AreaField, TextField } from "./form-field";
import { Refresh } from "./live";
import { MarketPay } from "./market";
import { Facts, Section } from "./parts";
import { RefineHere } from "./refine-here";
import { UsageLine } from "./usage";
import { Signed } from "@/components/signs";

/** What the person wants to ask for, why, and a message they edit and send themselves. */
export async function NegotiationDesk({ id }: { id: string }) {
  const t = await getTranslations("negotiation");
  const letters = await getTranslations("letters");
  const common = await getTranslations("common");
  const market = await getTranslations("market");
  const f = formatter(await getLocale());
  const [desk, usage, neighbours, me] = await Promise.all([
    call<Negotiation>("GET", `/v1/cases/${id}/negotiation`).then(unwrap),
    call<Usage>("GET", "/v1/usage").then((r) => unwrap(r).questions_per_month),
    call<Neighbours>("GET", "/v1/neighbours", { anonymous: true }).then(unwrap),
    getMe(),
  ]);
  const { plan } = desk;
  const toman = (irr: number | null | undefined) => (irr == null ? undefined : f.number(irr / 10));
  const money = { inputMode: "numeric", autoComplete: "off" } as const;
  const preparing = plan?.ai_status === "preparing";
  const left = usage.limit === null || usage.used < usage.limit;
  return (
    <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
      <div className="grid gap-5">
        <Section icon={<Target />} title={t("goal")} description={t("goalBody")}>
          <ActionForm action={savePlan} success={t("saved")} className="grid items-start gap-4 sm:grid-cols-2">
            <input type="hidden" name="id" value={id} />
            <TextField name="target_monthly_irr" label={t("target")} defaultValue={toman(plan?.target_monthly_irr)} required {...money} />
            <TextField name="minimum_monthly_irr" label={t("minimum")} hint={t("minimumHint")} defaultValue={toman(plan?.minimum_monthly_irr)} {...money} />
            <AreaField name="reasons" label={t("reasons")} hint={t("reasonsHint")} defaultValue={plan?.reasons.join("\n")} rows={4} maxLength={1800} className="sm:col-span-2" />
            <div className="flex flex-wrap gap-2 sm:col-span-2">
              <SubmitButton><Save aria-hidden /> {common("save")}</SubmitButton>
              {plan ? (
                <ActionButton action={clearPlan} fields={{ id }} variant="ghost" confirm={{ title: t("clear"), description: t("clearBody"), label: t("clear"), tone: "danger" }}>
                  <X aria-hidden /> {t("clear")}
                </ActionButton>
              ) : null}
            </div>
          </ActionForm>
        </Section>
        {plan ? (
          <Section
            title={t("message")}
            description={t("messageBody")}
            actions={plan.message_by ? <Badge>{t(`by.${plan.message_by}`)}</Badge> : null}
          >
            <div className="flex flex-wrap gap-2">
              <ActionButton action={writeMessage} fields={{ id }} variant={plan.message ? "outline" : "primary"}>
                <PenLine aria-hidden /> {t(plan.message ? "writeAgain" : "write")}
              </ActionButton>
              {left && !preparing ? (
                <ActionButton action={writeMessage} fields={{ id, ai: "true" }} variant="outline">
                  <Sparkles aria-hidden /> {t("writeAi")}
                </ActionButton>
              ) : null}
            </div>
            {preparing ? (
              <Alert title={t("preparing")}>
                {t("preparingBody")}
                <Refresh />
              </Alert>
            ) : plan.ai_status === "failed" ? (
              <Alert tone="warning" title={t("notWritten")}>
                {t(plan.ai_error === "plan-changed" ? "notWrittenChanged" : "notWrittenBody")}
              </Alert>
            ) : null}
            <UsageLine {...usage} kind="questions" />
            {plan.message ? (
              <ActionForm key={plan.message} action={saveMessage} success={t("messageSaved")} className="grid gap-3">
                <input type="hidden" name="id" value={id} />
                <AreaField name="text" label={t("text")} defaultValue={plan.message} rows={12} maxLength={5000} lang="fa" dir="rtl" data-message={plan.message_by} readOnly={preparing} />
                <RefineHere target="text" surface="case.pay-message" field="Message to an employer asking for better pay" facts={{ job_title: desk.job_title, reasons: plan.reasons }} />
                <div className="flex flex-wrap gap-2">
                  {preparing ? null : <SubmitButton variant="outline"><Save aria-hidden /> {t("saveMessage")}</SubmitButton>}
                  <CopyButton text={plan.message} />
                </div>
              </ActionForm>
            ) : null}
            {plan.message ? (
              <ActionForm action={messageToLetter} className="grid items-start gap-3 border-t border-line pt-4 sm:grid-cols-2" aria-label={t("asLetter")}>
                <div className="grid gap-1 sm:col-span-2">
                  <SectionTitle as="h3" className="font-medium">{t("asLetter")}</SectionTitle>
                  <p className="text-sm text-muted">{t("asLetterBody")}</p>
                </div>
                <input type="hidden" name="id" value={id} />
                <input type="hidden" name="message" value={plan.message} />
                <TextField name="full_name" label={letters("fullName")} defaultValue={me?.name} required maxLength={160} />
                <TextField name="employer" label={letters("employer")} required maxLength={160} />
                <SubmitButton variant="outline" className="justify-self-start">
                  <MailPlus aria-hidden /> {t("makeLetter")}
                </SubmitButton>
              </ActionForm>
            ) : null}
          </Section>
        ) : null}
      </div>
      <div className="grid gap-5">
        <Section icon={<Banknote />} title={t("numbers")}>
          {desk.offer_monthly_irr === null ? (
            <>
              <p className="text-sm text-muted">{t("noTerms")}</p>
              <Button asChild variant="outline" className="justify-self-start">
                <AppLink href={`/cases/${id}?view=pay`}>
                  <Signed>{t("enterTerms")}</Signed>
                </AppLink>
              </Button>
            </>
          ) : (
            <Facts
              items={[
                [t("offered"), f.money(desk.offer_monthly_irr)],
                [t("wanted"), plan ? f.money(plan.target_monthly_irr) : "—"],
                ...(plan ? ([[t("gap"), f.percent(plan.target_monthly_irr / desk.offer_monthly_irr - 1)]] as [string, string][]) : []),
                ...(desk.target_net_irr === null ? [] : ([[t("targetNet"), f.money(desk.target_net_irr)]] as [string, string][])),
              ]}
            />
          )}
        </Section>
        {desk.market.status === "no_terms" ? null : (
          <Section icon={<ChartNoAxesColumn />} title={market("title")} description={t("marketBody")}>
            <MarketPay market={desk.market.status === "ok" ? { ...desk.market, position: null } : desk.market} />
            {plan && desk.market.status === "ok" && desk.market.position ? <p className="text-sm font-medium">{t(`position.${desk.market.position}`)}</p> : null}
          </Section>
        )}
        {neighbours.sohbat ? (
          <Section icon={<Mic />} title={t("practise")} description={t("practiseBody")}>
            <Button asChild variant="outline" className="justify-self-start">
              <a href={`${neighbours.sohbat}/${f.locale === "en" ? "en/" : ""}practice?type=behavioral`}>
                <Signed>{t("openSohbat")}</Signed>
              </a>
            </Button>
          </Section>
        ) : null}
      </div>
    </div>
  );
}

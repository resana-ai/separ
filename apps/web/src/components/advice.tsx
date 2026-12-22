import { Button } from "@resana/ui/button";
import { Route, X } from "lucide-react";
import { getLocale, getTranslations } from "next-intl/server";
import { call } from "@/lib/api/raw";
import { unwrap } from "@/lib/api/server";
import { formatter } from "@/lib/format";
import { dismissAdvice } from "@/lib/mutations";
import type { List, Step } from "@/lib/types";
import { ActionButton } from "./action-form";
import { AppLink } from "./app-link";
import { Section } from "./parts";

function target(step: Step): string {
  if (step.kind === "deadline") return step.case_id ? `/cases/${step.case_id}?view=dates` : "/reminders";
  if (step.kind === "compare_offers") return `/offers?${step.case_ids.map((id) => `case_id=${id}`).join("&")}`;
  const view = { open_risks: "", write_message: "?view=negotiate", enter_terms: "?view=pay" }[step.kind];
  return `/cases/${step.case_id}${view}`;
}

/** The next one to four steps, worked out by fixed rules from what the person saved. Nothing to do shows nothing. */
export async function Advice({ caseId }: { caseId?: string }) {
  const t = await getTranslations("advice");
  const topics = await getTranslations("reminders");
  const f = formatter(await getLocale());
  const steps = unwrap(await call<List<Step>>("GET", "/v1/advice", { query: { case_id: caseId } })).items;
  if (!steps.length) return null;
  return (
    <Section icon={<Route />} title={t("title")} description={t("body")}>
      <ul className="grid gap-4">
        {steps.map((step) => (
          <li key={step.key} className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4 first:border-0 first:pt-0" data-step={step.kind}>
            <div className="grid min-w-0 gap-1">
              <h3 className="font-medium">{step.kind === "deadline" ? topics(`topics.${step.topic ?? "other"}`) : t(`kinds.${step.kind}`)}</h3>
              <p className="text-sm text-muted">
                {step.case_title && !caseId ? (
                  <>
                    <bdi>{step.case_title}</bdi> ·{" "}
                  </>
                ) : null}
                {t(`why.${step.kind}`, { n: f.number(step.count ?? 0), date: f.date(step.date) })}
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button asChild size="sm" variant="outline">
                <AppLink href={target(step)}>{t(`do.${step.kind}`)}</AppLink>
              </Button>
              <ActionButton action={dismissAdvice} fields={{ key: step.key }} variant="ghost" size="sm">
                <X aria-hidden /> {t("dismiss")}
              </ActionButton>
            </div>
          </li>
        ))}
      </ul>
    </Section>
  );
}

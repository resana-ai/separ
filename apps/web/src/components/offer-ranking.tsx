"use client";

import { Alert } from "@resana/ui/alert";
import { ListOrdered, SlidersHorizontal } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useState } from "react";
import { formatter } from "@/lib/format";
import { saveWeights } from "@/lib/mutations";
import { type ComparedOffer, CRITERIA, type Criterion, type Ranking } from "@/lib/types";
import { ActionForm, SubmitButton } from "./action-form";
import { Section } from "./parts";

function Weight({ name, label, start }: { name: Criterion; label: string; start: number }) {
  const [value, setValue] = useState(start);
  const f = formatter(useLocale());
  return (
    <label className="grid gap-2 text-sm">
      <span className="flex items-baseline justify-between gap-3 font-medium">
        {label}
        <output className="tabular-nums text-muted">{f.number(value)}</output>
      </span>
      <input
        type="range"
        name={name}
        min={0}
        max={5}
        step={1}
        value={value}
        aria-valuetext={f.number(value)}
        onChange={(event) => setValue(Number(event.target.value))}
        className="h-6 w-full cursor-pointer accent-fg"
      />
    </label>
  );
}

/** The offers in the order of the person's own weights, with what each point came from. */
export function OfferRanking({ ranking, offers }: { ranking: Ranking; offers: ComparedOffer[] }) {
  const t = useTranslations("ranking");
  const f = formatter(useLocale());
  const [open, setOpen] = useState<string | null>(null);
  const title = (id: string) => offers.find((offer) => offer.id === id)?.title;
  return (
    <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,2fr)]">
      <Section icon={<SlidersHorizontal />} title={t("weights")} description={t("weightsBody")}>
        <ActionForm action={saveWeights} success={t("saved")} className="grid gap-4">
          {CRITERIA.map((name) => (
            <Weight key={`${name}-${ranking.weights[name]}`} name={name} label={t(`criteria.${name}`)} start={ranking.weights[name]} />
          ))}
          <SubmitButton className="justify-self-start"><SlidersHorizontal aria-hidden /> {t("apply")}</SubmitButton>
        </ActionForm>
      </Section>
      <Section icon={<ListOrdered />} title={t("title")} description={t(ranking.pay === "net" ? "body" : "bodyGross")}>
        {ranking.items.some((item) => item.score === null) ? (
          <p className="text-sm text-muted">{t("nothing")}</p>
        ) : (
          <ol className="grid gap-5" data-ranking>
            {ranking.items.map((item, index) => (
              <li key={item.id} className="grid gap-2" data-rank={index + 1}>
                <button type="button" aria-expanded={open === item.id} onClick={() => setOpen(open === item.id ? null : item.id)} className="grid cursor-pointer gap-2 text-start">
                  <span className="flex items-baseline justify-between gap-3">
                    <span className="min-w-0 font-medium">
                      {f.number(index + 1)}. <bdi>{title(item.id)}</bdi>
                    </span>
                    <span className="text-lg font-bold tabular-nums">{t("score", { n: f.number(item.score ?? 0) })}</span>
                  </span>
                  <span className="block h-2 overflow-hidden rounded-full bg-surface-2">
                    <span className="block h-full rounded-full bg-fg transition-[width] duration-500" style={{ width: `${item.score}%` }} />
                  </span>
                  <span className="text-sm text-muted underline underline-offset-4">{t(open === item.id ? "less" : "why")}</span>
                </button>
                {open === item.id ? (
                  <dl className="grid gap-x-6 gap-y-2 rounded-card border border-line p-4 text-sm sm:grid-cols-2">
                    {CRITERIA.filter((name) => item.parts[name] !== undefined).map((name) => (
                      <div key={name} className="flex items-baseline justify-between gap-3">
                        <dt className="text-muted">{t(`criteria.${name}`)}</dt>
                        <dd className="font-medium">{t("part", { n: f.number(item.parts[name] ?? 0), weight: f.number(ranking.weights[name]) })}</dd>
                      </div>
                    ))}
                  </dl>
                ) : null}
              </li>
            ))}
          </ol>
        )}
        {ranking.skipped.length ? <Alert tone="info">{t("skipped", { items: f.list(ranking.skipped.map((name) => t(`criteria.${name}`))) })}</Alert> : null}
        <p className="text-sm text-muted">{t("how")}</p>
      </Section>
    </div>
  );
}

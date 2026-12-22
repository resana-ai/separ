"use client";

import { Button } from "@resana/ui/button";
import { ListOrdered } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState, useTransition } from "react";
import { type FindingRef, type Pair, prioritizeChanges } from "@/lib/change-highlights";

type Label = FindingRef & { title: string; version?: number };

export function ChangeHighlights({ id, pair, labels }: { id: string; pair: Pair; labels: Label[] }) {
  const t = useTranslations("changes");
  const [picks, setPicks] = useState<Label[]>([]);
  const [error, setError] = useState("");
  const [pending, start] = useTransition();
  const choose = () => start(async () => {
    setError("");
    try {
      const reply = await prioritizeChanges(id, pair);
      if (!reply.ok) {
        setError(reply.error.title);
        return;
      }
      const selected = reply.data?.items.map(({ group, index }) => labels.find((l) => l.group === group && l.index === index && l.version));
      if (selected?.length !== 2 || !selected[0] || !selected[1] || selected[0] === selected[1]) {
        setError(t("unavailable"));
        return;
      }
      setPicks([selected[0], selected[1]]);
    } catch {
      setError(t("unavailable"));
    }
  });
  return (
    <section className="grid min-w-0 gap-3 border-y border-line py-4 text-sm" aria-busy={pending} data-comparison-summary>
      <h3 className="font-semibold">{t("aiTitle")}</h3>
      <p className="max-w-prose text-muted">{t("aiPrivacy")}</p>
      {!picks.length ? (
        <Button type="button" variant="outline" loading={pending} disabled={pending} className="justify-self-start" onClick={choose}>
          <ListOrdered aria-hidden /> {t(pending ? "selecting" : "prioritize")}
        </Button>
      ) : null}
      <div role="status" aria-live="polite">
        {error ? <p>{error}</p> : null}
        {picks.length ? (
          <ol className="grid gap-2">
            {picks.map(({ group, index, title, version }, rank) => {
              const target = `change-${group}-${index}`;
              return (
                <li key={target}>
                  <a
                    href={`#${target}`}
                    className="flex min-h-11 flex-wrap items-center gap-2 underline underline-offset-4"
                    onClick={() => {
                      const details = document.getElementById(target);
                      if (details instanceof HTMLDetailsElement) {
                        details.open = true;
                        details.querySelector("summary")?.focus({ preventScroll: true });
                      }
                    }}
                  >
                    <span>{rank + 1}. {t(group)} · {t("version", { n: version ?? 0 })}</span>
                    <bdi lang="fa" dir="rtl">{title}</bdi>
                  </a>
                </li>
              );
            })}
          </ol>
        ) : null}
      </div>
    </section>
  );
}

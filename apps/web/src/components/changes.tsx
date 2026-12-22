import { Alert } from "@resana/ui/alert";
import { Button } from "@resana/ui/button";
import { GitCompareArrows } from "lucide-react";
import { getLocale, getTranslations } from "next-intl/server";
import { call } from "@/lib/api/raw";
import { formatter } from "@/lib/format";
import type { ChangeLine, Changes } from "@/lib/types";
import { AppLink } from "./app-link";
import { ChangeHighlights } from "./change-highlights";
import { SelectField } from "./form-field";
import { Disclosure, Section } from "./parts";
import { Status } from "./status";

const number = (value: string | string[] | undefined) => (typeof value === "string" && /^\d{1,4}$/.test(value) ? value : undefined);

/** Two versions of the contract line by line. The text is Persian, so both columns read from the right. */
export async function ContractChanges({ id, query }: { id: string; query: Record<string, string | string[] | undefined> }) {
  const t = await getTranslations("changes");
  const f = formatter(await getLocale());
  const { data, response } = await call<Changes>("GET", `/v1/cases/${id}/changes`, { query: { before: number(query.before), after: number(query.after) } });
  if (!data) return <Alert tone="info">{t(response.status === 409 ? "wait" : "wrong")}</Alert>;
  const options = data.versions.map((version) => ({ value: String(version), label: t("version", { n: f.number(version) }) }));
  // lines that stayed the same fold together between the changes
  const groups: ChangeLine[][] = [];
  for (const line of data.lines) {
    const last = groups.at(-1);
    if (last && line.kind === "same" && last[0]?.kind === "same") last.push(line);
    else groups.push([line]);
  }
  return (
    <Section icon={<GitCompareArrows />} title={t("title")} description={t("body")}>
      <form className="flex flex-wrap items-end gap-3">
        <input type="hidden" name="view" value="documents" />
        <SelectField name="before" label={t("before")} defaultValue={String(data.before)} options={options} className="min-w-32" />
        <SelectField name="after" label={t("after")} defaultValue={String(data.after)} options={options} className="min-w-32" />
        <Button type="submit" variant="outline">
          <GitCompareArrows aria-hidden /> {t("show")}
        </Button>
      </form>
      <p className="text-sm" data-changes={data.counts.changed + data.counts.added + data.counts.removed}>
        {t("counts", { changed: f.number(data.counts.changed), added: f.number(data.counts.added), removed: f.number(data.counts.removed) })}
      </p>
      {data.before_review_id && data.after_review_id && data.new_findings.length + data.resolved.length >= 2 ? (
        <ChangeHighlights
          key={`${data.before_review_id}-${data.after_review_id}`}
          id={id}
          pair={{ before: data.before, after: data.after, before_review_id: data.before_review_id, after_review_id: data.after_review_id }}
          labels={(["new_findings", "resolved"] as const).flatMap((group) =>
            data[group].map((item, index) => ({ group, index, title: item.title, version: item.evidence?.[0]?.version })),
          )}
        />
      ) : null}
      {data.resolved.length || data.new_findings.length ? (
        <div className={data.resolved.length && data.new_findings.length ? "grid gap-4 md:grid-cols-2" : "grid gap-4"}>
          {(["resolved", "new_findings"] as const).map((key) =>
            data[key].length ? (
              <div key={key} className="grid content-start gap-2 rounded-card border border-line p-4 text-sm" data-findings={key}>
                <h3 className="font-medium">{t(key)}</h3>
                <ul lang="fa" dir="rtl" className="grid items-start gap-3 [grid-template-columns:repeat(auto-fit,minmax(min(100%,22rem),1fr))]">
                  {data[key].map((finding, i) => (
                    <li key={i} className="flex min-w-0 flex-wrap items-center gap-2">
                      <Status value={finding.severity} />
                      {finding.title}
                      <span className="text-muted">{finding.citation}</span>
                      {finding.evidence?.length ? (
                        <details id={`change-${key}-${i}`} className="basis-full scroll-mt-24 rounded-control border border-line px-3 py-2 target:ring-2 target:ring-current">
                          <summary className="cursor-pointer font-medium" dir="auto">{t("source")}</summary>
                          {finding.evidence.map((source, index) => (
                            <figure key={index} className="mt-3 grid gap-1" data-evidence-version={source.version}>
                              <figcaption className="text-muted" dir="auto">
                                {t("version", { n: f.number(source.version) })} · <bdi>{source.label}</bdi>
                              </figcaption>
                              <blockquote className="whitespace-pre-wrap border-s-2 border-line ps-3 [overflow-wrap:anywhere]">{source.text}</blockquote>
                            </figure>
                          ))}
                        </details>
                      ) : null}
                    </li>
                  ))}
                </ul>
              </div>
            ) : null,
          )}
        </div>
      ) : null}
      <div className="grid gap-3">
        {groups.map((group, index) => {
          const [line] = group;
          if (!line) return null;
          if (line.kind === "same") {
            return (
              <Disclosure key={index} title={t("same", { n: f.number(group.length) })}>
                <ul lang="fa" dir="rtl" className="grid gap-2 text-sm text-muted">
                  {group.map((one, n) => (
                    <li key={n}>{one.after?.parts.map((part) => part.text).join(" ")}</li>
                  ))}
                </ul>
              </Disclosure>
            );
          }
          return (
            <article key={index} dir="rtl" lang="fa" className="grid gap-px overflow-hidden rounded-card border border-line bg-line text-sm md:grid-cols-2" data-line={line.kind}>
              <Side side={line.before} label={t("version", { n: f.number(data.before) })} empty={t("notThere")} removed />
              <Side side={line.after} label={t("version", { n: f.number(data.after) })} empty={t("gone")} />
            </article>
          );
        })}
      </div>
      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4 text-sm">
        <p className="max-w-prose text-muted">{t("reviewHint")}</p>
        <AppLink className="font-medium underline underline-offset-4" href={`/cases/${id}?view=share`}>{t("askReviewer")}</AppLink>
      </div>
    </Section>
  );
}

function Side({ side, label, empty, removed = false }: { side: ChangeLine["before"]; label: string; empty: string; removed?: boolean }) {
  const Mark = removed ? "del" : "ins";
  return (
    <div className="grid content-start gap-1 bg-surface p-4">
      <p className="text-muted" dir="auto">{label}{side?.label ? <> · <bdi>{side.label}</bdi></> : null}</p>
      {side ? (
        <p>
          {side.parts.map((part, index) =>
            part.changed ? (
              <span key={index}>
                <Mark className={removed ? "rounded bg-surface-2 px-1 line-through" : "rounded bg-surface-2 px-1 font-semibold no-underline"}>{part.text}</Mark>{" "}
              </span>
            ) : (
              <span key={index}>{part.text} </span>
            ),
          )}
        </p>
      ) : (
        <p className="text-muted">{empty}</p>
      )}
    </div>
  );
}

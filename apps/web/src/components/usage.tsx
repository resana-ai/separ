import { Progress } from "@resana/ui/progress";
import { useLocale, useTranslations } from "next-intl";
import { formatter } from "@/lib/format";

/** What is left of this month's limit; says plainly when it is used up. */
export function UsageLine({ used, limit, kind }: { used: number; limit: number | null; kind: "reviews" | "questions" }) {
  const t = useTranslations("usage");
  const f = formatter(useLocale());
  if (limit === null) return null;
  return (
    <div className="grid gap-2">
      <Progress
        size="sm"
        label={t(kind)}
        value={limit ? (used / limit) * 100 : 100}
        valueText={t("of", { used: f.number(Math.min(used, limit)), limit: f.number(limit) })}
      />
      {used >= limit ? <p className="text-sm text-muted">{t("full")}</p> : null}
    </div>
  );
}

import { Badge, type BadgeTone } from "@resana/ui/badge";
import { useTranslations } from "next-intl";

const TONES: Record<string, BadgeTone> = {
  queued: "info",
  running: "info",
  completed: "product",
  failed: "danger",
  requested: "warning",
  confirmed: "product",
  pending: "warning",
  verified: "product",
  rejected: "danger",
  suspended: "danger",
  draft: "warning",
  published: "product",
  active: "product",
  conflict: "danger",
  high_risk: "danger",
  ambiguous: "warning",
  info: "info",
};

/** A status as a badge with its Persian or English label; waiting is a warning, an ending is neutral. */
export function Status({ value }: { value: string }) {
  const t = useTranslations("status");
  return (
    <Badge tone={TONES[value] ?? "neutral"} dot>
      {t.has(value) ? t(value) : value}
    </Badge>
  );
}

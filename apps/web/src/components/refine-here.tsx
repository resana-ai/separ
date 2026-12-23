"use client";

import { RefineFor } from "@resana/ui/refine";
import { useLocale } from "next-intl";

/** The refiner under a text of the surrounding form. Its route keeps amounts, quotations and articles as they are. */
export function RefineHere({ target, field, surface, facts }: { target: string; field: string; surface: string; facts?: Record<string, unknown> }) {
  return (
    <RefineFor
      product="separ"
      surface={surface}
      locale={useLocale() === "en" ? "en" : "fa"}
      target={target}
      field={field}
      facts={facts}
      actions={["clearer", "shorten", "formal", "friendly", "fix"]}
      endpoint="/api/guarded"
    />
  );
}

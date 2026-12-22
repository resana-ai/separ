"use client";

import type { ReactNode } from "react";

/** Native Tab can stop with part of a link still clipped by a wide table. */
export function ComparisonRegion({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div
      role="region"
      aria-label={label}
      tabIndex={0}
      className="overflow-x-auto rounded-card border border-line bg-surface [&_a]:scroll-m-2 [&_a]:scroll-mt-20"
      onFocus={({ target }) => {
        if (target.matches("a:focus-visible")) {
          target.scrollIntoView({ block: "nearest", inline: "nearest", behavior: "instant" });
        }
      }}
    >
      {children}
    </div>
  );
}

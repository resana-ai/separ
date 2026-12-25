import { render, screen } from "@testing-library/react";
import type { ComponentProps } from "react";
import { expect, it, vi } from "vitest";
import { ViewTabs } from "./view-tabs";

vi.mock("@/i18n/navigation", () => ({ Link: (props: ComponentProps<"a">) => <a {...props} /> }));

it.each(["en", "fa"] as const)("keeps all ten shared document versions visible with named links in %s", (lang) => {
  const values = ["", ...Array.from({ length: 10 }, (_, n) => `version-${n + 1}`)];
  const labels = lang === "en"
    ? ["Review", ...Array.from({ length: 10 }, (_, n) => `Document ${n + 1}`)]
    : ["بررسی", ...Array.from({ length: 10 }, (_, n) => `سند ${n + 1}`)];
  const items = values.map((value, i) => ({ value, label: labels[i]!, href: `/view?tab=${value}` }));
  render(<ViewTabs label="Views" items={items} current="version-10" />);
  expect(screen.getByRole("navigation").classList.contains("flex-wrap")).toBe(true);
  expect(screen.getAllByRole("link")).toHaveLength(items.length);
  for (const { label, value, href } of items) {
    const link = screen.getByRole("link", { name: label });
    expect(link.getAttribute("href")).toBe(href);
    expect(link.getAttribute("aria-current")).toBe(value === "version-10" ? "page" : null);
    const icon = link.querySelector("svg");
    expect(icon?.getAttribute("aria-hidden")).toBe("true");
    if (value === "version-10") expect(icon?.getAttribute("class")).toContain("file-text");
  }
});

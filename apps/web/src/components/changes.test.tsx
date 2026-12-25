import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createTranslator, NextIntlClientProvider } from "next-intl";
import { describe, expect, it, vi } from "vitest";
import en from "@/i18n/messages/en.json";
import fa from "@/i18n/messages/fa.json";
import { ContractChanges } from "./changes";
import { ChangeHighlights } from "./change-highlights";

const { server } = vi.hoisted(() => ({ server: { locale: "en" as "en" | "fa" } }));
const select = vi.hoisted(() => vi.fn());
vi.mock("@/lib/change-highlights", () => ({ prioritizeChanges: select }));
vi.mock("@/i18n/navigation", () => ({ Link: "a" }));
vi.mock("next-intl/server", () => ({
  getLocale: async () => server.locale,
  getTranslations: async () => createTranslator({ locale: server.locale, messages: server.locale === "en" ? en : fa, namespace: "changes" }),
}));
vi.mock("@/lib/api/raw", () => ({
  call: async () => ({
    data: {
      versions: [1, 2], before: 1, after: 2,
      counts: { changed: 1, added: 0, removed: 0, same: 0 },
      lines: [{
        kind: "changed",
        before: { label: "بند ۱", parts: [{ text: "۶ ماه", changed: true }] },
        after: { label: "بند ۳", parts: [{ text: "یک ماه", changed: true }] },
      }],
      resolved: [{ title: "دوره", citation: "مدت", severity: "high_risk", evidence: [{ version: 1, label: "بند ۱", text: "دوره آزمایشی ۶ ماه است." }] }],
      new_findings: [],
    },
  }),
}));

describe("Contract evidence", () => {
  it.each(["en", "fa"] as const)("prioritizes only on request and reveals the cited version in %s", async (locale) => {
    const messages = locale === "en" ? en : fa;
    const pair = { before: 1, after: 2, before_review_id: "one", after_review_id: "two" };
    const labels = [
      { group: "resolved" as const, index: 0, title: "زمان", version: 1 },
      { group: "new_findings" as const, index: 0, title: "دوره", version: 2 },
    ];
    select.mockReset();
    select.mockResolvedValueOnce({ ok: true, data: { items: [labels[0], labels[0]] } });
    select.mockResolvedValueOnce({ ok: true, data: { items: [labels[1], labels[0]] } });
    render(
      <NextIntlClientProvider messages={messages} locale={locale} timeZone="Asia/Tehran">
        <ChangeHighlights id="case" pair={pair} labels={labels} />
        <details id="change-new_findings-0"><summary>Evidence</summary><p>Original clause</p></details>
      </NextIntlClientProvider>,
    );
    expect(select).not.toHaveBeenCalled();
    expect(screen.getByText("Original clause")).not.toBeVisible();
    const choose = screen.getByRole("button", { name: messages.changes.prioritize });
    await userEvent.click(choose);
    expect(select).toHaveBeenCalledWith("case", pair);
    expect(screen.getByText(messages.changes.unavailable)).toBeVisible();
    expect(screen.queryByRole("link")).toBeNull();
    await userEvent.click(choose);
    const focus = screen.getByRole("link", { name: /دوره/ });
    expect(focus).toHaveAttribute("href", "#change-new_findings-0");
    await userEvent.click(focus);
    expect(screen.getByText("Original clause")).toBeVisible();
  });

  it.each(["en", "fa"] as const)("keeps original text, version and a route to review in %s", async (locale) => {
    server.locale = locale;
    const messages = locale === "en" ? en : fa;
    const subject = await ContractChanges({ id: "mine", query: {} });
    const { container } = render(<NextIntlClientProvider messages={messages} locale={locale} timeZone="Asia/Tehran">{subject}</NextIntlClientProvider>);
    expect(container.querySelector("del")).toHaveTextContent("۶ ماه");
    expect(container.querySelector("ins")).toHaveTextContent("یک ماه");
    await userEvent.click(screen.getByText(messages.changes.source));
    const quote = screen.getByText("دوره آزمایشی ۶ ماه است.");
    expect(quote).toBeVisible();
    expect(quote.closest("figure")).toHaveAttribute("data-evidence-version", "1");
    expect(screen.getByRole("link", { name: messages.changes.askReviewer })).toHaveAttribute("href", "/cases/mine?view=share");
  });
});

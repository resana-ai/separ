import { screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { renderUI } from "@/test/intl";
import { DateField } from "./form-field";

vi.mock("@/lib/confirmed-holidays.json", () => ({ default: {} }));

it.each([
  ["en", "1406", "hasn’t been verified"],
  ["fa", "۱۴۰۶", "هنوز تأیید نشده"],
] as const)("distinguishes an unverified year without changing a chosen date in %s", (locale, year, notice) => {
  const { container } = renderUI(
    <form><DateField label="Session" name="date" defaultValue="2027-04-20" /></form>,
    locale,
  );
  expect(screen.getByRole("status")).toHaveTextContent(year);
  expect(screen.getByRole("button")).toHaveAccessibleDescription(expect.stringContaining(notice));
  expect(new FormData(container.querySelector("form")!).get("date")).toBe("2027-04-20");
});

it("does not turn a letter date into a consultation warning", () => {
  renderUI(<DateField label="Date" name="written_on" defaultValue="2027-04-20" />, "en");
  expect(screen.queryByRole("status")).toBeNull();
});

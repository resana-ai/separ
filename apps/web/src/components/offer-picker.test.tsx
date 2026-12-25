import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { OfferChoices, OfferPicker } from "./offer-picker";
import { PrivateHistory } from "./private-history";

vi.mock("next-intl", () => ({ useLocale: () => "en", useTranslations: () => (key: string) => key }));

const current = [{ id: "one", title: "First title" }, { id: "two", title: "Second title" }];
const older = [{ id: "three", title: "Third title" }, { id: "four", title: "Fourth title" }, { id: "five", title: "Fifth title" }];

it("retains distinct offers across browsing, filtering and clearing, and submits at most four IDs", async () => {
  const search = vi.fn(async (q: string, cursor: string | null) => {
    const items = q ? older.slice(-1) : cursor ? older : current;
    return { count: items.length, content: <OfferChoices items={items} />, next: !cursor && !q ? "two" : undefined };
  });
  render(
    <OfferPicker initial={current.slice(0, 1)}>
      <PrivateHistory initialNext="two" label="Offers" hint="Title" searchAction={search}>
        <OfferChoices items={current} />
      </PrivateHistory>
    </OfferPicker>,
  );
  const compare = screen.getByRole("button", { name: "compare" });
  expect(compare).toBeDisabled();
  const box = (name: string) => screen.getByRole("checkbox", { name });
  fireEvent.click(box("Second title"));
  expect(compare).toBeEnabled();
  fireEvent.click(screen.getByRole("button", { name: "Next page" }));
  await screen.findByText("Third title");
  expect(search).toHaveBeenCalledWith("", "two");
  fireEvent.click(box("Third title"));
  fireEvent.click(box("Fourth title"));
  expect(box("Fifth title")).toBeDisabled();
  fireEvent.click(screen.getByRole("button", { name: "Remove from comparison, First title" }));
  fireEvent.change(screen.getByRole("searchbox"), { target: { value: "Fifth" } });
  fireEvent.submit(screen.getByRole("search"));
  await screen.findByRole("checkbox", { name: "Fifth title" });
  fireEvent.click(box("Fifth title"));
  fireEvent.click(screen.getByRole("button", { name: "Clear search" }));
  expect(box("Second title")).toBeChecked();
  expect(box("First title")).toBeDisabled();
  expect(Array.from(new FormData(compare.closest("form")!).entries())).toEqual(
    ["two", "three", "four", "five"].map((id) => ["case_id", id]),
  );
});

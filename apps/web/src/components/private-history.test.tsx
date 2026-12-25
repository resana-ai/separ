import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { PrivateHistory } from "./private-history";

vi.mock("next-intl", () => ({ useLocale: () => "en" }));

function submit(query: string) {
  const input = screen.getByRole("searchbox");
  fireEvent.change(input, { target: { value: query } });
  fireEvent.submit(screen.getByRole("search"));
}

it("sends a private query explicitly and uses the result cursor for navigation", async () => {
  const search = vi.fn(async (_query: string, cursor: string | null) =>
    cursor ? { count: 1, content: "Older item" } : { count: 1, content: "Newer item", next: "row-2" });
  render(<PrivateHistory label="All questions" hint="Topic" searchAction={search}>Initial</PrivateHistory>);
  const url = location.href;
  const input = screen.getByRole("searchbox");
  expect(input).not.toHaveAttribute("name");
  expect(input).toHaveAttribute("autocomplete", "off");
  expect(screen.getByRole("search")).toHaveAttribute("method", "post");
  fireEvent.change(input, { target: { value: "private words" } });
  expect(search).not.toHaveBeenCalled();
  submit("  private words  ");
  await screen.findByText("Newer item");
  fireEvent.click(screen.getByRole("button", { name: "Next page" }));
  await screen.findByText("Older item");
  fireEvent.click(screen.getByRole("button", { name: "Previous page" }));
  await screen.findByText("Newer item");
  expect(search.mock.calls).toEqual([["private words", null], ["private words", "row-2"], ["private words", null]]);
  expect(location.href).toBe(url);
  fireEvent.click(screen.getByRole("button", { name: "Clear search" }));
  expect(input).toHaveValue("");
  expect(screen.getByText("Initial")).toBeInTheDocument();
});

it("re-reads a refreshed page after mutation and distinguishes empty history from failure", async () => {
  const search = vi.fn()
    .mockResolvedValueOnce({ count: 1, content: "Stale" })
    .mockResolvedValueOnce({ count: 0, content: null })
    .mockRejectedValueOnce(new Error("network"));
  const view = (child: string) => <PrivateHistory label="All questions" hint="Topic" searchAction={search}>{child}</PrivateHistory>;
  const { rerender } = render(view("first"));
  submit("کیان");
  await screen.findByText("Stale");
  rerender(view("refreshed"));
  await screen.findByText(/No matches/);
  expect(screen.queryByText("Stale")).toBeNull();
  submit("کیان");
  await screen.findByRole("alert");
  fireEvent.click(screen.getByRole("button", { name: "Clear search" }));
  expect(screen.getByText("refreshed")).toBeInTheDocument();
});

it("discards a response arriving after clearing or leaving the page", async () => {
  let finish: () => void = () => {};
  const pending = vi.fn(() => new Promise<{ count: number; content: string }>((resolve) => {
    finish = () => resolve({ count: 1, content: "Old result" });
  }));
  render(<PrivateHistory label="All questions" hint="Topic" searchAction={pending}>Initial</PrivateHistory>);
  submit("   ");
  expect(pending).not.toHaveBeenCalled();
  submit("۱");
  await waitFor(() => expect(pending).toHaveBeenCalledTimes(1));
  fireEvent(window, new Event("pagehide"));
  await act(async () => finish());
  expect(screen.getByRole("searchbox")).toHaveValue("");
  expect(screen.queryByText("Old result")).toBeNull();
  expect(screen.getByText("Initial")).toBeInTheDocument();
});

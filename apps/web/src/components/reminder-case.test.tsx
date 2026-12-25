import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { ReminderCase } from "./reminder-case";

vi.mock("next-intl", () => ({
  useLocale: () => "en",
  useTranslations: () => (key: string) => key === "case" ? "Case" : "No case",
}));
vi.mock("./action-form", () => ({ useFieldError: () => undefined }));

const first = { items: [{ id: "a", title: "Recent" }], next_cursor: "a" };
const older = { items: [{ id: "b", title: "Private title" }] };

it("searches only on request, keeps the chosen ID on clear, and resets on successful save", async () => {
  const find = vi.fn().mockResolvedValue(older);
  const submit = vi.fn();
  render(<form onSubmit={submit}><ReminderCase first={first} findAction={find} /></form>);
  const input = screen.getByRole("searchbox");
  const list = screen.getByRole("combobox", { name: "Case" });
  expect(input).not.toHaveAttribute("name");
  expect(input).toHaveAttribute("autocomplete", "off");
  fireEvent.change(input, { target: { value: "Private title" } });
  expect(find).not.toHaveBeenCalled();
  fireEvent.keyDown(input, { key: "Enter" });
  await screen.findByRole("option", { name: "Private title" });
  expect(submit).not.toHaveBeenCalled();
  expect(list).toHaveFocus();
  expect(find).toHaveBeenCalledWith("Private title", null);
  fireEvent.change(list, { target: { value: "b" } });
  fireEvent.click(screen.getByRole("button", { name: "Clear case search" }));
  expect(screen.getByRole("status")).toHaveTextContent("Previous selection kept");
  const form = list.closest("form")!;
  expect([...new FormData(form).entries()]).toEqual([["case_id", "b"]]);
  form.addEventListener("reset", (event) => event.preventDefault(), { once: true });
  await act(async () => form.reset());
  expect(list).toHaveValue("b");
  await act(async () => form.reset());
  expect(list).toHaveValue("");
});

it("pages in both directions without submitting the reminder and ignores late results", async () => {
  let resolve = (_: typeof older) => {};
  const find = vi.fn().mockResolvedValueOnce(older).mockResolvedValueOnce(first)
    .mockImplementationOnce(() => new Promise((done) => { resolve = done; }));
  render(<ReminderCase first={first} findAction={find} />);
  fireEvent.click(screen.getByRole("button", { name: "Next cases" }));
  await screen.findByRole("option", { name: "Private title" });
  fireEvent.click(screen.getByRole("button", { name: "Previous cases" }));
  await screen.findByRole("option", { name: "Recent" });
  expect(find.mock.calls).toEqual([["", "a"], ["", null]]);
  const input = screen.getByRole("searchbox");
  fireEvent.change(input, { target: { value: "old" } });
  fireEvent.click(screen.getByRole("button", { name: "Find cases" }));
  await waitFor(() => expect(find).toHaveBeenCalledTimes(3));
  fireEvent.keyDown(input, { key: "Escape" });
  await act(async () => resolve(older));
  expect(input).toHaveValue("");
  expect(screen.queryByRole("option", { name: "Private title" })).toBeNull();
});

it("preserves selection on empty results and errors", async () => {
  const find = vi.fn().mockResolvedValueOnce({ items: [] }).mockResolvedValueOnce(null);
  render(<ReminderCase first={first} findAction={find} />);
  fireEvent.change(screen.getByRole("combobox"), { target: { value: "a" } });
  fireEvent.change(screen.getByRole("searchbox"), { target: { value: "unknown" } });
  fireEvent.click(screen.getByRole("button", { name: "Find cases" }));
  await screen.findByText(/No matching cases/);
  fireEvent.click(screen.getByRole("button", { name: "Find cases" }));
  await screen.findByText(/Could not load cases/);
  expect(screen.getByRole("combobox")).toHaveValue("a");
});

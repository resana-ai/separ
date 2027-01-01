import { UIProvider } from "@resana/ui/provider";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { describe, expect, it, vi } from "vitest";
import en from "@/i18n/messages/en.json";
import fa from "@/i18n/messages/fa.json";
import type { Letter } from "@/lib/types";
import { ActionForm } from "./action-form";

const send = vi.hoisted(() => vi.fn());
const refresh = vi.hoisted(() => vi.fn());
vi.mock("@/lib/mutations", () => ({ sendLetter: send }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh }) }));

import { LetterText, SendLetter } from "./send-letter";

const letter = { id: "l1", review_id: "a".repeat(64), kind: "offer_reply", text: "درخواست بازنگری دارم.", sent: [] } as unknown as Letter;

describe.each(["fa", "en"] as const)("sending a letter (%s)", (locale) => {
  const t = { fa, en }[locale].letters;
  const show = (one: Letter) =>
    render(
      <NextIntlClientProvider locale={locale} messages={{ fa, en }[locale]} timeZone="Asia/Tehran">
        <SendLetter letter={one} email="sara@example.test" />
      </NextIntlClientProvider>,
    );

  it("follows the draft language while editing without changing the text or sending it", async () => {
    send.mockReset();
    const user = userEvent.setup();
    const { container } = render(
      <NextIntlClientProvider locale={locale} messages={{ fa, en }[locale]} timeZone="Asia/Tehran">
        <LetterText kind="offer_reply" text={letter.text} />
      </NextIntlClientProvider>,
    );
    const draft = container.querySelector<HTMLTextAreaElement>("[data-letter=offer_reply]")!;
    expect(draft).toHaveAttribute("lang", "fa");
    expect(draft).toHaveAttribute("dir", "auto");
    expect(draft).toHaveValue(letter.text);
    await user.clear(draft);
    expect(draft).not.toHaveAttribute("lang");
    const text = "2026-12-28\nPlease confirm the start date.";
    await user.type(draft, text);
    expect(draft).toHaveAttribute("lang", "en");
    expect(draft).toHaveValue(text);
    await user.clear(draft);
    await user.type(draft, "۱۴۰۵، درخواست بازنگری دارم.");
    expect(draft).toHaveAttribute("lang", "fa");
    expect(send).not.toHaveBeenCalled();
  });

  it("previews edited English as English even on the Persian interface", async () => {
    send.mockReset();
    const user = userEvent.setup();
    const text = "Could you confirm the agreed hours?";
    show({ ...letter, text });
    await user.type(screen.getByLabelText(new RegExp(t.to)), "hr@aban.test");
    await user.click(screen.getByRole("button", { name: t.review }));
    const message = screen.getByText(text);
    expect(message).toHaveAttribute("lang", "en");
    expect(message).toHaveAttribute("dir", "auto");
    await user.keyboard("{Escape}");
    expect(send).not.toHaveBeenCalled();
  });

  it("validates first, then returns to Review after Escape or Cancel without sending", async () => {
    send.mockReset();
    const user = userEvent.setup();
    show(letter);
    const review = screen.getByRole("button", { name: t.review });
    const recipient = screen.getByLabelText(new RegExp(t.to));
    await user.click(review);
    expect(screen.queryByRole("alertdialog")).toBeNull();
    await user.type(recipient, "hr@aban.test");
    await user.click(review);
    const cancel = screen.getByRole("button", { name: t.sendCancel });
    expect(cancel).toHaveFocus();
    await user.keyboard("{Escape}");
    await waitFor(() => expect(review).toHaveFocus());
    expect(recipient).toHaveValue("hr@aban.test");
    await user.keyboard("{Enter}");
    expect(screen.getByRole("alertdialog")).toHaveTextContent("hr@aban.test");
    await user.click(screen.getByRole("button", { name: t.sendCancel }));
    await waitFor(() => expect(review).toHaveFocus());
    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(send).not.toHaveBeenCalled();
  });

  it("copies the visible draft and keeps writing done after Save through the server refresh", async () => {
    send.mockReset();
    const user = userEvent.setup();
    let finish!: () => void;
    const pending = new Promise<void>((resolve) => { finish = resolve; });
    const save = vi.fn(async (data: FormData) => {
      await pending;
      return { ok: true as const, data: data.get("text") };
    });
    const editor = (text: string) => (
      <NextIntlClientProvider locale={locale} messages={{ fa, en }[locale]} timeZone="Asia/Tehran">
        <UIProvider locale={locale}>
          <ActionForm action={save} keep>
            <LetterText kind="offer_reply" text={text} />
          </ActionForm>
        </UIProvider>
      </NextIntlClientProvider>
    );
    const { rerender } = render(editor(letter.text));
    const field = screen.getByRole("textbox");
    const first = "Please confirm the start date.";
    const next = "تاریخ شروع و ساعت کاری را تأیید کنید.";
    fireEvent.change(field, { target: { value: first } });
    await user.click(screen.getByRole("button", { name: t.save }));
    expect(save.mock.calls[0]?.[0].get("text")).toBe(first);
    fireEvent.change(field, { target: { value: next } });
    await act(async () => finish());
    rerender(editor(first));
    expect(field).toHaveValue(next);
    expect(screen.getByText(t.unsaved)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: locale === "en" ? "Copy" : "کپی" }));
    expect(await navigator.clipboard.readText()).toBe(next);
    expect(send).not.toHaveBeenCalled();
    expect(save).toHaveBeenCalledOnce();
    rerender(editor(next));
    expect(screen.queryByText(t.unsaved)).toBeNull();
    rerender(editor("A later saved letter"));
    expect(field).toHaveValue("A later saved letter");
  });

  it("shows the address and the text, and sends only after the person agrees", async () => {
    refresh.mockClear();
    send.mockReset().mockResolvedValue({ ok: true, data: {
      ...letter,
      sent: [{ to: "hr@aban.test", review_id: letter.review_id, at: "2026-12-23T08:00:00Z" }],
    } });
    const user = userEvent.setup();
    show(letter);
    await user.type(screen.getByLabelText(new RegExp(t.to)), "hr@aban.test");
    await user.click(screen.getByRole("button", { name: t.review }));
    const dialog = screen.getByRole("alertdialog");
    expect(dialog).toHaveTextContent("hr@aban.test");
    expect(dialog).toHaveTextContent("sara@example.test");
    expect(dialog).toHaveTextContent(letter.text);
    expect(screen.getByText(letter.text)).toHaveAttribute("lang", "fa");
    expect(send).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button", { name: t.sendNow }));
    await waitFor(() => expect(send).toHaveBeenCalledOnce());
    expect(refresh).toHaveBeenCalledOnce();
    expect(screen.queryByRole("alert")).toBeNull();
    expect(Object.fromEntries(send.mock.calls[0]![0] as FormData)).toEqual({ id: "l1", review_id: letter.review_id, to: "hr@aban.test", reply_to: "sara@example.test", subject: t.mailSubjects.offer_reply });
  });

  it.each(["interruption", "another version", "another recipient", "missing result"])("asks the person to check an uncertain send after %s", async (cause) => {
    refresh.mockClear();
    send.mockReset();
    if (cause === "interruption") send.mockRejectedValueOnce(new Error("disconnected"));
    else if (cause === "missing result") send.mockResolvedValueOnce({ ok: true, data: {} });
    else send.mockResolvedValueOnce({ ok: true, data: { ...letter, sent: [{
      to: cause === "another recipient" ? "other@aban.test" : "hr@aban.test",
      review_id: cause === "another version" ? "b".repeat(64) : letter.review_id,
      at: "2026-12-23T08:00:00Z",
    }] } });
    const user = userEvent.setup();
    show(letter);
    const recipient = screen.getByLabelText(new RegExp(t.to));
    const subject = screen.getByLabelText(new RegExp(t.mailSubject));
    await user.type(recipient, "hr@aban.test");
    await user.clear(subject);
    await user.type(subject, "About the start date");
    await user.click(screen.getByRole("button", { name: t.review }));
    await user.click(screen.getByRole("button", { name: t.sendNow }));
    expect(await screen.findByRole("alert")).toHaveTextContent(t.sendUncertain);
    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(recipient).toHaveValue("hr@aban.test");
    expect(subject).toHaveValue("About the start date");
    expect(refresh).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button", { name: t.reload }));
    expect(refresh).toHaveBeenCalledOnce();
    await user.click(screen.getByRole("button", { name: t.review }));
    expect(screen.getByRole("alertdialog")).toHaveTextContent("About the start date");
    await user.click(screen.getByRole("button", { name: t.sendCancel }));
    expect(send).toHaveBeenCalledOnce();
  });

  it("prevents a second send until the newer version is reviewed", async () => {
    send.mockReset().mockResolvedValue({ok:false, error:{status:409, code:"letter_changed", title:"stale"}});
    const user = userEvent.setup();
    show(letter);
    await user.type(screen.getByLabelText(new RegExp(t.to)), "hr@aban.test");
    await user.click(screen.getByRole("button", { name: t.review }));
    await user.click(screen.getByRole("button", { name: t.sendNow }));
    expect(await screen.findByRole("alert")).toHaveTextContent(t.changed);
    expect(screen.getByRole("button", {name:t.reload})).toBeEnabled();
    expect(screen.getByRole("button", {name:t.review})).toBeDisabled();
    expect(send).toHaveBeenCalledOnce();
  });

  it("starts with the address and the subject an assistant put after the # of the link", () => {
    window.location.hash = new URLSearchParams({ to: "hr@aban.test", subject: "دربارهٔ پیشنهاد", id: "other" }).toString();
    const { container } = show(letter);
    window.location.hash = "";
    expect(Object.fromEntries(new FormData(container.querySelector("form")!))).toEqual({ id: "l1", to: "hr@aban.test", reply_to: "sara@example.test", subject: "دربارهٔ پیشنهاد" });
    expect(screen.queryByRole("alertdialog")).toBeNull();
  });

  it("does not claim that a letter arrived when Core did not say so", () => {
    const { container } = show({ ...letter, sent: [{ to: "hr@aban.test", at: "2026-12-23T08:00:00Z", status: null }] });
    expect(container.querySelector("[data-sent=unknown]")).toHaveTextContent("hr@aban.test");
    expect(container.querySelector("[data-sent=unknown]")).toHaveTextContent(t.previous);
  });
});

import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { describe, expect, it, vi } from "vitest";
import en from "@/i18n/messages/en.json";
import fa from "@/i18n/messages/fa.json";
import type { Letter } from "@/lib/types";

const send = vi.hoisted(() => vi.fn());
vi.mock("@/lib/mutations", () => ({ sendLetter: send }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh: vi.fn() }) }));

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

  it("shows the address and the text, and sends only after the person agrees", async () => {
    send.mockReset().mockResolvedValue({ ok: true });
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
    expect(Object.fromEntries(send.mock.calls[0]![0] as FormData)).toEqual({ id: "l1", review_id: letter.review_id, to: "hr@aban.test", reply_to: "sara@example.test", subject: t.mailSubjects.offer_reply });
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

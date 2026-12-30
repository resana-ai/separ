"use client";

import { Button } from "@resana/ui/button";
import { ConfirmDialog } from "@resana/ui/dialog";
import { toast } from "@resana/ui/toast";
import { Mail, Send } from "lucide-react";
import { useRouter } from "next/navigation";
import { useLocale, useTranslations } from "next-intl";
import { useEffect, useRef, useState } from "react";
import { formatter } from "@/lib/format";
import { sendLetter } from "@/lib/mutations";
import type { Letter } from "@/lib/types";
import { AreaField, TextField } from "./form-field";
import { Section } from "./parts";

// Templates start in Persian. A person can replace the text in either language,
// independently of the interface, or start a message with a date or a quotation.
function draftLanguage(text: string) {
  const first = text.match(/\p{Letter}/u)?.[0];
  if (first && /\p{Script=Arabic}/u.test(first)) return "fa";
  if (first && /\p{Script=Latin}/u.test(first)) return "en";
  return undefined;
}

export function LetterText({ text, kind }: Pick<Letter, "text" | "kind">) {
  const t = useTranslations("letters");
  const [language, setLanguage] = useState(() => draftLanguage(text));
  return (
    <AreaField name="text" label={t("text")} defaultValue={text} rows={18} required maxLength={8000}
      lang={language} dir="auto" data-letter={kind}
      onInput={(event) => setLanguage(draftLanguage(event.currentTarget.value))} />
  );
}

/** Sends the saved letter by e-mail. The person sees the address, the subject and the text, and agrees, before it goes. */
export function SendLetter({ letter, email }: { letter: Letter; email?: string | null }) {
  const t = useTranslations("letters");
  const f = formatter(useLocale());
  const router = useRouter();
  const [ready, setReady] = useState<{ form: FormData; text: string } | null>(null);
  const [expired, setExpired] = useState<string | null>(null);
  const [sending, setSending] = useState(false);
  const form = useRef<HTMLFormElement>(null);
  // an assistant may bring the person here with the address and the subject filled in, after the # of the link
  useEffect(() => {
    const given = new URLSearchParams(window.location.hash.slice(1));
    for (const name of ["to", "subject"]) {
      const [input, value] = [form.current?.elements.namedItem(name), given.get(name)];
      if (value && input instanceof HTMLInputElement) input.value = value;
    }
  }, []);
  const last = letter.sent.at(-1);
  const stale = !letter.review_id || expired === letter.review_id;
  const send = async () => {
    if (!ready || sending) return;
    if (ready.form.get("review_id") !== letter.review_id) {
      setReady(null);
      toast({ title: t("changed"), tone: "danger" });
      return;
    }
    setSending(true);
    const result = await sendLetter(ready.form).finally(() => setSending(false));
    if (result.ok) toast({ title: t("sentNow"), tone: "success" });
    else if (result.error.code === "letter_changed") setExpired(letter.review_id);
    else toast({ title: result.error.title, description: result.error.detail ?? undefined, tone: "danger" });
    setReady(null);
    if (result.ok) router.refresh();
  };
  return (
    <Section icon={<Mail />} title={t("send")} description={t("sendBody")}>
      <form
        ref={form}
        className="grid gap-4"
        onSubmit={(event) => {
          event.preventDefault();
          if (stale || sending) return;
          const fields = new FormData(event.currentTarget);
          fields.set("review_id", letter.review_id);
          setReady({ form: fields, text: letter.text });
        }}
      >
        <input type="hidden" name="id" value={letter.id} />
        <TextField name="to" type="email" label={t("to")} required maxLength={254} dir="ltr" autoComplete="off" />
        <TextField name="reply_to" type="email" label={t("replyTo")} hint={t("replyToHint")} defaultValue={email ?? undefined} required maxLength={254} dir="ltr" />
        <TextField name="subject" label={t("mailSubject")} defaultValue={t(`mailSubjects.${letter.kind}`)} required minLength={3} maxLength={160} />
        {stale ? (
          <div role="alert" className="grid gap-2 text-sm">
            <p>{t("changed")}</p>
            <Button type="button" variant="outline" className="justify-self-start" onClick={() => router.refresh()}>{t("reload")}</Button>
          </div>
        ) : null}
        <Button type="submit" disabled={stale || sending} className="justify-self-start">
          <Send aria-hidden /> {t("review")}
        </Button>
      </form>
      <ConfirmDialog
        open={ready !== null}
        onOpenChange={(open) => (open ? undefined : setReady(null))}
        title={t("sendTitle")}
        description={
          <span className="mt-3 grid min-w-0 gap-3 [overflow-wrap:anywhere]">
            <span className="grid min-w-0 gap-0.5">
              {t("to")} <bdi className="font-medium text-fg" dir="ltr">{String(ready?.form.get("to") ?? "")}</bdi>
            </span>
            <span className="grid min-w-0 gap-0.5">
              {t("replyTo")} <bdi className="font-medium text-fg" dir="ltr">{String(ready?.form.get("reply_to") ?? "")}</bdi>
            </span>
            <span className="grid min-w-0 gap-0.5">
              {t("mailSubject")} <bdi className="font-medium text-fg">{String(ready?.form.get("subject") ?? "")}</bdi>
            </span>
          </span>
        }
        confirmLabel={t("sendNow")}
        cancelLabel={t("sendCancel")}
        loading={sending}
        onConfirm={send}
      >
        <p lang={draftLanguage(ready?.text ?? "")} dir="auto" tabIndex={0} className="max-h-[clamp(9rem,39dvh,30rem)] overflow-y-auto whitespace-pre-wrap rounded-control border border-line p-3 text-sm [overflow-wrap:anywhere]">
          {ready?.text}
        </p>
      </ConfirmDialog>
      {last ? (
        <p className="text-sm text-muted [overflow-wrap:anywhere]" data-sent={last.status ?? "unknown"}>
          {last.review_id !== letter.review_id ? <span className="block">{t("previous")}</span> : null}
          {t(last.status === "delivered" ? "arrived" : last.status === "failed" || last.status === "bounced" ? "cameBack" : last.status ? "sentOn" : "unconfirmed", { date: f.date(last.at) })}{" "}
          <bdi dir="ltr">{last.to}</bdi>
        </p>
      ) : null}
    </Section>
  );
}

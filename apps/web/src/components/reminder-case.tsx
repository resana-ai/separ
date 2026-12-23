"use client";

import { Button } from "@resana/ui/button";
import { Input } from "@resana/ui/input";
import { ArrowLeft, ArrowRight, Search, X } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useCallback, useEffect, useId, useRef, useState } from "react";
import type { Case, List } from "@/lib/types";
import { SelectField } from "./form-field";

export type CaseChoice = Pick<Case, "id" | "title">;
type Props = {
  first: List<CaseChoice>;
  findAction: (words: string, cursor: string | null) => Promise<List<CaseChoice> | null>;
};

/** Keep the native select and the selected ID stable while browsing private titles. */
export function ReminderCase({ first, findAction }: Props) {
  const fa = useLocale() === "fa";
  const t = useTranslations("reminders");
  const select = useId();
  const status = useId();
  const input = useRef<HTMLInputElement>(null);
  const sequence = useRef(0);
  const [words, setWords] = useState("");
  const [selected, setSelected] = useState<CaseChoice | null>(null);
  const [result, setResult] = useState<{ data: List<CaseChoice>; pages: (string | null)[] } | null>(null);
  const [state, setState] = useState<"ready" | "loading" | "error">("ready");
  const page = result?.data ?? first;
  const pages = result?.pages ?? [null];
  const pending = state === "loading";
  const term = words.trim();
  const canFind = /[\p{L}\p{N}]/u.test(term);
  const clear = useCallback((value = "") => {
    sequence.current++;
    setWords(value);
    setResult(null);
    setState("ready");
  }, []);

  useEffect(() => {
    const form = input.current?.form;
    const reset = () => {
      clear();
      setSelected(null);
    };
    const afterReset = (event: Event) => {
      // The surrounding form cancels automatic resets when the API rejects a submission.
      queueMicrotask(() => { if (!event.defaultPrevented) reset(); });
    };
    form?.addEventListener("reset", afterReset);
    window.addEventListener("pagehide", reset);
    return () => {
      clear();
      form?.removeEventListener("reset", afterReset);
      window.removeEventListener("pagehide", reset);
    };
  }, [clear]);

  async function load(trail: (string | null)[]) {
    const turn = ++sequence.current;
    setState("loading");
    try {
      const data = await findAction(term, trail.at(-1) ?? null);
      if (sequence.current !== turn) return;
      if (!data) throw new Error("Case lookup failed");
      setResult({ data, pages: trail });
      setState("ready");
      document.getElementById(select)?.focus({ preventScroll: true });
    } catch {
      if (sequence.current === turn) setState("error");
    }
  }

  const pinned = selected && !page.items.some((item) => item.id === selected.id);
  const choices = pinned && selected ? [selected, ...page.items] : page.items;
  const number = (n: number) => n.toLocaleString(fa ? "fa-IR" : "en");

  return (
    <div className="grid min-w-0 gap-2" data-case-choices>
      <div className="flex min-w-0 items-center gap-1">
        <Input
          ref={input}
          type="search"
          dir="auto"
          autoComplete="off"
          autoCorrect="off"
          autoCapitalize="none"
          spellCheck={false}
          maxLength={200}
          aria-label={fa ? "جست‌وجوی پرونده‌های باز" : "Search open cases"}
          placeholder={fa ? "عنوان پروندهٔ باز" : "Open case title"}
          aria-controls={select}
          aria-describedby={status}
          value={words}
          onChange={(event) => clear(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.nativeEvent.isComposing) {
              event.preventDefault();
              if (canFind && !pending) void load([null]);
            }
            if (event.key === "Escape") clear();
          }}
        />
        <Button type="button" size="sm" variant="outline" aria-label={fa ? "یافتن پرونده" : "Find cases"}
          disabled={!canFind || pending} onClick={() => void load([null])}>
          <Search aria-hidden />
        </Button>
        {(words || result || state === "error") && (
          <Button type="button" size="sm" variant="ghost" aria-label={fa ? "پاک کردن جست‌وجوی پرونده" : "Clear case search"}
            onClick={() => { clear(); input.current?.focus(); }}>
            <X aria-hidden />
          </Button>
        )}
      </div>
      <SelectField
        id={select}
        name="case_id"
        label={t("case")}
        value={selected?.id ?? ""}
        onChange={(event) => setSelected(choices.find((item) => item.id === event.target.value) ?? null)}
        options={[{ value: "", label: t("noCase") }, ...choices.map((item) => ({ value: item.id, label: item.title }))]}
        aria-describedby={status}
      />
      <span role="status" id={status} className="text-xs text-muted" aria-live="polite">
        {pending ? (fa ? "در حال جست‌وجو…" : "Searching…")
          : state === "error" ? (fa ? "فهرست دریافت نشد. دوباره تلاش کنید." : "Could not load cases. Try again.")
          : !page.items.length ? (fa ? "پرونده‌ای پیدا نشد." : "No matching cases.")
          : term && !result ? (fa ? "برای جست‌وجو کلید ورود را بزنید." : "Press Enter to search.")
          : fa ? `صفحهٔ ${number(pages.length)} · ${number(page.items.length)} پرونده`
            : `Page ${number(pages.length)} · ${number(page.items.length)} shown`}
        {pinned && (fa ? " انتخاب قبلی حفظ شد." : " Previous selection kept.")}
      </span>
      {(!term || result) && (pages.length > 1 || page.next_cursor) && (
        <div className="flex flex-wrap justify-between gap-1">
          <Button type="button" size="sm" variant="ghost" disabled={pending || pages.length < 2}
            onClick={() => void load(pages.slice(0, -1))}>
            <ArrowLeft aria-hidden className="rtl:rotate-180" />{fa ? "قبلی" : "Previous cases"}
          </Button>
          {page.next_cursor && (
            <Button type="button" size="sm" variant="ghost" disabled={pending}
              onClick={() => void load([...pages, page.next_cursor ?? null])}>
              {fa ? "بعدی" : "Next cases"}<ArrowRight aria-hidden className="rtl:rotate-180" />
            </Button>
          )}
        </div>
      )}
    </div>
  );
}

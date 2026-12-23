"use client";

import { Button } from "@resana/ui/button";
import { Input } from "@resana/ui/input";
import { ArrowLeft, ArrowRight, LoaderCircle, Search, X } from "lucide-react";
import { useLocale } from "next-intl";
import { type ReactNode, useCallback, useEffect, useRef, useState } from "react";

interface Page {
  count: number;
  next?: string;
  content: ReactNode;
}

type Props = {
  label: string;
  hint: string;
  initialNext?: string;
  searchAction: (words: string, cursor: string | null) => Promise<Page | null>;
  children: ReactNode;
};

type Cursor = string | null;
type Results = Page & { pages: Cursor[] };

/**
 * A search is an explicit POST. The input has no form name or URL representation.
 * Only the current page and a trail of record IDs stay in memory on this screen.
 */
export function PrivateHistory({ label, hint, searchAction, children, initialNext }: Props) {
  const fa = useLocale() === "fa";
  const [words, setWords] = useState("");
  const [result, setResult] = useState<Results | null>(null);
  const [state, setState] = useState<"idle" | "loading" | "error">("idle");
  const turn = useRef(0);
  const input = useRef<HTMLInputElement>(null);
  const canSearch = /[\p{L}\p{N}]/u.test(words);
  const pending = state === "loading";

  const reset = useCallback((value = "") => {
    turn.current++;
    setWords(value);
    setResult(null);
    setState("idle");
  }, []);

  const load = useCallback(async (query: string, pages: Cursor[]) => {
    const current = ++turn.current;
    setState("loading");
    try {
      const page = await searchAction(query, pages.at(-1) ?? null);
      if (current !== turn.current) return;
      setResult(page ? { ...page, pages } : null);
      setState(page ? "idle" : "error");
    } catch {
      if (current !== turn.current) return;
      setResult(null);
      setState("error");
    }
  }, [searchAction]);

  // A successful mutation or the queued-answer timer refreshes the server children.
  // Re-read the active search too, so a deleted question cannot remain on screen.
  const previous = useRef(children);
  useEffect(() => {
    if (children === previous.current) return;
    previous.current = children;
    if (result && !pending) {
      const current = turn.current;
      void Promise.resolve().then(() => {
        if (current === turn.current) void load(words.trim(), result.pages);
      });
    }
  }, [children, result, pending, words, load]);

  useEffect(() => {
    const clear = () => reset();
    window.addEventListener("pagehide", clear);
    return () => {
      window.removeEventListener("pagehide", clear);
      clear();
    };
  }, [reset]);

  const digits = (n: number) => n.toLocaleString(fa ? "fa-IR" : "en");
  return (
    <div className="grid min-w-0 gap-4">
      <form
        role="search"
        aria-label={label}
        autoComplete="off"
        method="post"
        className="flex min-w-0 flex-wrap items-end gap-2 rounded-xl border border-line bg-surface p-4"
        onSubmit={(event) => {
          event.preventDefault();
          if (canSearch && !pending) void load(words.trim(), [null]);
        }}
      >
        <label className="grid min-w-0 flex-1 basis-48 gap-1.5 text-sm font-semibold">
          {label}
          <Input
            ref={input}
            type="search"
            dir="auto"
            placeholder={hint}
            autoComplete="off"
            spellCheck={false}
            autoCorrect="off"
            autoCapitalize="none"
            value={words}
            maxLength={200}
            onChange={(event) => reset(event.target.value)}
          />
        </label>
          <Button type="submit" className="h-10" disabled={!canSearch || pending}>
            {pending ? <LoaderCircle aria-hidden className="animate-spin motion-reduce:animate-none" /> : <Search aria-hidden />}
            {fa ? "جست‌وجو" : "Search"}
          </Button>
          {(words || (initialNext && (result || state === "error"))) && (
            <Button type="button" variant="ghost" size="sm" onClick={() => { reset(); input.current?.focus(); }}>
              <X aria-hidden />{fa ? "پاک کردن جست‌وجو" : "Clear search"}
            </Button>
          )}
          <span role="status" className="basis-full text-sm text-muted empty:hidden">
            {pending ? (fa ? "در حال جست‌وجو…" : "Searching…") : result ? (
              result.count
                ? fa ? `صفحهٔ ${digits(result.pages.length)}، ${digits(result.count)} نتیجه`
                  : `Page ${result.pages.length} · ${result.count} shown`
                : fa ? "نتیجه‌ای نیست. عبارت دیگری را امتحان کنید." : "No matches. Try a different phrase."
            ) : null}
          </span>
        {state === "error" && (
          <p role="alert" className="text-sm">
            {fa ? "جست‌وجو انجام نشد. دوباره جست‌وجو کنید." : "The search failed. Try again from the first page."}
          </p>
        )}
      </form>
      {state === "idle" && (result ? (
        <>
          {result.content}
          {(result.pages.length > 1 || result.next) && (
            <nav aria-label={label} className="flex flex-wrap items-center justify-between gap-2">
              <Button type="button" size="sm" variant="outline" disabled={result.pages.length < 2}
                onClick={() => void load(words.trim(), result.pages.slice(0, -1))}>
                <ArrowLeft aria-hidden className="rtl:rotate-180" /> {fa ? "صفحهٔ قبل" : "Previous page"}
              </Button>
              {result.next && (
                <Button type="button" size="sm" variant="outline"
                  onClick={() => void load(words.trim(), [...result.pages, result.next ?? null])}>
                  {fa ? "صفحهٔ بعد" : "Next page"} <ArrowRight aria-hidden className="rtl:rotate-180" />
                </Button>
              )}
            </nav>
          )}
        </>
      ) : (
        <>
          {children}
          {initialNext && !words && (
            <nav aria-label={label} className="flex justify-end">
              <Button type="button" variant="outline" size="sm" onClick={() => void load("", [null, initialNext])}>
                {fa ? "صفحهٔ بعد" : "Next page"} <ArrowRight aria-hidden className="rtl:rotate-180" />
              </Button>
            </nav>
          )}
        </>
      ))}
    </div>
  );
}

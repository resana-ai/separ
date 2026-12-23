"use client";

import { IsoFigure, type IsoStep } from "@resana/ui/iso";
import { renderScene, VIEW } from "@resana/ui/iso/engine";
import {
  ArrowLeft,
  BookOpenText,
  Calculator,
  CalendarClock,
  BellRing,
  Coins,
  Columns3,
  FileSearch,
  Flag,
  FolderOpen,
  Gift,
  Inbox,
  MailPlus,
  MessageCircleQuestion,
  Scale,
  ShieldCheck,
  Table2,
  UserRound,
} from "lucide-react";
import { useLocale } from "next-intl";
import type { ComponentProps } from "react";
import { Link, usePathname } from "@/i18n/navigation";
import { type SceneName, scenes } from "./scenes";

type Text = readonly [en: string, fa: string];
type Entry = { id: string; icon: IsoStep["icon"]; label: Text; description: Text; href: string };

const entries: Record<SceneName, readonly Entry[]> = {
  home: [
    { id: "contract", icon: FileSearch, label: ["Contract", "قرارداد"], description: ["Find risky clauses and what is missing.", "بندهای پرخطر و چیزهایی را که نوشته نشده پیدا کنید."], href: "/cases" },
    { id: "law", icon: BookOpenText, label: ["Labour law", "قانون کار"], description: ["Ask a question and see the source of each answer.", "بپرسید و منبع هر جواب را ببینید."], href: "/questions" },
    { id: "pay", icon: Calculator, label: ["Pay", "حقوق"], description: ["Work out net pay, severance and the year-end bonus.", "خالص دریافتی، سنوات و عیدی را حساب کنید."], href: "/calculators" },
    { id: "lawyer", icon: Scale, label: ["Lawyer", "وکیل"], description: ["Ask a verified lawyer for a time and share your case.", "از وکیل تأییدشده وقت بگیرید و پرونده را با او به اشتراک بگذارید."], href: "/lawyers" },
  ],
  cases: [
    { id: "folders", icon: FolderOpen, label: ["My cases", "پرونده‌ها"], description: ["", ""], href: "/cases" },
    { id: "upload", icon: MessageCircleQuestion, label: ["Ask a question", "سؤال بپرسید"], description: ["", ""], href: "/questions" },
    { id: "lawyer", icon: Scale, label: ["Find a lawyer", "پیدا کردن وکیل"], description: ["", ""], href: "/lawyers" },
  ],
  offers: [
    { id: "first", icon: FileSearch, label: ["My cases", "پرونده‌ها"], description: ["", ""], href: "/cases" },
    { id: "balance", icon: Columns3, label: ["Compare", "مقایسه"], description: ["", ""], href: "/offers" },
    { id: "second", icon: Calculator, label: ["Calculate pay", "محاسبهٔ حقوق"], description: ["", ""], href: "/calculators" },
  ],
  reminders: [
    { id: "calendar", icon: CalendarClock, label: ["Add a date", "افزودن تاریخ"], description: ["", ""], href: "/reminders#add-date" },
    { id: "bell", icon: BellRing, label: ["Dates and news", "تاریخ‌ها و خبرها"], description: ["", ""], href: "/reminders#dates-and-news" },
    { id: "letters", icon: FileSearch, label: ["Check a contract", "بررسی قرارداد"], description: ["", ""], href: "/cases" },
  ],
  review: [
    { id: "clauses", icon: FileSearch, label: ["Clauses", "بندها"], description: ["", ""], href: "/cases" },
    { id: "risks", icon: Flag, label: ["Ask about a risk", "سؤال دربارهٔ یک خطر"], description: ["", ""], href: "/questions" },
    { id: "missing", icon: Scale, label: ["Talk to a lawyer", "گفت‌وگو با وکیل"], description: ["", ""], href: "/lawyers" },
  ],
  calculators: [
    { id: "pay", icon: Calculator, label: ["Net pay", "خالص دریافتی"], description: ["", ""], href: "/calculators" },
    { id: "money", icon: Coins, label: ["Severance", "سنوات"], description: ["", ""], href: "/calculators?type=severance" },
    { id: "saved", icon: Gift, label: ["Year-end bonus", "عیدی"], description: ["", ""], href: "/calculators?type=eidi" },
    { id: "table", icon: Table2, label: ["Yearly figures", "ارقام سالانه"], description: ["", ""], href: "/rule-sets" },
  ],
  questions: [
    { id: "ask", icon: MessageCircleQuestion, label: ["Questions", "سؤال‌ها"], description: ["", ""], href: "/questions" },
    { id: "law", icon: Table2, label: ["Yearly figures", "ارقام سالانه"], description: ["", ""], href: "/rule-sets" },
    { id: "answer", icon: Scale, label: ["Find a lawyer", "پیدا کردن وکیل"], description: ["", ""], href: "/lawyers" },
  ],
  letters: [
    { id: "letter", icon: MailPlus, label: ["Letters", "نامه‌ها"], description: ["", ""], href: "/letters" },
    { id: "send", icon: CalendarClock, label: ["Dates", "تاریخ‌ها"], description: ["", ""], href: "/reminders" },
    { id: "law", icon: MessageCircleQuestion, label: ["Ask a question", "سؤال بپرسید"], description: ["", ""], href: "/questions" },
  ],
  lawyers: [
    { id: "people", icon: Scale, label: ["Lawyers", "وکلا"], description: ["", ""], href: "/lawyers" },
    { id: "times", icon: CalendarClock, label: ["My consultations", "مشاوره‌های من"], description: ["", ""], href: "/consultations" },
    { id: "licence", icon: ShieldCheck, label: ["Join as a lawyer", "ثبت‌نام وکیل"], description: ["", ""], href: "/desk?view=profile" },
  ],
  desk: [
    { id: "requests", icon: Inbox, label: ["Requests", "درخواست‌ها"], description: ["", ""], href: "/desk" },
    { id: "shared", icon: FolderOpen, label: ["Shared cases", "پرونده‌های اشتراکی"], description: ["", ""], href: "/desk?view=shared" },
    { id: "profile", icon: UserRound, label: ["Profile", "پروفایل"], description: ["", ""], href: "/desk?view=profile" },
  ],
  console: [
    { id: "tables", icon: Table2, label: ["Yearly tables", "جدول‌های سالانه"], description: ["", ""], href: "/console" },
    { id: "texts", icon: BookOpenText, label: ["Legal texts", "متن‌های قانونی"], description: ["", ""], href: "/console?view=provisions" },
    { id: "lawyers", icon: Scale, label: ["Lawyers", "وکلا"], description: ["", ""], href: "/console?view=lawyers" },
  ],
};

/** The scene of a section. Its pieces answer to the pointer; its buttons lead to the pages they show. */
export function ProductFigure({ panel = false, scene = "home" }: { panel?: boolean; scene?: SceneName }) {
  const fa = useLocale() === "fa";
  const here = usePathname();
  // the first piece is the one that speaks: a link to the page the person is on already comes last
  const ordered = [...entries[scene]].sort((a, b) => Number(a.href === here) - Number(b.href === here));
  const pick = (text: Text) => text[fa ? 1 : 0];
  return (
    <IsoFigure
      scene={scenes[scene]}
      size={panel ? "panel" : "hero"}
      label={fa ? "تصویر تعاملی" : "Interactive picture"}
      hint={fa ? "با کلیدهای چپ و راست بین بخش‌ها حرکت کنید. برای چرخاندن تصویر، شیفت را هم نگه دارید." : "Use the arrow keys to move between parts. Hold Shift and press Left or Right to rotate."}
      steps={ordered.map((entry) => ({
        ...entry,
        label: pick(entry.label),
        description: pick(entry.description),
      }))}
      renderLink={(step) => {
        const content = (
          <>
            <step.icon aria-hidden className="size-4" />
            {step.label}
            <ArrowLeft aria-hidden className="size-4 ltr:rotate-180" />
          </>
        );
        // A native fragment preserves current filters and unsaved fields.
        return step.href?.startsWith(`${here}#`) ? (
          <a className="product-step" href={step.href.slice(here.length)}>{content}</a>
        ) : (
          <Link className="product-step" href={step.href as ComponentProps<typeof Link>["href"]}>{content}</Link>
        );
      }}
    />
  );
}

/** The same scene as a still picture. */
export function ProductScene({ className = "", scene = "home" }: { className?: string; scene?: SceneName }) {
  return <svg aria-hidden className={`iso-scene ${className}`} viewBox={`0 0 ${VIEW[0]} ${VIEW[1]}`} dangerouslySetInnerHTML={{ __html: renderScene(scenes[scene]) }} />;
}

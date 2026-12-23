"use client";

import { Button } from "@resana/ui/button";
import { CheckboxField } from "@resana/ui/checkbox";
import { Columns3, X } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { createContext, useContext, useState, type ReactNode } from "react";

export type OfferOption = { id: string; title: string };

type Selection = {
  selected: OfferOption[];
  toggle: (item: OfferOption, checked: boolean) => void;
};

const SelectionContext = createContext<Selection | null>(null);

/** Keep the choices across searches. Only IDs are submitted by the comparison form. */
export function OfferPicker({ initial, children }: { initial: OfferOption[]; children: ReactNode }) {
  const [selected, setSelected] = useState(initial);
  const fa = useLocale() === "fa";
  const t = useTranslations("offers");
  const toggle = (item: OfferOption, checked: boolean) => {
    setSelected((items) => {
      if (!checked) return items.filter((other) => other.id !== item.id);
      return items.length >= 4 || items.some((other) => other.id === item.id) ? items : [...items, item];
    });
  };
  const n = selected.length.toLocaleString(fa ? "fa-IR" : "en");
  return (
    <SelectionContext.Provider value={{ selected, toggle }}>
      <div className="grid min-w-0 gap-4">
        <form method="get" className="flex flex-wrap items-center gap-2 border-b border-line pb-4">
          <Button type="submit" disabled={selected.length < 2}>
            <Columns3 aria-hidden /> {t("compare")}
          </Button>
          <span role="status" className="text-sm text-muted">
            {fa ? `${n} از ۴ آفر انتخاب شده` : `${n} of 4 selected`}
          </span>
          {selected.map((item) => (
            <div key={item.id} className="min-w-0 max-w-full">
              <input type="hidden" name="case_id" value={item.id} />
              <Button
                type="button"
                variant="outline"
                size="sm"
                className="max-w-full"
                aria-label={fa ? `حذف از مقایسه، ${item.title}` : `Remove from comparison, ${item.title}`}
                onClick={() => toggle(item, false)}
              >
                <bdi className="truncate">{item.title}</bdi><X aria-hidden />
              </Button>
            </div>
          ))}
        </form>
        {children}
      </div>
    </SelectionContext.Provider>
  );
}

export function OfferChoices({ items }: { items: OfferOption[] }) {
  const selection = useContext(SelectionContext);
  if (!selection) throw new Error("OfferChoices requires OfferPicker");
  const { selected, toggle } = selection;
  return (
    <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
      {items.map((item) => {
        const checked = selected.some((other) => item.id === other.id);
        return (
          <CheckboxField
            key={item.id}
            className="min-w-0 [overflow-wrap:anywhere]"
            checked={checked}
            disabled={!checked && selected.length >= 4}
            onCheckedChange={(state) => toggle(item, state === true)}
            label={<bdi>{item.title}</bdi>}
          />
        );
      })}
    </div>
  );
}

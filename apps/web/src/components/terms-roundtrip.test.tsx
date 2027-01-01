import { fireEvent } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { saveTerms } from "@/lib/mutations";
import { renderUI } from "@/test/intl";
import { TermsFields } from "./terms-fields";

const api = vi.hoisted(() => vi.fn());
vi.mock("@/lib/api/raw", () => ({ call: api }));
vi.mock("next/cache", () => ({ refresh: vi.fn() }));
vi.mock("@/i18n/navigation", () => ({ getPathname: vi.fn() }));
vi.mock("@/lib/session", () => ({ getMe: vi.fn() }));

it.each(["fa", "en"] as const)("keeps every rial when editing only the city on an existing offer (%s)", async (locale) => {
  api.mockReset().mockResolvedValue({ response: { ok: true, status: 200 } });
  const terms = { city: "رشت", monthly_gross_irr: 582_314_159, yearly_extra_irr: 20_000_003 };
  const { container } = renderUI(
    <form>
      <input type="hidden" name="id" value="case_1" />
      <TermsFields terms={terms} />
    </form>,
    locale,
  );
  const form = container.querySelector("form")!;
  fireEvent.change(form.querySelector("input[name=city]")!, { target: { value: "تهران" } });
  const data = new FormData(form);
  expect(data.get("monthly_gross_irr")).toBe(locale === "fa" ? "۵۸٬۲۳۱٬۴۱۵٫۹" : "58,231,415.9");
  expect(await saveTerms(data)).toMatchObject({ ok: true });
  expect(api).toHaveBeenCalledWith("PUT", "/v1/cases/case_1/terms", expect.objectContaining({
    body: expect.objectContaining({ ...terms, city: "تهران" }),
  }));
});

it.each(["fa", "en"] as const)("offers a decimal keyboard for toman amounts and whole digits for counts (%s)", (locale) => {
  const { container } = renderUI(<TermsFields terms={null} />, locale);
  for (const field of ["monthly_gross_irr", "yearly_extra_irr"]) {
    expect(container.querySelector<HTMLInputElement>("input[name=" + field + "]")?.inputMode).toBe("decimal");
  }
  for (const field of ["children_count", "weekly_hours"]) {
    expect(container.querySelector<HTMLInputElement>("input[name=" + field + "]")?.inputMode).toBe("numeric");
  }
});

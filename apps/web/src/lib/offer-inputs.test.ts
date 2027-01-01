import { beforeEach, describe, expect, it, vi } from "vitest";
import { MESSAGES, translator } from "@/test/intl";
import { addOffer, calculate, saveCalculation, saveLawyer, savePlan, saveTerms } from "./mutations";

const fixture = vi.hoisted(() => ({
  call: vi.fn(), refresh: vi.fn(), transfer: vi.fn(), locale: "en" as "en" | "fa",
}));
vi.mock("./api/raw", () => ({ call: fixture.call }));
vi.mock("./delegate", () => ({ tokenFor: fixture.transfer }));
vi.mock("./session", () => ({ getMe: vi.fn() }));
vi.mock("next/cache", () => ({ refresh: fixture.refresh }));
vi.mock("@/i18n/navigation", () => ({ getPathname: vi.fn() }));
vi.mock("next-intl/server", () => ({
  getLocale: async () => fixture.locale,
  getTranslations: async (group: string) => translator(group, fixture.locale),
}));

function form(fields: Record<string, string>) {
  const data = new FormData();
  for (const [name, value] of Object.entries(fields)) data.set(name, value);
  return data;
}

const offer = { id: "case_1", monthly_gross_irr: "۴۰٬۰۰۰٬۰۰۰٫۵", title: "New team", product: "jooya", handover: "offer_1" };
const plan = { id: "case_1", target_monthly_irr: "52,000,000.3", reasons: "Team lead" };
const scenario = { type: "scenario", monthly_pay: "۲۵٬۰۰۰٬۰۰۰٫۱", on: "2027-01-10" };

describe.each(["fa", "en"] as const)("offer and pay inputs in %s", (locale) => {
  beforeEach(() => {
    fixture.locale = locale;
    fixture.call.mockReset().mockResolvedValue({ response: { status: 200, ok: true } });
    fixture.refresh.mockClear();
    fixture.transfer.mockClear();
  });

  const invalid = (name: string) => ({
    ok: false,
    error: { status: 422, title: MESSAGES[locale].errors.invalid, fields: { [name]: expect.any(String) } },
  });

  it("reports all invalid fields without replacing the stored pay and schedule", async () => {
    const data = form({ ...offer, yearly_extra_irr: "۱۲۰٬۰۰۰ تومان", weekly_hours: "۴۰٫۵", remote_days: "2.5", children_count: "one" });
    const result = await saveTerms(data);
    for (const field of ["yearly_extra_irr", "weekly_hours", "remote_days", "children_count"]) {
      expect(result).toMatchObject(invalid(field));
    }
    expect(fixture.call).not.toHaveBeenCalled();
    expect(fixture.refresh).not.toHaveBeenCalled();
  });

  it("validates before accepting a handover, then keeps the corrected amount down to the rial", async () => {
    const data = form({ ...offer, yearly_extra_irr: "1,2,345" });
    expect(await addOffer(data)).toMatchObject(invalid("yearly_extra_irr"));
    expect(fixture.transfer).not.toHaveBeenCalled();
    expect(fixture.call).not.toHaveBeenCalled();
    data.set("yearly_extra_irr", "١٢٬٣٤٥٫٩");
    expect(await addOffer(data)).toMatchObject({ ok: true });
    expect(fixture.call.mock.calls[0]![2].body.terms).toMatchObject({ monthly_gross_irr: 400_000_005, yearly_extra_irr: 123_459 });
  });

  it("distinguishes a mistyped negotiation minimum from explicitly clearing it", async () => {
    const data = form({ ...plan, minimum_monthly_irr: "۳۸٬۰۰۰٬۰۰۰ تومان" });
    expect(await savePlan(data)).toMatchObject(invalid("minimum_monthly_irr"));
    expect(fixture.call).not.toHaveBeenCalled();
    data.set("minimum_monthly_irr", " ");
    expect(await savePlan(data)).toMatchObject({ ok: true });
    expect(fixture.call.mock.calls[0]![2].body).toMatchObject({ target_monthly_irr: 520_000_003, minimum_monthly_irr: null });
  });

  it("keeps a deliberate zero distinct from optional blanks", async () => {
    const data = form({ ...offer, yearly_extra_irr: "", weekly_hours: "", remote_days: "۰", notice_days: "٣٠" });
    expect(await saveTerms(data)).toMatchObject({ ok: true });
    expect(fixture.call.mock.calls[0]![2].body).toMatchObject({
      yearly_extra_irr: null, weekly_hours: null, children_count: 0, remote_days: 0, notice_days: 30,
    });
  });

  it("rejects fractions of a rial and malformed separators before submitting a rate", async () => {
    for (const hourly_rate_irr of ["۳۰۰٬۰۰۰٫۰۱", "1,,000", "4e5"]) {
      expect(await saveLawyer(form({ hourly_rate_irr }))).toMatchObject(invalid("hourly_rate_irr"));
    }
    expect(fixture.call).not.toHaveBeenCalled();
  });

  it("marks an invalid optional base salary in both the preview and the saved scenario", async () => {
    const data = form({ ...scenario, scenario_base: "۱۲ میلیون" });
    expect(await calculate(data)).toMatchObject(invalid("base_salary"));
    expect(await saveCalculation(data)).toMatchObject(invalid("base_salary"));
    expect(fixture.call).not.toHaveBeenCalled();
  });

  it("previews and saves exactly the same fractional change in pay", async () => {
    const data = form({ ...scenario, raise_percent: locale === "fa" ? "۲٫۵" : "−2.5" });
    expect(await calculate(data)).toMatchObject({ ok: true });
    expect(await saveCalculation(data)).toMatchObject({ ok: true });
    const body = fixture.call.mock.calls[0]![2].body;
    expect(body).toMatchObject({ monthly_pay: 250_000_001, raise_percent: locale === "fa" ? 2.5 : -2.5 });
    expect(fixture.call.mock.calls[1]![2].body.inputs).toEqual(body);
  });
});

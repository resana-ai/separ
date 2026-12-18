"""PDF files of a case or of one calculation. They are in Persian, like the contract and the law they are about."""

import uuid
from collections.abc import Iterable
from datetime import date, datetime
from importlib import resources
from typing import Any

import anyio
from fpdf import FPDF
from sqlalchemy.ext.asyncio import AsyncSession

from separ_api.core_auth import Principal
from separ_api.domain.jalali import jalali
from separ_api.domain.text import persian_digits
from separ_api.errors import Problem
from separ_api.services import calculations, cases, letters, offers, reviews
from separ_api.services.common import not_found, now
from separ_api.services.negotiation import amount as toman
from separ_api.services.offers import Terms
from separ_api.services.reference import TEHRAN

_KINDS = {"offer": "پیشنهاد کار", "contract": "قرارداد کار", "issue": "مشکل کاری", "settlement": "تسویه حساب"}
_SEVERITIES = {"conflict": "مغایر قانون", "high_risk": "پرخطر", "ambiguous": "مبهم", "info": "اطلاع"}
_CALCULATIONS = {
    "net_pay": "خالص دریافتی",
    "severance": "سنوات",
    "eidi": "عیدی",
    "scenario": "خالص دریافتی بعد از تغییر",
}
_TOTALS = {"net_pay": "net_pay", "severance": "severance_amount", "eidi": "eidi_amount", "scenario": "net_pay"}
_VERDICTS = {"agree": "تأیید", "disagree": "مخالف", "depends": "به شرایط بستگی دارد"}
_BENEFITS = {
    "meals": "غذا",
    "transport": "رفت‌وآمد",
    "health": "بیمهٔ تکمیلی",
    "bonus": "پاداش",
    "training": "آموزش",
    "equipment": "تجهیزات",
    "flexible": "ساعت شناور",
    "loan": "وام",
    "stock": "سهام",
    "childcare": "مهدکودک",
}
_ROWS = {
    "gross_salary": "حقوق ناخالص ماهانه",
    "social_security_employee": "کسر بیمهٔ سهم کارگر",
    "tax_amount": "کسر مالیات",
    "child_allowance": "حق اولاد",
    "base_monthly_salary": "حقوق پایهٔ ماهانه",
    "annual_full_eidi": "عیدی یک سال کامل",
    "legal_ceiling": "سقف قانونی عیدی",
}


class _Page(FPDF):
    def __init__(self, *, branded: bool = True) -> None:
        self.branded = branded
        super().__init__(format="A4")
        fonts = resources.files("separ_api").joinpath("data/fonts")
        for style, name in (("", "Estedad-Regular.ttf"), ("B", "Estedad-Bold.ttf")):
            with resources.as_file(fonts.joinpath(name)) as path:
                self.add_font("Estedad", style, str(path))
        self.set_text_shaping(use_shaping_engine=True, direction="rtl", script="arab", language="fas")
        self.set_margins(20, 18, 20)
        self.set_auto_page_break(True, margin=20)
        self.add_page()

    def footer(self) -> None:
        self.set_y(-14)
        self.set_font("Estedad", size=8)
        self.set_text_color(110)
        if not self.branded:  # a letter goes to an employer, who need not know where it was written
            return
        self.cell(0, 6, f"سپر · {jalali(_today())} · صفحهٔ {persian_digits(self.page_no())}", align="C")

    def line_of(self, text: str, *, size: float = 10.5, bold: bool = False, grey: int = 20, gap: float = 1.5) -> None:
        self.set_font("Estedad", "B" if bold else "", size)
        self.set_text_color(grey)
        self.multi_cell(0, size * 0.62, text, align="R", new_x="LMARGIN", new_y="NEXT")
        self.ln(gap)

    def heading(self, text: str) -> None:
        self.ln(3)
        self.line_of(text, size=13, bold=True, gap=2)

    def rows(self, items: Iterable[tuple[str, str]]) -> None:
        for label, value in items:
            if self.will_page_break(8):
                self.add_page()
            top, half = self.get_y(), self.epw / 2
            self.set_draw_color(215)
            self.line(self.l_margin, top, self.w - self.r_margin, top)
            self.set_font("Estedad", size=10)
            self.set_text_color(20)
            self.cell(half, 8, value, align="L")
            self.set_text_color(110)
            self.cell(half, 8, label, align="R", new_x="LMARGIN", new_y="NEXT")
        self.ln(2)


def _today() -> date:
    return now().astimezone(TEHRAN).date()


def _calculation(page: _Page, item: dict[str, Any]) -> None:
    result = item["result"]
    page.heading(f"{_CALCULATIONS[item['type']]}: {toman(result[_TOTALS[item['type']]])}")
    rows = [(label, toman(result[key])) for key, label in _ROWS.items() if key in result]
    if "days_worked" in result:
        rows.append(("روزهای کار", persian_digits(result["days_worked"])))
    if item["type"] == "scenario":
        rows = _scenario(item["inputs"], result)
    page.rows(rows)
    table = result.get("ruleset")
    basis = [str(result["citation"])] if result.get("citation") else list(result.get("citations", []))
    if table:
        basis.append(f"جدول سال {persian_digits(result['year'])}: {table['source']}")
    page.line_of("، ".join(basis), size=9, grey=110)
    if not result.get("formulas_signed_off"):
        page.line_of("فرمول این محاسبه هنوز تأیید حقوقی ندارد.", size=9, grey=110)


def _scenario(inputs: dict[str, Any], result: dict[str, Any]) -> list[tuple[str, str]]:
    after, leaving = result["after"], result["leaving"]
    rows = [
        ("از تاریخ", jalali(date.fromisoformat(result["on"]))),
        ("خالص دریافتی قبل از تغییر", toman(result["before"]["net"])),
        ("حقوق ناخالص بعد از تغییر", toman(after["gross"])),
    ]
    if inputs["new_weekly_hours"]:
        rows.append(("ساعت کار هفتگی", persian_digits(inputs["new_weekly_hours"])))
    if after["overtime"]:
        rows.append((f"اضافه‌کاری، {persian_digits(inputs['overtime_hours'])} ساعت در ماه", toman(after["overtime"])))
    if leaving:
        rows += [
            ("سنوات هنگام خروج", toman(leaving["severance_amount"])),
            ("عیدی سال خروج", toman(leaving["eidi_amount"])),
        ]
    return rows


def _terms(page: _Page, terms: Terms, value: dict[str, Any]) -> None:
    def months(n: int | None) -> str:
        return "نامشخص" if n is None else f"{persian_digits(n)} ماه"

    page.heading("شرایط پیشنهاد")
    rows = [("حقوق ناخالص ماهانه", toman(terms.monthly_gross_irr))]
    if value["net_monthly_irr"] is not None:
        rows.append(("خالص دریافتی ماهانه", toman(value["net_monthly_irr"])))
    if terms.yearly_extra_irr:
        rows.append(("پرداخت‌های دیگر در سال", toman(terms.yearly_extra_irr)))
    if terms.weekly_hours:
        rows.append(("ساعت کار هفتگی", persian_digits(terms.weekly_hours)))
    rows += [("مدت قرارداد", months(terms.contract_months)), ("دورهٔ آزمایشی", months(terms.probation_months))]
    if terms.leave_days is not None:
        rows.append(("مرخصی سالانه", f"{persian_digits(terms.leave_days)} روز"))
    if terms.notice_days is not None:
        rows.append(("مهلت اعلام خروج", f"{persian_digits(terms.notice_days)} روز"))
    if terms.benefits:
        rows.append(("مزایا", "، ".join(_BENEFITS[b] for b in terms.benefits)))
    page.rows(rows)


def _review(page: _Page, review: dict[str, Any]) -> None:
    page.heading("نتیجهٔ بررسی")
    if not review["rules_signed_off"]:
        page.line_of("قواعد این بررسی هنوز تأیید حقوقی ندارند. قبل از تصمیم، با یک متخصص مشورت کنید.", bold=True)
    for flag in review["flags"]:
        page.line_of(f"{flag['title']} ({_SEVERITIES[flag['severity']]})", size=11.5, bold=True, gap=0.5)
        label, quote = flag["clause_label"], flag["clause_quote"]
        page.line_of(quote if quote.startswith(label) else f"{label}: {quote}", grey=110, gap=0.5)
        page.line_of(flag["explanation"], gap=0.5)
        page.line_of(f"پیشنهاد: {flag['recommendation']}", gap=0.5)
        page.line_of(flag["citation"], size=9, grey=110, gap=0.5 if flag["opinions"] else 3)
        for n, said in enumerate(flag["opinions"], start=1):
            note = f": {said['note']}" if said["note"] else ""
            text = f"نظر وکیل، {said['lawyer_name'] or 'نام حذف شده'} ({_VERDICTS[said['verdict']]}){note}"
            page.line_of(text, bold=True, gap=3 if n == len(flag["opinions"]) else 0.5)
    if review["missing_items"]:
        page.heading("چیزهایی که در متن نیامده")
        for item in review["missing_items"]:
            page.line_of(f"{item['title']}: {item['description']} ({item['citation']})")
    if not review["flags"] and not review["missing_items"]:
        page.line_of("قواعد سپر موردی پیدا نکردند.")
    page.line_of(f"نسخهٔ قواعد: \u2066{review['rule_pack_version']}\u2069", size=9, grey=110)


def _finish(page: _Page) -> bytes:
    page.ln(3)
    page.line_of("این گزارش اطلاعات حقوقی است و جای مشاوره با وکیل را نمی‌گیرد.", size=9, grey=110)
    return bytes(page.output())


async def for_case(session: AsyncSession, principal: Principal, case_id: uuid.UUID) -> bytes:
    case = await cases.owned_case(session, principal.sub, case_id)
    shown = await cases.view(session, case)
    try:
        review: dict[str, Any] | None = await reviews.view(session, await reviews.latest(session, case))
    except Problem as exc:
        if exc.status != 404:
            raise
        review = None
    if review is not None and review["status"] != "completed":
        review = None
    terms = await offers.terms_of(session, case)
    value = await offers.evaluate(session, terms) if terms else None
    kept = (await calculations.saved(session, principal.sub, case.id)).items
    if not (review or terms or kept):
        raise Problem(409, "nothing-to-export", "The case has no finished review, offer terms or saved calculation")

    def draw() -> bytes:
        page = _Page()
        page.line_of(shown["title"], size=18, bold=True, gap=1)
        opened: datetime = shown["created_at"]
        page.line_of(f"{_KINDS[shown['kind']]} · {jalali(opened.astimezone(TEHRAN).date())}", grey=110)
        if terms and value:
            _terms(page, terms, value)
        for item in kept:
            _calculation(page, item)
        if review:
            _review(page, review)
        return _finish(page)

    return await anyio.to_thread.run_sync(draw)


async def for_calculation(session: AsyncSession, principal: Principal, calculation_id: uuid.UUID) -> bytes:
    found = (await calculations.saved(session, principal.sub, only=calculation_id)).items
    if not found:
        raise not_found("Calculation")
    item = found[0]

    def draw() -> bytes:
        page = _Page()
        page.line_of("محاسبهٔ حقوق", size=18, bold=True, gap=1)
        made: datetime = item["created_at"]
        page.line_of(jalali(made.astimezone(TEHRAN).date()), grey=110)
        _calculation(page, item)
        return _finish(page)

    return await anyio.to_thread.run_sync(draw)


async def for_letter(session: AsyncSession, principal: Principal, letter_id: uuid.UUID) -> bytes:
    """The letter alone, as the person edited it: no mark of Separ and no note."""
    letter = await letters.one(session, principal, letter_id)

    def draw() -> bytes:
        page = _Page(branded=False)
        for block in str(letter["text"]).split("\n\n"):
            page.line_of(block, size=12, gap=5)
        return bytes(page.output())

    return await anyio.to_thread.run_sync(draw)

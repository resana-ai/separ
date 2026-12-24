import json
from importlib import resources

import pytest
from conftest import VALUES

from separ_api.domain.calc import IncompleteTable, table_from
from separ_api.domain.law import rank_provisions
from separ_api.domain.rules import analyze
from separ_api.models import Provision


def provisions():
    raw = resources.files("separ_api").joinpath("data/provisions.json").read_text(encoding="utf-8")
    return [Provision(**item) for item in json.loads(raw)]


def found(query):
    return [p.label for p in rank_provisions(query, provisions(), limit=2)]


def test_retrieve_probation_insurance_provision():
    labels = found("آیا کارفرما در دوره آزمایشی موظف به رد کردن بیمه است؟")
    assert "ماده ۱۴۸ قانون کار" in labels or "ماده ۱۱ قانون کار" in labels


def test_retrieve_severance_provision():
    assert found("حق سنوات چگونه محاسبه می‌شود و به چه کسانی تعلق می‌گیرد؟")[0] == "ماده ۲۴ قانون کار"


def test_retrieve_eidi_provision():
    assert "قانون نحوه پرداخت عیدی" in found("نحوه محاسبه عیدی برای کسی که کمتر از یک سال کار کرده چیست؟")[0]


def test_retrieve_empty_for_offtopic():
    assert found("دستور پخت غذای سنتی قورمه سبزی") == []


@pytest.mark.parametrize(
    ("clause", "rules"),
    [
        ("مدت دوره آزمایشی ۶ ماه است.", {"probation_over_limit"}),
        ("مدت دوره آزمایشی ٦ ماه است.", {"probation_over_limit"}),
        ("دوره آزمایشی نود روز است.", set()),
        ("دوره آزمایشی 120 روز است.", {"probation_over_limit"}),
        ("دوره‌ی آزمایشی سه ماه است.", {"probation_skilled_only"}),
        ("مدت قرارداد ۱۲ ماه است و دوره آزمایشی آن یک ماه است.", set()),
        ("کارمند یک فقره سفته تحویل می‌دهد.", {"guarantee_note"}),
        ("کارفرما هیچ سفته‌ای دریافت نمی‌کند.", set()),
        ("در صورت ترک کار، حقوق ماه آخر ضبط می‌شود.", {"wage_withheld"}),
        ("کارمند باید سه ماه پیش از استعفا اطلاع دهد.", {"resignation_notice_over_month"}),
        ("حقوق ماهانه ۲۰۰۰۰۰۰۰۰ ریال است.", {"wage_gross_or_net"}),
        ("حقوق ناخالص ماهانه ۲۰۰۰۰۰۰۰۰ ریال است.", set()),
        ("کارمند بدون بیمه مشغول به کار می‌شود.", {"insurance_waived"}),
        ("بیمه از روز اول برقرار است.", set()),
        ("ساعت کار ۵۰ ساعت در هفته است.", {"week_over_44_hours"}),
        ("ساعت کار ۴۴ ساعت در هفته است.", set()),
    ],
)
def test_contract_rules(clause, rules):
    assert {rule.id for rule, _ in analyze(clause).flags} == rules


def test_a_flag_points_at_its_own_clause():
    result = analyze("ماده ۱ موضوع قرارداد.\nماده ۲ دوره آزمایشی ۶ ماه است.\nماده ۳ بیمه برقرار است.")
    [(rule, index)] = result.flags
    assert (rule.id, result.clauses[index][0]) == ("probation_over_limit", "ماده ۲")


@pytest.mark.parametrize(
    "change",
    [
        {"minimum_daily_wage_irr": None},
        {"tax_bracket_5_rate": None},
        {"insurance_employee_rate": 7},
        {"tax_bracket_2_up_to_irr": 100},
        {"tax_bracket_2_up_to_irr": 120000000},
        {"tax_bracket_1_up_to_irr": -1},
        {"tax_bracket_6_rate": 0.4},
        {"tax_bracket_2_up_to_irr": None},
        {"minimum_monthly_wage_irr": 0},
        {"child_allowance_daily_factor": -1},
        {"minimum_daily_wage_irr": "not a number"},
        {"tax_bracket_3_rate": float("nan")},
        {"minimum_monthly_wage_irr": float("inf")},
    ],
)
def test_an_incomplete_table_is_refused(change):
    values = {k: v for k, v in (VALUES | change).items() if v is not None}
    with pytest.raises(IncompleteTable):
        table_from(values, year=1404, source="x")

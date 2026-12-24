"""Only unambiguous terms with visible source evidence may enter Separ's draft form."""

import pytest

from separ_api.domain.terms_reader import read_terms


@pytest.mark.parametrize(
    "text",
    [
        "حقوق ماهانه ۱۸ میلیون تومان، حقوق ماهانه ۲۲ میلیون تومان",
        "۴۰ ساعت در هفته. ۴۴ ساعت در هفته.",
        "ساعت کار هفتگی ۴۰ ساعت است. ۴۴ ساعت در هفته.",
        "مدت قرارداد یک سال. مدت قرارداد شش ماه.",
        "دوره آزمایشی دو ماه یا دوره آزمایشی سه ماه",
        "مرخصی سالانه ۲۰ روز. مرخصی سالانه ۲۵ روز.",
        "استعفا با اعلام یک ماه قبل. استعفا با اعلام ۲ روز قبل.",
    ],
)
def test_a_single_clause_can_contain_conflicting_terms(text):
    assert read_terms([("ماده ۱", text)]) == []


@pytest.mark.parametrize(
    "text",
    [
        "حقوق خالص ماهانه ۱۵ میلیون تومان",
        "حقوق ماهانه ۱۵ میلیون تومان تا ۲۵ میلیون تومان",
        "حقوق ماهانه ۱۵ میلیون تومان یا ۲۵ میلیون تومان",
        "حقوق ماهانه -۱۵ میلیون تومان",
        "حقوق ماهانه " + "۸" * 5000 + " تومان",
        "هفتگی " + "۱" * 5000 + " ساعت",
    ],
)
def test_do_not_assume_an_exact_gross_or_out_of_range_value(text):
    assert not read_terms([("بند ۱", text)])


def test_monthly_amount_can_repeat_in_rials_and_tomans():
    text = "حقوق ناخالص ماهانه ۱۸ میلیون تومان. حقوق ماهانه ۱۸۰٬۰۰۰٬۰۰۰ ریال."
    (field,) = read_terms([("اول", text)])
    assert field == {"field": "monthly_gross_irr", "value": 180000000, "clause": "اول", "quote": text}


def test_long_clause_quotes_the_actual_phrase_with_its_persian_digits():
    phrase = "حقوق ماهانه \u200f۱۸  میلیون تومان"
    text = "  عبارت  آزمایشی\n" * 80 + phrase + " است. " + "ادامه " * 80
    (field,) = read_terms([("عنوان", text)])
    assert field["value"] == 180000000
    assert phrase in field["quote"]
    assert field["quote"] in text
    assert len(field["quote"]) <= 400


def test_unclear_salary_does_not_remove_the_one_clear_duration():
    text = "حقوق ماهانه ۱۸ میلیون تومان. مدت قرارداد ۱۲ ماه. حقوق ماهانه ۲۰ میلیون تومان."
    assert read_terms([("نمونه", text)]) == [
        {"field": "contract_months", "value": 12, "clause": "نمونه", "quote": text}
    ]

"""A law sentence may not state a figure its source does not have."""

from decimal import Decimal

import httpx
import pytest
from conftest import auth
from test_help import QUESTION, answered, approve_provisions, says

from separ_api.domain.figures import figures, unsupported


@pytest.mark.parametrize(
    ("one", "other"),
    [
        ("۳۰ روز", "سی روز"),
        ("٣٠ روز", "30 days"),
        ("چهل و چهار ساعت", "44 hours"),
        ("چهل و چهار ساعت", "forty-four hours"),
        ("سه‌ماهه", "۳ ماه"),
        ("۱۲٬۵۰۰٬۰۰۰ ریال", "12,500,000 rials"),
        ("دوازده میلیون و پانصد هزار ریال", "1,250,000 toman"),
        ("صد و بیست و پنج روز", "one hundred and twenty five days"),
        ("هفت درصد", "٪۷"),
        ("۷٪", "7 percent"),
        ("ماده ۱۴۸", "Article 148"),
        ("مواد ۱۱ و ۲۴", "Articles 11 and 24"),
        ("ده تا پانزده روز", "10 to 15 days"),
        ("۳۰ (سی) روز", "thirty days"),
        ("۱٫۴ برابر", "1.4 times"),
    ],
)
def test_the_same_figure_in_another_writing(one, other):
    assert figures(one) == figures(other) != set()


def test_words_that_are_no_figures():
    assert figures("هر یک از دو طرف و نه یک کارگر نیمه‌ماهر") == {(Decimal(2), None)}
    assert figures("no one may work without a contract") == set()


LAW = "ماده ۱۱ قانون کار. دورهٔ آزمایشی برای کارگر ساده حداکثر یک ماه و برای کارگر ماهر حداکثر سه ماه است."


@pytest.mark.parametrize(
    "sentence",
    [
        "طبق ماده ۱۱ دورهٔ آزمایشی حداکثر ۳ ماه است.",
        "برای کارگر ساده یک‌ماهه است.",
        "Under Article 11 it is one month, or three months for skilled work.",
        "شما گفته‌اید شش ماه؛ بیشتر از حد قانون است.",
    ],
)
def test_a_right_figure_stays(sentence):
    assert unsupported(sentence, LAW, "قرارداد من شش ماه آزمایشی دارد") == set()


@pytest.mark.parametrize(
    "sentence",
    [
        "دورهٔ آزمایشی حداکثر دو ماه است.",
        "دورهٔ آزمایشی حداکثر سه سال است.",  # the right number with another unit
        "دورهٔ آزمایشی حداکثر یک هفته است.",
        "طبق ماده ۱۲ دورهٔ آزمایشی یک ماه است.",
        "کارفرما ۵۰ درصد مزد را می‌دهد.",
        "Under Article 11 it is two months.",
        "Skilled workers have 90 days.",
        "It is half of a month.",
    ],
)
def test_a_wrong_figure_is_found(sentence):
    assert unsupported(sentence, LAW)


async def test_a_wrong_figure_is_asked_once_more(client, maker, core):
    await approve_provisions(client, maker)
    replies = iter([says(("هر سال دو ماه حقوق.", 1, [])), says(("هر سال یک ماه حقوق.", 1, []))])
    core.ai = lambda body: next(replies)(body)
    data = await answered(client, maker)
    assert (data["status"], data["answer"]) == ("answered", "هر سال یک ماه حقوق.")
    assert len(core.calls("POST", "/ai/chat/completions")) == 2


@pytest.mark.parametrize("wrong", ["هر سال ۴۵ روز حقوق.", "Two months of pay for each year."])
async def test_a_figure_that_stays_wrong_gives_way_to_the_approved_text(client, maker, core, wrong):
    await approve_provisions(client, maker)
    core.ai = says((wrong, 1, []), ("سنوات بر پایهٔ آخرین حقوق است.", 1, []), (wrong, 1, []))
    data = await answered(client, maker)
    assert data["status"] == "answered" and wrong not in data["answer"]
    source, kept = data["claims"]  # the approved text once, and the sentence without a fault
    assert source["text"].startswith("هرگاه قرارداد کار") and source["citations"] == ["ماده ۲۴ قانون کار"]
    assert kept["text"] == "سنوات بر پایهٔ آخرین حقوق است."
    assert len(core.calls("POST", "/ai/chat/completions")) == 2
    [row] = (await client.get("/v1/questions", headers=auth())).json()["items"]
    assert row["text"] == QUESTION["text"] and wrong not in str(row)


async def test_without_a_second_answer_the_approved_text_is_shown(client, maker, core):
    await approve_provisions(client, maker)
    replies = iter([says(("هر سال دو ماه حقوق.", 1, []))])
    core.ai = lambda body: next(replies, lambda _: httpx.Response(503, json={"code": "ai_unavailable"}))(body)
    data = await answered(client, maker)
    assert data["status"] == "answered" and "یک ماه حقوق" in data["answer"] and "دو ماه" not in data["answer"]

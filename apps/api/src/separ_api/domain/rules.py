"""The contract rules. Deterministic: each flag points at the clause it came from and at a rule written here,
so nothing a contract says (or a model invents) can add a rule, a citation or a severity.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date

from separ_api.domain.text import normalize, persian_digits

RULE_PACK_VERSION = "rp-2026-12"
RULE_PACK_DATE = date(2026, 12, 23)  # the day this version was written
# True only after a person with legal knowledge has checked every rule of this version. People are told when it is not.
RULE_PACK_SIGNED_OFF = False


@dataclass(frozen=True, slots=True)
class Rule:
    id: str
    severity: str  # conflict | high_risk | ambiguous | info
    category: str
    title: str
    explanation: str
    citation: str
    recommendation: str
    matches: Callable[[str], bool]


_WORDS = {
    word: number for number, word in enumerate("یک دو سه چهار پنج شش هفت هشت نه ده یازده دوازده".split(), start=1)
}
_DURATION = re.compile(rf"(?<!\w)(\d+|{'|'.join(_WORDS)})\s*(?:\([^)]*\)\s*)?(ماه|روز|هفته)")
_MONTHS = {"ماه": 1.0, "روز": 1 / 30, "هفته": 7 / 30}


def _months_near(text: str, word: str) -> float | None:
    """The duration closest to ``word``, in months; one written after the word wins over one before it."""
    at = text.find(word)
    if at < 0:
        return None
    found = [(m.start() - at if m.start() > at else at - m.end() + 1000, m) for m in _DURATION.finditer(text)]
    if not found:
        return None
    match = min(found, key=lambda item: item[0])[1]
    number = _WORDS.get(match[1]) or int(match[1])
    return number * _MONTHS[match[2]]


def _probation(low: float, high: float) -> Callable[[str], bool]:
    return lambda text: low < (_months_near(text, "آزمایشی") or 0) <= high


def _notice_too_long(text: str) -> bool:
    return (_months_near(text, "استعفا") or 0) > 1


def _guarantee(text: str) -> bool:
    asked = re.search(r"سفته|چک\s*ضمانت|اسناد\s*تضمینی", text)
    return bool(asked) and not re.search(r"(?:اخذ|دریافت|مطالبه)\s*نمی|نخواهد\s*شد|ممنوع", text)


def _wage_withheld(text: str) -> bool:
    return bool(
        re.search(
            r"(?:کسر|ضبط|توقیف)\s*(?:از\s*)?(?:حقوق|دستمزد|مزد)"
            r"|(?:حقوق|دستمزد|مزد).{0,40}(?:ضبط|توقیف)"
            r"|خسارت\s*ترک\s*کار|جریمه\s*(?:استعفا|ترک)",
            text,
        )
    )


def _gross_or_net_unclear(text: str) -> bool:
    return bool(re.search(r"(?:حقوق|دستمزد)\D{0,40}\d", text)) and "خالص" not in text


def _no_insurance(text: str) -> bool:
    return bool(re.search(r"(?<!در صورت )(?:بدون|عدم|فاقد)\s*(?:\w+\s+){0,2}بیمه(?!\s*تکمیلی)", text))


def _week_too_long(text: str) -> bool:
    hours = re.search(r"(\d+)\s*ساعت\s*(?:کار\s*)?(?:در\s*هفته|هفتگی)", text) or re.search(
        r"(?:هفته\s*ای|هفتگی)\D{0,15}(\d+)\s*ساعت", text
    )
    return hours is not None and int(hours[1]) > 44


RULES = (
    Rule(
        "probation_over_limit",
        "conflict",
        "probation",
        "دورهٔ آزمایشی بیش از سقف قانونی",
        "بر اساس ماده ۱۱ قانون کار، دورهٔ آزمایشی برای کارگران ساده و نیمه‌ماهر حداکثر یک ماه و برای کارگران ماهر "
        "و دارای تخصص سطح بالا حداکثر سه ماه است.",
        "ماده ۱۱ قانون کار",
        "کاهش دورهٔ آزمایشی به سقف قانونی، حداکثر سه ماه",
        _probation(3.1, float("inf")),
    ),
    Rule(
        "probation_skilled_only",
        "info",
        "probation",
        "دورهٔ آزمایشی بیش از یک ماه",
        "بر اساس ماده ۱۱ قانون کار، دورهٔ آزمایشی بیش از یک ماه فقط برای کارگران ماهر و دارای تخصص سطح بالا مجاز است.",
        "ماده ۱۱ قانون کار",
        "تصریح به ماهر بودن شغل در قرارداد، یا کاهش دورهٔ آزمایشی به یک ماه",
        _probation(1.1, 3.1),
    ),
    Rule(
        "insurance_waived",
        "conflict",
        "insurance",
        "کنار گذاشتن بیمه",
        "بر اساس ماده ۱۴۸ قانون کار، کارفرما مکلف است کارگران کارگاه مشمول را طبق قانون تأمین اجتماعی بیمه کند.",
        "ماده ۱۴۸ قانون کار",
        "حذف این بند و تصریح به بیمهٔ تأمین اجتماعی از روز شروع کار",
        _no_insurance,
    ),
    Rule(
        "week_over_44_hours",
        "conflict",
        "working_hours",
        "ساعت کار هفتگی بیش از ۴۴ ساعت",
        "بر اساس ماده ۵۱ قانون کار، مجموع ساعت کار عادی هفته از ۴۴ ساعت بیشتر نمی‌شود. کار بیش از آن اضافه‌کاری است و "
        "طبق ماده ۵۹ به موافقت کارگر و پرداخت فوق‌العاده نیاز دارد.",
        "ماده ۵۱ و ۵۹ قانون کار",
        "اصلاح ساعت کار عادی به حداکثر ۴۴ ساعت در هفته و محاسبهٔ مازاد به‌عنوان اضافه‌کاری",
        _week_too_long,
    ),
    Rule(
        "guarantee_note",
        "high_risk",
        "guarantee",
        "گرفتن سفته یا سند تضمینی",
        "سفته یا سند تضمینی که موضوع، شماره و شرط بازگرداندن آن در قرارداد نیامده باشد می‌تواند بعداً برای مطالبهٔ وجه "
        "به کار رود.",
        "رویه مراجع حل اختلاف",
        "نوشتن شماره و مبلغ سفته و قید «بابت حسن انجام کار» در قرارداد و روی سفته، همراه با زمان و شرط بازگرداندن آن",
        _guarantee,
    ),
    Rule(
        "wage_withheld",
        "high_risk",
        "deductions",
        "کسر یا ضبط حقوق",
        "ماده ۴۵ قانون کار کسر از مزد را فقط در موارد مشخصی (مانند حکم قانون، مساعده و اقساط وام) مجاز می‌داند. ضبط حقوق "
        "به‌عنوان جریمه یا خسارت در آن فهرست نیست.",
        "ماده ۴۵ قانون کار",
        "حذف بند کسر یا ضبط حقوق",
        _wage_withheld,
    ),
    Rule(
        "resignation_notice_over_month",
        "high_risk",
        "termination",
        "مهلت استعفای بیش از یک ماه",
        "بر اساس ماده ۲۱ قانون کار، کارگری که استعفا می‌دهد باید استعفای کتبی بدهد و یک ماه به کار ادامه دهد.",
        "ماده ۲۱ قانون کار",
        "اصلاح مهلت استعفا به یک ماه",
        _notice_too_long,
    ),
    Rule(
        "wage_gross_or_net",
        "ambiguous",
        "compensation",
        "روشن نبودن خالص یا ناخالص بودن حقوق",
        "بند حقوق نمی‌گوید مبلغ پیش از کسر بیمه و مالیات است یا پس از آن. این ابهام می‌تواند به اختلاف برسد.",
        "ماده ۳۴ و ۳۵ قانون کار",
        "نوشتن مبلغ ناخالص و ریز مزد پایه، مزایا و سهم بیمه",
        _gross_or_net_unclear,
    ),
)
BY_ID = {rule.id: rule for rule in RULES}


@dataclass(frozen=True, slots=True)
class Item:
    code: str
    title: str
    description: str
    citation: str
    present: re.Pattern[str]


ITEMS = (
    Item(
        "insurance",
        "بیمهٔ تأمین اجتماعی",
        "کارفرمای کارگاه مشمول مکلف است کارگر را بیمه کند. بهتر است تاریخ شروع بیمه در قرارداد بیاید.",
        "ماده ۱۴۸ قانون کار",
        re.compile("بیمه"),
    ),
    Item(
        "job_description",
        "نوع کار و شرح وظایف",
        "قرارداد باید نوع کار یا حرفه یا وظیفه‌ای را که کارگر باید به آن بپردازد مشخص کند.",
        "ماده ۱۰ قانون کار",
        re.compile(r"شرح\s*وظایف|نوع\s*کار|عنوان\s*شغل|سمت\s|موضوع\s*قرارداد"),
    ),
    Item(
        "wage",
        "مزد و لواحق آن",
        "قرارداد باید مزد یا حقوق مبنا و لواحق آن را مشخص کند.",
        "ماده ۱۰ قانون کار",
        re.compile("حقوق|دستمزد|مزد"),
    ),
    Item(
        "working_hours",
        "ساعت کار، تعطیلات و مرخصی",
        "قرارداد باید ساعت کار، تعطیلات و مرخصی‌ها را مشخص کند.",
        "ماده ۱۰ قانون کار",
        re.compile(r"ساعا?ت\s*(?:\w+\s*)?کار|\d+\s*ساعت"),
    ),
    Item(
        "workplace",
        "محل انجام کار",
        "قرارداد باید محل انجام کار را مشخص کند.",
        "ماده ۱۰ قانون کار",
        re.compile(r"محل\s*(?:انجام\s*)?(?:کار|خدمت)|کارگاه\s*واقع"),
    ),
)
ITEMS_BY_CODE = {item.code: item for item in ITEMS}

_HEADING = re.compile(r"(?=^\s*(?:ماده|بند|تبصره)\s*[\d۰-۹٠-٩]+|^\s*[\d۰-۹٠-٩]{1,2}\s*[-–.)]\s)", re.MULTILINE)
_LABEL = re.compile(r"^\s*((?:ماده|بند|تبصره)\s*[\d۰-۹٠-٩]+)")


def split_clauses(text: str) -> list[tuple[str, str]]:
    """``(label, text)`` for each sentence, with the article it stands in. OCR breaks lines mid-sentence, so a
    single line break is not a boundary; a blank line, a numbered heading and the end of a sentence are."""
    clauses: list[tuple[str, str]] = []
    for block in re.split(r"\n\s*\n", text):
        for part in _HEADING.split(block):
            heading = _LABEL.match(part)
            for sentence in re.split(r"(?<=[.؛؟!])\s+", re.sub(r"\s+", " ", part)):
                if re.search(r"\w", sentence):
                    label = heading[1].strip() if heading else f"جمله {persian_digits(len(clauses) + 1)}"
                    clauses.append((label, sentence.strip()))
    return clauses


@dataclass(frozen=True, slots=True)
class Analysis:
    clauses: list[tuple[str, str]]
    flags: list[tuple[Rule, int]]  # the rule and the index of its clause
    missing: list[Item]

    @property
    def counts(self) -> dict[str, int]:
        found = [rule.severity for rule, _ in self.flags]
        return {s: found.count(s) for s in ("conflict", "high_risk", "ambiguous", "info")} | {
            "missing": len(self.missing)
        }


def analyze(text: str) -> Analysis:
    clauses = split_clauses(text)
    flags = [
        (rule, index) for index, (_, clause) in enumerate(clauses) for rule in RULES if rule.matches(normalize(clause))
    ]
    whole = normalize(text)
    return Analysis(clauses, flags, [item for item in ITEMS if not item.present.search(whole)])

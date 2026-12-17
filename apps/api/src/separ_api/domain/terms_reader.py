"""What a contract or an offer states about pay and time, found by fixed patterns. No model reads it.

Each value comes with the words it was read from. A field the text states in two different ways is left out: the
person decides, and nothing is stored before they save it.
"""

import re
from bisect import bisect_left
from collections.abc import Callable, Iterable
from typing import Any

from separ_api.domain.text import normalize

_WORDS = {
    word: number for number, word in enumerate("یک دو سه چهار پنج شش هفت هشت نه ده یازده دوازده".split(), start=1)
}
_N = rf"(?<![\w٬,٫])(\d{{1,4}}|{'|'.join(_WORDS)})"
_IN_WORDS = r"\s*(?:\([^)]*\)\s*)?"  # «۶ (شش) ماه»
_GAP = r"[^.؛\d]{0,60}?"
_SCALE = {None: 1, "هزار": 10**3, "میلیون": 10**6, "میلیارد": 10**9}
_PAY = re.compile(
    r"(?:حقوق|دستمزد|مزد)([^.؛\d]{0,60}?)(\d{1,3}(?:[٬,،]\d{3}){1,4}|\d{1,13})\s*"
    r"(هزار|میلیون|میلیارد)?\s*(تومان|ریال)(\s*(?:(?:در|هر|برای هر) ماه|ماهانه))?"
)
_HOURS = (
    re.compile(rf"{_N}{_IN_WORDS}ساعت\s*(?:کار\s*)?(?:در\s*)?هفته"),
    re.compile(rf"(?:هفته ای|هفتگی|در هفته){_GAP}{_N}{_IN_WORDS}ساعت"),
)
_LENGTH = re.compile(rf"مدت\s*(?:این\s*)?قرارداد{_GAP}{_N}{_IN_WORDS}(ماه|سال)")
_PROBATION = re.compile(rf"آزمایشی{_GAP}{_N}{_IN_WORDS}ماه")
_LEAVE = re.compile(rf"مرخصی\s*(?:استحقاقی\s*)?(?:سالانه|سالیانه){_GAP}{_N}{_IN_WORDS}روز")
_NOTICE = re.compile(rf"استعفا{_GAP}{_N}{_IN_WORDS}(روز|ماه)")


def _number(text: str) -> int:
    return _WORDS.get(text) or int(re.sub(r"\D", "", text))


def _pay(match: re.Match[str]) -> int | None:
    if "ماه" not in match[1] + (match[5] or ""):
        return None
    if re.search(r"پایه|(?<!نا)خالص|ساعتی|روزانه|سالانه|سالیانه|[-−]\s*$", match[1]):
        return None
    # Do not choose a bound or one of two alternatives as the actual pay.
    after = match.string[match.end() : match.end() + 60]
    if re.match(r"\s*(?:تا|الی|یا|[-–—])\s*\d", after):
        return None
    irr = _number(match[2]) * _SCALE[match[3]] * (10 if match[4] == "تومان" else 1)
    return irr if 0 < irr <= 10**12 else None


def _bounded(most: int, times: dict[str, int] | None = None) -> Callable[[re.Match[str]], int | None]:
    def read(match: re.Match[str]) -> int | None:
        value = _number(match[1]) * (times[match[2]] if times else 1)
        return value if 1 <= value <= most else None

    return read


_READERS: dict[str, tuple[tuple[re.Pattern[str], ...], Callable[[re.Match[str]], int | None]]] = {
    "monthly_gross_irr": ((_PAY,), _pay),
    "weekly_hours": (_HOURS, _bounded(100)),
    "contract_months": ((_LENGTH,), _bounded(600, {"ماه": 1, "سال": 12})),
    "probation_months": ((_PROBATION,), _bounded(24)),
    "leave_days": ((_LEAVE,), _bounded(100)),
    "notice_days": ((_NOTICE,), _bounded(365, {"روز": 1, "ماه": 30})),
}


def _quote(text: str, match: re.Match[str]) -> str | None:
    """Show the original digits and spacing, including for a term late in a long clause."""
    if len(text) <= 400:
        return text
    # Matching folds whitespace and removes bidi controls, so match.end() is not
    # an offset in the original. Locate the original end once per suggested field.
    end = bisect_left(range(len(text) + 1), match.end(), key=lambda pos: len(normalize(text[:pos])))
    excerpt = text[max(0, end - 320) : end + 80].strip()
    return excerpt if match[0] in normalize(excerpt) else None


def read_terms(clauses: Iterable[tuple[str, str]]) -> list[dict[str, Any]]:
    """Only suggest unambiguous values, including when several appear in the same clause."""
    found: dict[str, dict[str, Any]] = {}
    ambiguous: set[str] = set()
    for label, text in clauses:
        plain = normalize(text)
        for field, (patterns, read) in _READERS.items():
            if field in ambiguous:
                continue
            for match in (m for pattern in patterns for m in pattern.finditer(plain)):
                value = read(match)
                if value is None:
                    continue
                if field in found:
                    if found[field]["value"] != value:
                        ambiguous.add(field)
                        break
                    continue
                quote = _quote(text, match)
                if quote is None:
                    ambiguous.add(field)
                    break
                found[field] = {"field": field, "value": value, "clause": label, "quote": quote}
    return [item for field, item in found.items() if field not in ambiguous]

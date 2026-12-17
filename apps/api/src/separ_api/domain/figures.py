"""The figures a sentence states, so that one that is not in its source can be held back.

Digits of every script, thousands separators and number words count as the same number, and a figure keeps its
unit: «یک ماه» is not «یک سال». What cannot be read with certainty counts as different, never as equal.
"""

import re
from decimal import Decimal

from separ_api.domain.text import normalize

type Figure = tuple[Decimal, str | None]

_SMALL = {
    word: value
    for value, words in {
        0: "صفر zero",
        1: "یک one",
        2: "دو two",
        3: "سه three",
        4: "چهار four",
        5: "پنج five",
        6: "شش شیش six",
        7: "هفت seven",
        8: "هشت eight",
        9: "نه nine",
        10: "ده ten",
        11: "یازده eleven",
        12: "دوازده twelve",
        13: "سیزده thirteen",
        14: "چهارده fourteen",
        15: "پانزده پونزده fifteen",
        16: "شانزده شونزده sixteen",
        17: "هفده seventeen",
        18: "هجده هیجده eighteen",
        19: "نوزده nineteen",
        20: "بیست twenty",
        30: "سی thirty",
        40: "چهل forty",
        50: "پنجاه fifty",
        60: "شصت sixty",
        70: "هفتاد seventy",
        80: "هشتاد eighty",
        90: "نود ninety",
        100: "صد یکصد",
        200: "دویست",
        300: "سیصد",
        400: "چهارصد",
        500: "پانصد",
        600: "ششصد",
        700: "هفتصد",
        800: "هشتصد",
        900: "نهصد",
    }.items()
    for word in words.split()
}
_ORDINAL = {
    word: value
    for value, words in {
        2: "دوم second",
        3: "سوم third",
        4: "چهارم fourth",
        5: "پنجم fifth",
        6: "ششم sixth",
        7: "هفتم seventh",
        8: "هشتم eighth",
        9: "نهم ninth",
        10: "دهم tenth",
        11: "یازدهم eleventh",
        12: "دوازدهم twelfth",
    }.items()
    for word in words.split()
}
_HALF = {"نیم", "نصف", "half"}
_SCALE = {
    word: value
    for value, words in {
        10**3: "هزار thousand",
        10**6: "میلیون million",
        10**9: "میلیارد billion",
    }.items()
    for word in words.split()
}
_UNIT = {
    word: unit
    for unit, words in {
        "minute": "دقیقه minute minutes",
        "hour": "ساعت ساعته ساعتی hour hours",
        "day": "روز روزه روزی day days",
        "week": "هفته week weeks",
        "month": "ماه ماهه ماهی month months",
        "year": "سال ساله سالی year years",
        "percent": "درصد درصدی % percent",
        "rial": "ریال ریالی rial rials irr",
        "toman": "تومان تومانی تومن toman tomans",
        "times": "برابر برابری times",
        "person": "نفر نفره person persons people",
    }.items()
    for word in words.split()
}
# these stand before their number
_NAME = {
    word: unit
    for unit, words in {
        "article": "ماده مواد article articles",
        "note": "تبصره note notes",
        "clause": "بند بندهای clause clauses",
    }.items()
    for word in words.split()
}
_JOIN = {"و", "and"}
_RANGE = _JOIN | {"تا", "یا", "الی", "to", "or", "-", "–"}
# «یک» and «نه» are also "a" and "no": alone they state no figure
_ALSO_WORDS = {"یک", "نه", "one"}
_TOKEN = re.compile(r"\d+(?:\.\d+)?|%|[^\W\d_]+|[-–]")


def _tokens(text: str) -> list[str]:
    text = normalize(text.replace("\u200c", " ").replace("٪", "%").replace("٫", "."))
    text = re.sub(r"[\u064b-\u065f\u0670]", "", text)
    text = re.sub(r"(?<=\d)[٬،,](?=\d{3}(?!\d))", "", text)
    text = re.sub(r"(?<=[a-z])-(?=[a-z])", " ", text)  # "forty-four"
    text = re.sub(r"%\s*(\d+(?:\.\d+)?)(?!\s*%)", r"\1 %", text)  # «٪۳۰»
    return _TOKEN.findall(text)


def _at(tokens: list[str], i: int) -> str:
    return tokens[i] if i < len(tokens) else ""


def _group(tokens: list[str], start: int) -> tuple[Decimal, int] | None:
    """Digits, or words up to 999: «صد و بیست و پنج», "two hundred and five"."""
    if _at(tokens, start)[:1].isdigit():
        return Decimal(tokens[start]), start + 1
    total, limit, end = 0, 1000, start
    while limit:
        joined = end > start and _at(tokens, end) in _JOIN
        word = _at(tokens, end + joined)
        value = _SMALL.get(word)
        if value is None or value >= limit or (end > start and not joined and not word.isascii()):
            break
        total, end = total + value, end + joined + 1
        limit = 100 if value >= 100 else 10 if value >= 20 else 0
        if _at(tokens, end) == "hundred" and total < 10:
            total, end, limit = total * 100, end + 1, 100
    return (Decimal(total), end) if end > start else None


def _number(tokens: list[str], start: int) -> tuple[Decimal, int] | None:
    """The number that starts here and where it ends: «دو میلیون و پانصد هزار»."""
    total, end, last = Decimal(0), start, Decimal("Infinity")
    while last > 1:
        joined = end > start and _at(tokens, end) in _JOIN
        first = end + joined
        if end > start and not joined and not _at(tokens, first).isascii():
            break
        group = _group(tokens, first) or ((Decimal(1), first) if _at(tokens, first) in _SCALE else None)
        if group is None:
            break
        (value, after), scale = group, Decimal(1)
        while _at(tokens, after) in _SCALE:
            scale, after = scale * _SCALE[tokens[after]], after + 1
        if value * scale >= last:
            break
        total, end, last = total + value * scale, after, scale
    return (total, end) if end > start else None


def figures(text: str) -> set[Figure]:
    tokens = _tokens(text)
    found: list[tuple[Decimal, str | None, int, int, str]] = []
    i = 0
    while i < len(tokens):
        token = tokens[i]
        read = _number(tokens, i)
        if read is None and token in _ORDINAL:
            read = Decimal(_ORDINAL[token]), i + 1
        if read is None and token in _HALF:
            read = Decimal("0.5"), i + 1
        if read is None:
            i += 1
            continue
        value, end = read
        unit = _UNIT.get(_at(tokens, end))
        if unit is None and i:
            before = tokens[i - 2] if tokens[i - 1] in ("ی", "های") and i > 1 else tokens[i - 1]
            unit = _NAME.get(before)
        alone = token if end == i + 1 else ""
        found.append((value, unit, i, end, alone))
        i = end
    # «ده تا پانزده روز» and «۳۰ (سی) روز»: the unit belongs to both; «مواد ۱۱ و ۱۲»: so does the name before
    for n in range(len(found) - 2, -1, -1):
        value, unit, start, end, alone = found[n]
        after_value, after_unit, after_start, _, _ = found[n + 1]
        joined = after_start == end + 1 and tokens[end] in _RANGE
        if unit is None and after_unit not in {None, *_NAME.values()}:
            if joined or (after_start == end and after_value == value):
                found[n] = (value, after_unit, start, end, alone)
    for n in range(1, len(found)):
        value, unit, start, end, alone = found[n]
        before_unit, before_end = found[n - 1][1], found[n - 1][3]
        if unit is None and before_unit in _NAME.values() and start == before_end + 1 and tokens[before_end] in _RANGE:
            found[n] = (value, before_unit, start, end, alone)
    return {
        (value * 10, "rial") if unit == "toman" else (value, unit)
        for value, unit, _, _, alone in found
        if unit is not None or alone not in _ALSO_WORDS
    }


def unsupported(sentence: str, *allowed: str) -> set[Figure]:
    """The figures of ``sentence`` that none of the ``allowed`` texts states."""
    known: set[Figure] = set().union(*(figures(text) for text in allowed))
    values = {value for value, _ in known}
    return {f for f in figures(sentence) if f not in known and (f[1] is not None or f[0] not in values)}

"""Persian text as people type it and OCR reads it, brought to one form for matching."""

import re
import unicodedata

_MAP = str.maketrans(
    {
        "ي": "ی",
        "ك": "ک",
        "ۀ": "ه",
        "ة": "ه",
        "‌": " ",  # zero-width non-joiner
        "‏": None,
        "‎": None,
        **{d: str(i) for i, d in enumerate("۰۱۲۳۴۵۶۷۸۹")},
        **{d: str(i) for i, d in enumerate("٠١٢٣٤٥٦٧٨٩")},
    }
)


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.translate(_MAP)).strip().lower()


_LETTERS = str.maketrans(
    {
        **dict.fromkeys("يىئ", "ی"),
        **dict.fromkeys("آأإٱ", "ا"),
        **dict.fromkeys("ۀةۂ", "ه"),
        "ك": "ک",
        "ؤ": "و",
        "ـ": None,
        **dict.fromkeys("\u200d\u200e\u200f\u00ad"),
        **{d: str(i) for i, d in enumerate("۰۱۲۳۴۵۶۷۸۹")},
        **{d: str(i) for i, d in enumerate("٠١٢٣٤٥٦٧٨٩")},
    }
)
_MARKS = re.compile(r"[\u064b-\u065f\u0670]")


def _spelled(text: str) -> str:
    folded = _MARKS.sub("", unicodedata.normalize("NFKC", text)).translate(_LETTERS)
    return re.sub(r"\s+", " ", folded).strip().lower()


def search_text(*texts: str | None) -> str:
    """What a list finds a row by: one spelling, with half-spaces both opened and closed."""
    plain = _spelled("\n".join(filter(None, texts)))
    opened, closed = plain.replace("\u200c", " "), plain.replace("\u200c", "")
    return opened if opened == closed else f"{opened} {closed}"


def search_words(query: str) -> list[str]:
    """Every one of them has to be somewhere in the search text."""
    return _spelled(query[:200]).replace("\u200c", " ").split()


def persian_digits(value: object) -> str:
    return str(value).translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))

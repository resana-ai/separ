"""Letters a person may send to an employer or to the labour office, in Persian, from their own fields only.

The sentences are drafts: nobody with legal knowledge has signed them off yet, and people are told so.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from separ_api.domain.jalali import jalali

LETTERS_DATE = date(2026, 12, 23)
LETTERS_SIGNED_OFF = False

Line = Annotated[str, Field(min_length=2, max_length=160, pattern=r"^[^\r\n]+$")]
Text = Annotated[str, Field(min_length=10, max_length=2000)]


class Fields(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    full_name: Line
    employer: Line
    written_on: date


class Resignation(Fields):
    job_title: Line
    last_day: date
    reason: Annotated[str, Field(max_length=500)] | None = None


class Certificate(Fields):
    job_title: Line
    started_on: date
    ended_on: date | None = None
    purpose: Annotated[str, Field(max_length=160)] | None = None
    with_salary: bool = False


class Objection(Fields):
    subject: Literal["wage", "dismissal", "insurance", "overtime", "other"]
    what_happened: Text
    request: Text


class OfferReply(Fields):
    """The message of the negotiation desk as a letter; it states no law, so it rests on no article."""

    message: Annotated[str, Field(min_length=10, max_length=5000)]


Kind = Literal["resignation", "certificate", "objection", "offer_reply"]
FIELDS: dict[str, type[Fields]] = {
    "resignation": Resignation,
    "certificate": Certificate,
    "objection": Objection,
    "offer_reply": OfferReply,
}
_SUBJECTS = {
    "wage": "پرداخت نشدن حقوق",
    "dismissal": "پایان همکاری",
    "insurance": "بیمهٔ تأمین اجتماعی",
    "overtime": "اضافه‌کاری",
    "other": "شرایط کار",
}


@dataclass(frozen=True, slots=True)
class Basis:
    citation: str
    note: str


BASIS = {
    "resignation": Basis(
        "ماده ۲۱ قانون کار",
        "استعفا کتبی اعلام می‌شود و کارگر تا یک ماه پس از آن به کار ادامه می‌دهد. پس گرفتن استعفا هم تا ۱۵ روز "
        "و کتبی است.",
    ),
    "certificate": Basis(
        "ماده ۱۸۷ قانون کار",
        "پس از پایان قرارداد، کارفرما به درخواست کارگر گواهی انجام کار با مدت و نوع کار می‌دهد.",
    ),
    "objection": Basis(
        "ماده ۱۵۷ قانون کار",
        "اختلاف کارگر و کارفرما نخست با سازش مستقیم پیگیری می‌شود و پس از آن در مراجع حل اختلاف ادارهٔ کار.",
    ),
}


def _resignation(f: Resignation) -> list[str]:
    reason = f" دلیل این تصمیم: {f.reason.rstrip('.')}." if f.reason else ""
    return [
        "موضوع: استعفا",
        f"به این وسیله استعفای خود را از سمت {f.job_title} اعلام می‌کنم.{reason}",
        f"آخرین روز کاری من {jalali(f.last_day)} خواهد بود. تا آن روز کارهای در دست را تکمیل می‌کنم و تحویل می‌دهم.",
        "خواهشمندم ترتیب تسویه‌حساب و صدور گواهی انجام کار داده شود.",
    ]


def _certificate(f: Certificate) -> list[str]:
    since = jalali(f.started_on)
    if f.ended_on:
        work = f"از {since} تا {jalali(f.ended_on)} در آن مجموعه با سمت {f.job_title} کار کرده‌ام."
    else:
        work = f"از {since} تاکنون در آن مجموعه با سمت {f.job_title} کار می‌کنم."
    salary = "، نوع کار و میزان حقوق" if f.with_salary else " و نوع کار"
    purpose = f" این گواهی برای {f.purpose.rstrip('.')} لازم است." if f.purpose else ""
    return [
        "موضوع: درخواست گواهی کار",
        work,
        f"خواهشمندم گواهی کار با ذکر مدت همکاری{salary} صادر شود.{purpose}",
    ]


def _objection(f: Objection) -> list[str]:
    return [
        f"موضوع: اعتراض دربارهٔ {_SUBJECTS[f.subject]}",
        f.what_happened,
        f"درخواست من: {f.request}",
        "خواهشمندم نتیجه را کتبی به من اعلام کنید.",
    ]


def _offer_reply(f: OfferReply) -> list[str]:
    # the desk's message brings its own greeting; the letter has one already
    message = re.sub(r"^\s*(?:با\s+)?سلام[^\n]*\n+", "", f.message)
    return ["موضوع: دربارهٔ پیشنهاد کار", re.sub(r"\n+\s*با (?:احترام|سپاس|تشکر)[^\n]*\s*$", "", message).strip()]


_BODIES: dict[str, Callable[..., list[str]]] = {
    "resignation": _resignation,
    "certificate": _certificate,
    "objection": _objection,
    "offer_reply": _offer_reply,
}


def render(kind: str, fields: Fields) -> str:
    return "\n\n".join(
        [
            f"تاریخ: {jalali(fields.written_on)}",
            f"به: {fields.employer}",
            "با سلام و احترام،",
            *_BODIES[kind](fields),
            f"با احترام\n{fields.full_name}",
        ]
    )

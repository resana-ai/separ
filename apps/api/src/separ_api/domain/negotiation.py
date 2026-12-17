"""A polite Persian message to the employer, put together from approved sentences only.

It never names Separ, so the employer does not learn that the person used it.
"""

from collections.abc import Sequence

from separ_api.domain.rules import Item, Rule
from separ_api.domain.text import persian_digits


def negotiation_text(rules: Sequence[Rule], missing: Sequence[Item]) -> str:
    points = [f"در خصوص «{r.title}»: {r.recommendation} (مستند به {r.citation})." for r in dict.fromkeys(rules)]
    points += [
        f"در خصوص «{i.title}»: خواهشمند است این بند مطابق {i.citation} به متن قرارداد افزوده شود." for i in missing
    ]
    if not points:
        return ""
    return "\n\n".join(
        [
            "با سلام و احترام،",
            "ضمن تشکر از پیشنهاد همکاری، پیرامون پیش‌نویس قرارداد چند نکته برای هماهنگی با قانون کار و روشن شدن تعهدات "
            "دو طرف به استحضار می‌رسد:",
            *(f"{persian_digits(n)}. {point}" for n, point in enumerate(points, start=1)),
            "پیشاپیش از توجه و همراهی شما سپاسگزارم.",
        ]
    )


def pay_message(*, current: str | None, target: str, market: str | None, reasons: Sequence[str]) -> str:
    """A request for better pay, from the person's own reasons and a reported figure when there is one."""
    asked = (
        f"پیشنهاد فعلی {current} در ماه است و درخواست من {target} در ماه است."
        if current
        else (f"درخواست من {target} در ماه است.")
    )
    why = [r.rstrip(".") + "." for r in reasons] + ([market] if market else [])
    out = ["با سلام و احترام،", "از پیشنهاد همکاری شما سپاسگزارم و به این همکاری علاقه‌مندم. " + asked]
    if why:
        out += ["دلیل‌های من:", *(f"{persian_digits(n)}. {point}" for n, point in enumerate(why, start=1))]
    out.append("خوشحال می‌شوم دربارهٔ آن گفت‌وگو کنیم.")
    return "\n\n".join(out)

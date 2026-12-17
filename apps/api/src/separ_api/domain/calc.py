"""Pay, severance and yearly bonus. Pure arithmetic in rials: no network, no model.

Every yearly number comes from a published rule set. Nothing here has a default year or a built-in table.
"""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from itertools import pairwise
from typing import Any

# True only after a person with legal knowledge has checked the formulas in this file. People are told when it is not.
FORMULAS_SIGNED_OFF = False
# article 59 of the Labour Code: an hour of overtime is paid 40 percent above an ordinary one
_OVERTIME = Decimal("1.4")

# the keys Separ reads from the ``values`` of Core's labour-law pack
REQUIRED = (
    "minimum_daily_wage_irr",
    "minimum_monthly_wage_irr",
    "child_allowance_daily_factor",
    "insurance_employee_rate",
    "tax_bracket_1_up_to_irr",
    "tax_bracket_1_rate",
)


class IncompleteTable(ValueError):
    """The pack lacks numbers the calculators need, or has them in an impossible order."""


@dataclass(frozen=True, slots=True)
class Table:
    year: int
    source: str
    minimum_daily_wage: Decimal
    minimum_monthly_wage: Decimal
    child_allowance_daily_factor: Decimal
    insurance_employee_rate: Decimal
    # monthly taxable pay up to the limit at the rate; the last bracket has no limit
    tax_brackets: tuple[tuple[Decimal | None, Decimal], ...]


def table_from(values: dict[str, Any], *, year: int, source: str) -> Table:
    """Brackets are numbered: ``tax_bracket_<n>_up_to_irr`` and ``tax_bracket_<n>_rate``, the last without a limit."""
    if missing := [key for key in REQUIRED if key not in values]:
        raise IncompleteTable(f"the pack has no {', '.join(missing)}")
    try:
        number = {key: Decimal(str(value)) for key, value in values.items()}
    except InvalidOperation as exc:
        raise IncompleteTable("all yearly figures must be numeric") from exc
    if any(not value.is_finite() for value in number.values()):
        raise IncompleteTable("yearly figures must be finite")
    brackets: list[tuple[Decimal | None, Decimal]] = []
    while (rate := number.get(f"tax_bracket_{len(brackets) + 1}_rate")) is not None:
        limit = number.get(f"tax_bracket_{len(brackets) + 1}_up_to_irr")
        brackets.append((limit, rate))
        if limit is None:
            break
    fields = {f"tax_bracket_{i}_rate" for i in range(1, len(brackets) + 1)}
    fields.update(f"tax_bracket_{i}_up_to_irr" for i in range(1, len(brackets)))
    if fields != {k for k in number if k.startswith("tax_bracket_")}:
        raise IncompleteTable("tax brackets must be consecutive and end with one that has no upper limit")
    limits = [limit for limit, _ in brackets if limit is not None]
    if any(high <= low for low, high in pairwise([Decimal(0), *limits])):
        raise IncompleteTable("tax brackets must rise and end with one that has no upper limit")
    rates = [rate for _, rate in brackets] + [number["insurance_employee_rate"]]
    if (
        any(not 0 <= rate < 1 for rate in rates)
        or min(number["minimum_daily_wage_irr"], number["minimum_monthly_wage_irr"]) <= 0
    ):
        raise IncompleteTable("rates must be fractions between 0 and 1, and wages positive")
    if number["child_allowance_daily_factor"] < 0:
        raise IncompleteTable("the child allowance factor cannot be negative")
    return Table(
        year=year,
        source=source,
        minimum_daily_wage=number["minimum_daily_wage_irr"],
        minimum_monthly_wage=number["minimum_monthly_wage_irr"],
        child_allowance_daily_factor=number["child_allowance_daily_factor"],
        insurance_employee_rate=number["insurance_employee_rate"],
        tax_brackets=tuple(brackets),
    )


def _rial(value: Decimal) -> int:
    return int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def compute_tax(taxable: Decimal, table: Table) -> int:
    tax, floor = Decimal(0), Decimal(0)
    for limit, rate in table.tax_brackets:
        ceiling = taxable if limit is None else min(taxable, limit)
        if ceiling > floor:
            tax += (ceiling - floor) * rate
        if limit is None or taxable <= limit:
            break
        floor = limit
    return _rial(tax)


def compute_net_pay(gross_salary: int, children_count: int, table: Table) -> dict[str, Any]:
    gross = Decimal(gross_salary)
    insurance = _rial(gross * table.insurance_employee_rate)
    taxable = gross_salary - insurance
    tax = compute_tax(Decimal(taxable), table)
    child_allowance = _rial(children_count * table.minimum_daily_wage * table.child_allowance_daily_factor)
    return {
        "year": table.year,
        "gross_salary": gross_salary,
        "social_security_employee": insurance,
        "taxable_salary": taxable,
        "tax_amount": tax,
        "child_allowance": child_allowance,
        "net_pay": gross_salary - insurance - tax + child_allowance,
        "breakdown": [
            {"item": "حقوق ناخالص", "amount": gross_salary, "type": "credit"},
            {
                "item": "بیمه سهم کارگر",
                "amount": -insurance,
                "type": "debit",
                "source": "ماده ۲۸ قانون تأمین اجتماعی",
            },
            {"item": "مالیات بر درآمد حقوق", "amount": -tax, "type": "debit", "source": table.source},
            {
                "item": "حق اولاد",
                "amount": child_allowance,
                "type": "credit",
                "source": "ماده ۸۶ قانون تأمین اجتماعی",
            },
        ],
    }


def compute_severance(base_salary: int, days_worked: int) -> dict[str, Any]:
    base = Decimal(base_salary)
    return {
        "base_monthly_salary": base_salary,
        "days_worked": days_worked,
        "daily_rate": _rial(base / 30),
        "severance_amount": _rial(base / 365 * days_worked),
        "formula": "(پایه‌حقوق ماهانه / ۳۶۵) × تعداد روزهای کارکرد",
        "citation": "ماده ۲۴ قانون کار",
    }


def compute_eidi(base_salary: int, days_worked: int, table: Table) -> dict[str, Any]:
    ceiling = table.minimum_monthly_wage * 3
    annual = min(Decimal(base_salary) * 2, ceiling)
    return {
        "year": table.year,
        "base_monthly_salary": base_salary,
        "days_worked": days_worked,
        "annual_full_eidi": _rial(annual),
        "eidi_amount": _rial(annual / 365 * days_worked),
        "legal_ceiling": _rial(ceiling),
        "formula": "(عیدی سالانه کامل / ۳۶۵) × روزهای کارکرد",
        "citation": "قانون نحوه پرداخت عیدی و پاداش سالانه کارگران مصوب ۱۳۷۰",
    }


def compute_scenario(
    *,
    monthly_pay: int,
    base_salary: int,
    weekly_hours: int,
    children_count: int,
    raise_percent: Decimal,
    new_weekly_hours: int,
    overtime_hours: int,
    worked: tuple[int, int] | None,
    table: Table,
) -> dict[str, Any]:
    """A month of pay before and after a change. ``worked`` is the days worked in all and in the year of leaving,
    when the person leaves. Part-time pay is in proportion to the hours; an ordinary month is 30 days of a
    six-day week, so 44 hours a week make 220 hours."""
    factor = (1 + raise_percent / 100) * new_weekly_hours / weekly_hours
    new_pay = _rial(monthly_pay * factor)
    new_base = _rial(base_salary * factor)
    hourly = Decimal(new_base) / (new_weekly_hours * 5)
    overtime = _rial(hourly * _OVERTIME * overtime_hours)
    before = compute_net_pay(monthly_pay, children_count, table)
    after = compute_net_pay(new_pay + overtime, children_count, table)
    citations = []
    if new_weekly_hours != weekly_hours:
        citations.append("ماده ۳۹ قانون کار")
    if overtime_hours:
        citations.append("ماده ۵۹ قانون کار")
    leaving = None
    if worked:
        severance = compute_severance(new_base, worked[0])
        eidi = compute_eidi(new_base, min(worked[1], 365), table)
        citations += [severance["citation"], eidi["citation"]]
        leaving = {
            "days_worked": worked[0],
            "days_this_year": worked[1],
            "severance_amount": severance["severance_amount"],
            "eidi_amount": eidi["eidi_amount"],
            "total": severance["severance_amount"] + eidi["eidi_amount"],
        }
    return {
        "year": table.year,
        "before": {"gross": monthly_pay, "net": before["net_pay"]},
        "after": {
            "gross": new_pay + overtime,
            "pay": new_pay,
            "base": new_base,
            "hourly": _rial(hourly),
            "overtime": overtime,
            "net": after["net_pay"],
        },
        "net_pay": after["net_pay"],
        "difference": after["net_pay"] - before["net_pay"],
        "leaving": leaving,
        "citations": citations,
    }

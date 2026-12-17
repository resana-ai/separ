"""Dates in the Persian calendar."""

from datetime import date, timedelta

from separ_api.domain.text import persian_digits


def parts(day: date) -> tuple[int, int, int]:
    """Year, month and day. The 33-year cycle matches the official calendar for 1178 to 1633."""
    days = day.toordinal() - date(1600, 3, 20).toordinal()  # since 1 Farvardin 979
    year = 979 + 33 * (days // 12053)
    days %= 12053
    year += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        year += (days - 1) // 365
        days = (days - 1) % 365
    month, of_month = (days // 31, days % 31) if days < 186 else (6 + (days - 186) // 30, (days - 186) % 30)
    return year, month + 1, of_month + 1


def jalali(day: date) -> str:
    """As ۱۴۰۵/۱۰/۰۲."""
    year, month, of_month = parts(day)
    return persian_digits(f"{year}/{month:02}/{of_month:02}")


def year_start(day: date) -> date:
    """1 Farvardin of the year ``day`` is in."""
    _, month, of_month = parts(day)
    before = 31 * (month - 1) if month <= 7 else 186 + 30 * (month - 7)
    return day - timedelta(days=before + of_month - 1)


def add_months(day: date, months: int) -> date:
    """The same day of a later Persian month, or that month's last day when it is shorter."""
    year, month, of_month = parts(day)
    ahead = month - 1 + months
    target = (year + ahead // 12, ahead % 12 + 1)
    # every Persian month has 29 to 31 days, so walking from below reaches the target in a few steps
    guess = day + timedelta(days=int(months * 30.4) - 15)
    while parts(guess)[:2] < target:
        guess += timedelta(days=1)
    while parts(guess)[:2] > target:
        guess -= timedelta(days=1)
    guess -= timedelta(days=parts(guess)[2] - 1)
    while parts(guess)[2] < of_month and parts(guess + timedelta(days=1))[:2] == target:
        guess += timedelta(days=1)
    return guess

"""A calendar file (RFC 5545) of the dates a person saved."""

from collections.abc import Iterable
from datetime import UTC, date, datetime, timedelta
from typing import NamedTuple


class Entry(NamedTuple):
    uid: str
    title: str
    note: str | None
    day: date
    remind_on: date | None


def _text(value: str) -> str:
    for char, escaped in (("\\", "\\\\"), (";", "\\;"), (",", "\\,"), ("\r\n", "\\n"), ("\n", "\\n")):
        value = value.replace(char, escaped)
    return value


def _fold(line: str) -> str:
    """At most 75 bytes a line, never inside a character."""
    out, size = [""], 0
    for char in line:
        length = len(char.encode())
        if size + length > 74:
            out.append(" ")
            size = 1
        out[-1] += char
        size += length
    return "\r\n".join(out)


def build(entries: Iterable[Entry], *, name: str, made_at: datetime) -> str:
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Resana//Separ//FA",
        "CALSCALE:GREGORIAN",
        f"X-WR-CALNAME:{_text(name)}",
    ]
    stamp = f"{made_at.astimezone(UTC):%Y%m%dT%H%M%SZ}"
    for entry in entries:
        lines += [
            "BEGIN:VEVENT",
            f"UID:{entry.uid}@separ.resana",
            f"DTSTAMP:{stamp}",
            f"DTSTART;VALUE=DATE:{entry.day:%Y%m%d}",
            f"DTEND;VALUE=DATE:{entry.day + timedelta(days=1):%Y%m%d}",
            f"SUMMARY:{_text(entry.title)}",
            "TRANSP:TRANSPARENT",
        ]
        if entry.note:
            lines.append(f"DESCRIPTION:{_text(entry.note)}")
        if entry.remind_on:
            days = (entry.day - entry.remind_on).days
            # nine in the morning of the day to be reminded
            trigger = f"-P{days - 1}DT15H" if days else "PT9H"
            lines += ["BEGIN:VALARM", "ACTION:DISPLAY", f"TRIGGER:{trigger}", f"DESCRIPTION:{_text(entry.title)}"]
            lines.append("END:VALARM")
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    return "\r\n".join(_fold(line) for line in lines) + "\r\n"

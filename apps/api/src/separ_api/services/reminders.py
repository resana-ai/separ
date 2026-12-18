"""Dates to remember, and what other products report: an offer to review, a contract to check."""

import uuid
from datetime import date, datetime, timedelta
from typing import Any, Literal

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from separ_api import outbox
from separ_api.core_auth import Principal
from separ_api.crypto import cipher_for
from separ_api.domain.calendar_file import Entry, build
from separ_api.domain.jalali import add_months, jalali
from separ_api.domain.text import search_text
from separ_api.errors import Problem
from separ_api.models import Letter, LinkedApplication, Reminder, UserKey
from separ_api.services import cases, offers
from separ_api.services.common import Page, not_found, notify, now
from separ_api.services.history import newest_matches
from separ_api.services.reference import TEHRAN, today

Topic = Literal[
    "answer_offer", "sign_contract", "probation_end", "renewal", "notice", "contract_end", "complaint", "other"
]
_TITLES = {
    "answer_offer": ("جواب دادن به پیشنهاد کار", "Answer the offer"),
    "sign_contract": ("امضای قرارداد", "Sign the contract"),
    "probation_end": ("پایان دورهٔ آزمایشی", "Probation ends"),
    "renewal": ("گفت‌وگو دربارهٔ تمدید قرارداد", "Talk about renewing the contract"),
    "notice": ("آخرین روز برای اعلام خروج", "Last day to give notice"),
    "contract_end": ("پایان قرارداد", "Contract ends"),
    "complaint": ("مهلت ثبت شکایت", "Deadline for a complaint"),
    "other": ("تاریخ ثبت‌شده در سپر", "A date saved in Separ"),
}
_SEARCH_TITLES = {
    **_TITLES,
    "answer_offer": ("جواب دادن به آفر", "Answer an offer"),
    "probation_end": ("پایان دورهٔ آزمایشی", "End of the trial period"),
    "renewal": ("تمدید قرارداد", "Contract renewal"),
    "notice": ("آخرین روز برای خبر دادن ترک کار", "Last day to give notice"),
    "other": ("موضوع دیگر", "Something else"),
    "offer_stage": ("یک درخواست شغلی شما به مرحلهٔ پیشنهاد رسید", "One of your applications reached the offer stage"),
    "offer_accepted": ("یک پیشنهاد کار را قبول کردید", "You accepted a job offer"),
}
_SOURCES = {"core": "رسانا Resana", "jooya": "جویا", "separ": "سپر", "jaryan": "جریان", "pazira": "پذیرا"}
_RENEWAL_AHEAD = timedelta(days=45)  # when to start talking, before the contract ends


async def owned(session: AsyncSession, user_id: str, reminder_id: uuid.UUID) -> Reminder:
    row = await session.scalar(select(Reminder).where(Reminder.id == reminder_id, Reminder.user_id == user_id))
    if row is None:
        raise not_found("Reminder")
    return row


async def listing(
    session: AsyncSession,
    user_id: str,
    case_id: uuid.UUID | None = None,
    *,
    limit: int | None = 200,
    offset: int = 0,
    week: int | None = None,
) -> list[dict[str, Any]]:
    """Open ones first, the nearest date at the top."""
    query = select(Reminder).where(Reminder.user_id == user_id)
    if case_id:
        query = query.where(Reminder.case_id == case_id)
    if week is not None:
        query = query.where(_during_week(week))
    query = query.order_by(
        Reminder.status.desc(), Reminder.due_on.nulls_first(), Reminder.created_at.desc(), Reminder.id
    )
    rows = (await session.scalars(query.limit(limit).offset(offset))).all()
    cipher = await cipher_for(session, user_id) if any(r.note_enc for r in rows) else None
    items = [_view(r, cipher.open(r.note_enc) if cipher and r.note_enc else None) for r in rows]
    await _link_letters(session, user_id, items)
    return items


def _during_week(week: int) -> Any:
    day = today()
    start = day - timedelta(days=(day.weekday() - 5) % 7) + timedelta(weeks=week)
    return Reminder.due_on.between(start, start + timedelta(days=6))


async def _link_letters(session: AsyncSession, user_id: str, items: list[dict[str, Any]]) -> None:
    cases = {item["case_id"] for item in items if item["case_id"] and item["kind"] == "deadline"}
    if not cases:
        return
    rows = await session.execute(
        select(Letter.case_id, Letter.id, Letter.kind, Letter.created_at)
        .where(Letter.case_id.in_(cases), Letter.user_id == user_id)
        .order_by(Letter.created_at.desc(), Letter.id)
    )
    grouped: dict[uuid.UUID, list[dict[str, Any]]] = {}
    for case_id, id_, kind, at in rows:
        if case_id is not None:
            grouped.setdefault(case_id, []).append({"id": id_, "kind": kind, "created_at": at})
    for item in items:
        if item["kind"] == "deadline":
            item["letters"] = grouped.get(item["case_id"], [])


def _view(r: Reminder, note: str | None) -> dict[str, Any]:
    return {
        "id": r.id,
        "kind": r.kind,
        "topic": r.topic,
        "note": note,
        "source": r.source,
        "occurred_at": r.occurred_at,
        "due_on": r.due_on,
        "remind_on": r.remind_on,
        "schedule_history": r.schedule_history,
        "days_left": (r.due_on - today()).days if r.due_on else None,
        "status": r.status,
        "case_id": r.case_id,
        "created_at": r.created_at,
    }


async def search_history(
    session: AsyncSession,
    user_id: str,
    query: str,
    cursor: uuid.UUID | None,
    limit: int,
    case_id: uuid.UUID | None,
    *,
    week: int | None = None,
) -> Page:
    cipher = await cipher_for(session, user_id)
    owned = select(Reminder).where(Reminder.user_id == user_id)
    if case_id:
        owned = owned.where(Reminder.case_id == case_id)
    if week is not None:
        owned = owned.where(_during_week(week))

    def describe(row: Reminder) -> tuple[str, dict[str, Any]]:
        note = cipher.open(row.note_enc) if row.note_enc else None
        occurred = row.occurred_at.astimezone(TEHRAN).date() if row.occurred_at else None
        dates = [value for day in (row.due_on, row.remind_on, occurred) if day for value in (str(day), jalali(day))]
        topic = row.topic or row.kind
        text = search_text(
            note, row.source, _SOURCES.get(row.source), topic.replace("_", " "), *_SEARCH_TITLES.get(topic, ()), *dates
        )
        return text, _view(row, note)

    page = await newest_matches(session, owned, Reminder.created_at, query, cursor, limit, describe)
    await _link_letters(session, user_id, page.items)
    return page


async def add(
    session: AsyncSession,
    principal: Principal,
    *,
    topic: Topic,
    due_on: date,
    days_before: int,
    note: str | None,
    case_id: uuid.UUID | None,
    require_open_case: bool = False,
) -> uuid.UUID:
    if due_on < today():
        raise Problem(422, "date-in-the-past", "The date has already passed")
    if case_id:
        case = await cases.owned_case(session, principal.sub, case_id, for_update=True)
        if require_open_case and case.status != "open":
            raise Problem(409, "conflict", "The selected case is archived. Choose an open case.")
    row = Reminder(
        id=uuid.uuid4(),
        user_id=principal.sub,
        kind="deadline",
        topic=topic,
        note_enc=(await cipher_for(session, principal.sub)).seal(note) if note else None,
        source="separ",
        due_on=due_on,
        remind_on=due_on - timedelta(days=days_before),
        status="open",
        case_id=case_id,
    )
    session.add(row)
    await session.commit()
    return row.id


async def reschedule(
    session: AsyncSession, principal: Principal, reminder_id: uuid.UUID, due_on: date, days_before: int, revision: int
) -> None:
    row = await session.scalar(
        select(Reminder).where(Reminder.id == reminder_id, Reminder.user_id == principal.sub).with_for_update()
    )
    if not row:
        raise not_found("Reminder")
    if row.kind != "deadline" or row.status != "open" or revision != len(row.schedule_history):
        raise Problem(409, "conflict", "The reminder changed. Review the current schedule.")
    if due_on < today():
        raise Problem(422, "date-in-the-past", "The date has already passed")
    remind_on = due_on - timedelta(days=days_before)
    if row.due_on == due_on and row.remind_on == remind_on:
        return
    previous = {"due_on": str(row.due_on), "remind_on": str(row.remind_on), "changed_at": now().isoformat()}
    row.schedule_history = [*row.schedule_history, previous]
    row.due_on, row.remind_on, row.notified_at = due_on, remind_on, None
    await session.commit()


async def set_status(session: AsyncSession, principal: Principal, reminder_id: uuid.UUID, status: str) -> None:
    (await owned(session, principal.sub, reminder_id)).status = status
    await session.commit()


async def remove(session: AsyncSession, principal: Principal, reminder_id: uuid.UUID) -> None:
    await session.delete(await owned(session, principal.sub, reminder_id))
    await session.commit()


async def suggested(session: AsyncSession, principal: Principal, case_id: uuid.UUID) -> list[dict[str, Any]]:
    """Dates that follow from the terms the person entered. None is saved until they say so."""
    case = await cases.owned_case(session, principal.sub, case_id)
    terms = await offers.terms_of(session, case)
    if terms is None or terms.starts_on is None:
        return []
    dates: list[tuple[str, date]] = []
    if terms.probation_months:
        dates.append(("probation_end", add_months(terms.starts_on, terms.probation_months) - timedelta(days=1)))
    if terms.contract_months:
        end = add_months(terms.starts_on, terms.contract_months) - timedelta(days=1)
        if end - _RENEWAL_AHEAD > terms.starts_on:
            dates.append(("renewal", end - _RENEWAL_AHEAD))
        if terms.notice_days:
            dates.append(("notice", end - timedelta(days=terms.notice_days)))
        dates.append(("contract_end", end))
    kept = await session.execute(select(Reminder.topic, Reminder.due_on).where(Reminder.case_id == case.id))
    saved = {(topic, due) for topic, due in kept}
    return [{"topic": t, "due_on": d} for t, d in dates if d >= today() and (t, d) not in saved]


async def calendar(session: AsyncSession, principal: Principal, *, english: bool, case_id: uuid.UUID | None) -> str:
    """The open dates as a calendar file. What a date is about is in it, so the person decides where it goes."""
    if case_id:
        await cases.owned_case(session, principal.sub, case_id)
    entries = [
        Entry(str(r["id"]), _TITLES[r["topic"] or "sign_contract"][english], r["note"], r["due_on"], r["remind_on"])
        for r in await listing(session, principal.sub, case_id)
        if r["due_on"] and r["status"] == "open"
    ]
    if not entries:
        raise Problem(409, "nothing-to-export", "There is no open date to export")
    return build(entries, name="Separ" if english else "سپر", made_at=now())


# ---- what other products report ------------------------------------------------------------------


async def link_application(session: AsyncSession, *, application_id: str, user_id: str) -> None:
    """Kept only for people who already use Separ: nobody else's applications are known here."""
    if await session.get(UserKey, user_id) is None:
        return
    row = insert(LinkedApplication).values(application_id=application_id, user_id=user_id)
    await session.execute(row.on_conflict_do_nothing())


async def application_moved(session: AsyncSession, *, application_id: str, status: str, at: datetime) -> None:
    """At the offer stage the person is reminded to review it. At any other stage that reminder is over."""
    linked = await session.get(LinkedApplication, application_id)
    if linked is None:
        return
    waiting = (Reminder.ref == application_id, Reminder.kind == "offer_stage", Reminder.status == "open")
    if status != "offer":
        await session.execute(update(Reminder).where(*waiting).values(status="done"))
        return
    if await session.scalar(select(Reminder.id).where(*waiting).limit(1)):
        return
    session.add(
        Reminder(
            id=uuid.uuid4(),
            user_id=linked.user_id,
            kind="offer_stage",
            source="core",
            ref=application_id,
            occurred_at=at,
            status="open",
            notified_at=now(),
        )
    )
    await notify(
        linked.user_id,
        "offer_to_review",
        fa="یکی از درخواست‌های شغلی شما به مرحلهٔ پیشنهاد رسید. قبل از جواب دادن، پیشنهاد را بررسی کنید.",
        en="One of your job applications reached the offer stage. Review the offer before you answer.",
        path="/reminders",
        key=f"separ-offer-{application_id}-{at.isoformat()}",
    )


async def offer_accepted(
    session: AsyncSession, *, new_hire_id: str, user_id: str, start_date: date, at: datetime
) -> None:
    """The person accepted an offer in Pazira: the contract should be checked before the first day."""
    session.add(
        Reminder(
            id=uuid.uuid4(),
            user_id=user_id,
            kind="offer_accepted",
            source="pazira",
            ref=new_hire_id,
            occurred_at=at,
            due_on=start_date,
            status="open",
            notified_at=now(),
        )
    )
    await notify(
        user_id,
        "contract_to_check",
        fa="پیشنهاد کار را قبول کردید. قبل از شروع کار، متن قرارداد را بررسی کنید.",
        en="You accepted an offer. Check the contract before you start.",
        path="/reminders",
        key=f"separ-accepted-{new_hire_id}",
    )


# ---- the worker's side ---------------------------------------------------------------------------


async def remind_next(maker: async_sessionmaker[AsyncSession]) -> bool:
    """Send one reminder whose day has come. False when there is none."""
    async with maker() as session, session.begin():
        row = await session.scalar(
            select(Reminder)
            .where(Reminder.status == "open", Reminder.notified_at.is_(None), Reminder.remind_on <= today())
            .order_by(Reminder.remind_on)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        if row is None:
            return False
        row.notified_at = now()
        user_id, reminder_id = row.user_id, row.id
        revision = len(row.schedule_history)
        path = f"/cases/{row.case_id}?view=dates" if row.case_id else "/reminders"
        # for the person's automations and the products they use; the notice itself goes through Core below
        about = {"case_id": str(row.case_id)} if row.case_id else {}
        outbox.publish(
            session,
            "separ.deadline.approaching",
            case_id=str(row.case_id or reminder_id),
            subject=f"reminder/{reminder_id}",
            data={"reminder_id": str(reminder_id), "user_id": user_id}
            | about
            | {"topic": row.topic or "other", "due_on": str(row.due_on)},
        )
    await notify(
        user_id,
        "deadline",
        fa="یکی از تاریخ‌هایی که در سپر ثبت کرده‌اید نزدیک است.",
        en="A date you saved in Separ is close.",
        path=path,
        key=f"separ-deadline-{reminder_id}" + (f":{revision}" if revision else ""),
    )
    return True

"""What has to hold with many people at once: pages, query counts, connections, pace and several workers."""

import asyncio
import contextlib
import logging
import uuid
from datetime import timedelta

from conftest import auth, new_case, reviewed_case, run_jobs, upload, verified_lawyer
from sqlalchemy import event, func, select, update
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from test_help import QUESTION, approve_provisions, says

from separ_api import db, worker
from separ_api.crypto import cipher_for
from separ_api.models import Case, Lawyer, OutboxEvent, ProcessedEvent, RateWindow
from separ_api.services.common import now
from separ_api.services.questions import answer_next
from separ_api.settings import get_settings
from separ_api.worker import prune


async def test_a_list_is_read_page_by_page(client):
    made = [await new_case(client, title=str(n)) for n in range(5)]
    seen, cursor = [], None
    while True:
        query = {"limit": 2} | ({"cursor": cursor} if cursor else {})
        page = (await client.get("/v1/cases", params=query, headers=auth())).json()
        assert len(page["items"]) <= 2
        seen += [item["id"] for item in page["items"]]
        cursor = page.get("next_cursor")
        if cursor is None:
            break
    assert seen == made[::-1]
    for address in ("cases", "letters", "questions", "calculations"):
        broken = await client.get(f"/v1/{address}", params={"cursor": "nonsense"}, headers=auth())
        assert broken.status_code == 422, address
    assert (await client.get("/v1/cases", params={"limit": 1000}, headers=auth())).status_code == 422


async def test_lawyers_are_read_page_by_page(client):
    first, second = await verified_lawyer(client), await verified_lawyer(client, "usr_lawyer2")
    rest = (await client.get("/v1/lawyers", params={"after": first})).json()
    assert [row["id"] for row in rest] == [second]


async def test_a_longer_list_asks_no_more_questions_of_the_database(client, maker):
    asked = []
    event.listen(db.engine().sync_engine, "before_cursor_execute", lambda *a: asked.append(a[2]))

    async def cost(path):
        asked.clear()
        assert (await client.get(path, headers=auth())).status_code == 200
        return len(asked)

    await new_case(client)
    few = [await cost(path) for path in ("/v1/cases", "/v1/advice")]
    for _ in range(4):
        await new_case(client)
    assert [await cost(path) for path in ("/v1/cases", "/v1/advice")] == few


async def test_no_connection_waits_for_core_or_a_model(client, maker, core, shafaf, monkeypatch):
    await approve_provisions(client, maker)
    held, route = [], core.route

    def watched(method, path, body):
        if db.engine().pool.checkedout():
            held.append(f"{method} {path}")
        return route(method, path, body)

    monkeypatch.setattr(core, "route", watched)
    core.ai = says(("پاسخ", 1, []))
    member = auth() | {"X-Resana-Org": "org_1"}
    case_id = await new_case(client)
    assert (await upload(client, case_id, headers=member)).status_code == 202
    assert (await client.post("/v1/questions", json=QUESTION, headers=member)).status_code == 200
    await run_jobs(maker)
    assert (await client.get("/v1/questions", headers=auth())).json()["items"][0]["status"] == "answered"
    assert (await client.delete(f"/v1/cases/{case_id}", headers=auth())).status_code == 204
    await run_jobs(maker)
    assert core.files == {}
    assert held == []


async def test_two_workers_answer_a_question_once(client, maker, core):
    await approve_provisions(client, maker)
    core.ai = says(("پاسخ", 1, []))
    await client.post("/v1/questions", json=QUESTION, headers=auth())
    assert sorted(await asyncio.gather(*(answer_next(maker) for _ in range(3)))) == [False, False, True]
    assert len(core.calls("POST", "/ai/chat/completions")) == 1


async def test_a_person_writes_only_so_often_in_a_minute(client, maker, monkeypatch):
    monkeypatch.setattr(get_settings(), "PERSON_WRITES_PER_MINUTE", 2)
    body = {"title": "قرارداد"}
    codes = [(await client.post("/v1/cases", json=body, headers=auth())).status_code for _ in range(3)]
    assert codes == [201, 201, 429]
    refused = await client.post("/v1/cases", json=body, headers=auth())
    assert (refused.json()["code"], refused.headers["retry-after"]) == ("too_many_requests", "60")
    assert (await client.get("/v1/cases", headers=auth())).status_code == 200
    assert (await client.post("/v1/cases", json=body, headers=auth("usr_2"))).status_code == 201
    async with maker() as session, session.begin():
        await session.execute(
            update(RateWindow).values(started_at=RateWindow.started_at - func.make_interval(0, 0, 0, 0, 0, 2))
        )
    assert (await client.post("/v1/cases", json=body, headers=auth())).status_code == 201


async def test_a_company_has_its_own_pace_for_ai_work_and_only_members_count(client, maker, core, monkeypatch):
    monkeypatch.setattr(get_settings(), "COMPANY_AI_PER_MINUTE", 1)

    async def ask(sub):
        headers = auth(sub) | {"X-Resana-Org": "org_1"}
        return (await client.post("/v1/questions", json=QUESTION, headers=headers)).status_code

    core.role = ""
    assert [await ask("usr_stranger") for _ in range(2)] == [200, 200]
    core.role = "member"
    assert [await ask("usr_1"), await ask("usr_2")] == [200, 429]


async def test_old_rows_are_removed(client, maker):
    await reviewed_case(client, maker)
    async with maker() as session, session.begin():
        await session.execute(update(OutboxEvent).values(published_at=now()))
        first = await session.scalar(select(func.min(OutboxEvent.seq)))
        old = OutboxEvent.published_at - func.make_interval(0, 0, 0, 31)
        await session.execute(update(OutboxEvent).where(OutboxEvent.seq == first).values(published_at=old))
        session.add(ProcessedEvent(event_id="evt_old", processed_at=now().replace(year=2020)))
    await prune(maker)
    async with maker() as session:
        assert await session.scalar(select(func.count()).select_from(OutboxEvent)) == 1
        assert await session.scalar(select(func.count()).select_from(ProcessedEvent)) == 0


async def test_a_worker_outlives_a_database_that_is_away_at_the_start(client, maker, monkeypatch, caplog):
    """It logs the failure and tries again, more slowly each time, and works as soon as the database answers."""
    monkeypatch.setattr(worker, "_IDLE", 0.01)
    away = create_async_engine("postgresql+asyncpg://separ@127.0.0.1:1/none")
    async with maker() as session, session.begin():
        session.add(RateWindow(key="old", started_at=now() - timedelta(days=2), count=1))
    tries, done = [], asyncio.Event()

    async def step() -> bool:
        tries.append(len(tries))
        if len(tries) == 1:
            raise TimeoutError  # what a database too busy to greet the worker looks like
        await prune(maker if len(tries) > 3 else async_sessionmaker(away))
        done.set()
        return False

    with caplog.at_level(logging.ERROR, logger=worker.__name__):
        task = asyncio.create_task(worker._forever("pruning", step))
        await asyncio.wait_for(done.wait(), 10)
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task
    await away.dispose()
    assert [record.getMessage() for record in caplog.records] == [
        f"pruning failed, trying again in {wait:.0f} s" for wait in (0.01, 0.02, 0.04)
    ]
    async with maker() as session:
        assert await session.scalar(select(func.count()).select_from(RateWindow)) == 0


async def test_cases_are_searched_whole_and_not_only_the_first_page(client, maker):
    first = await new_case(client, title="قرارداد شرکت\u200cهای آزمایشی ۱۲۳ Alpha_1")
    async with maker() as session, session.begin():  # not one by one: a person may not create so many in a minute
        cipher, start = await cipher_for(session, "usr_owner"), now()
        session.add_all(
            Case(
                user_id="usr_owner",
                kind="offer" if n % 2 else "contract",
                title_enc=cipher.seal(f"Case {n}"),
                created_at=start + timedelta(seconds=n + 1),
                updated_at=start + timedelta(seconds=n + 1),
            )
            for n in range(120)
        )
    await new_case(client, auth("usr_2"), title="Alpha_1")  # somebody else's

    async def find(**params):
        answer = await client.get("/v1/cases", params=params, headers=auth())
        assert answer.status_code == 200, answer.text
        return answer.json()

    page = await find()
    assert (len(page["items"]), page["total"]) == (50, 121)
    assert first not in [row["id"] for row in page["items"]]
    for typed in ("شركت", "شرکت های", "شرکتهای", "ازمایشی", "آزمایشی 123", "١٢٣", "ALPHA", "pha_1"):
        found = await find(q=typed)
        assert ([row["id"] for row in found["items"]], found["total"]) == ([first], 1), typed
    assert (await find(q="حقوق"))["total"] == 0
    assert (await find(q="case", kind="offer"))["total"] == 60
    assert (await find(sort="oldest", limit=1))["items"][0]["id"] == first
    seen, cursor = [], None
    while cursor or not seen:
        page = await find(q="case", sort="oldest", **({"cursor": cursor} if cursor else {}))
        seen += [row["title"] for row in page["items"]]
        cursor = page.get("next_cursor")
    assert seen == [f"Case {n}" for n in range(120)]


async def test_lawyers_are_found_however_their_name_is_typed(client, maker):
    lawyer = await verified_lawyer(client)
    async with maker() as session, session.begin():
        row = await session.get(Lawyer, uuid.UUID(lawyer))
        row.full_name, row.city, row.hourly_rate_irr = "علی کاظمی\u200cنیا", "آمل", 90_000_000
        session.add_all(
            Lawyer(
                full_name=f"وکیل {n}",
                city="تهران",
                license_number=str(n),
                license_authority="کانون",
                hourly_rate_irr=1_000_000 + n,
                status="verified",
                verified_at=row.verified_at - timedelta(days=1),
            )
            for n in range(120)
        )

    async def find(**params):
        answer = await client.get("/v1/lawyers", params=params)
        assert answer.status_code == 200, answer.text
        return answer.json(), int(answer.headers["x-total-count"])

    rows, total = await find()
    assert (len(rows), total) == (50, 121)
    assert lawyer not in [r["id"] for r in rows]
    for query in ({"q": "علي"}, {"q": "كاظمي نیا"}, {"city": "امل"}, {"q": "کاظمینیا", "city": "آمل"}):
        rows, total = await find(**query)
        assert ([r["id"] for r in rows], total) == ([lawyer], 1), query
    assert (await find(q="وکیل", city="آمل"))[1] == 0
    assert (await find(q="وکیل", max_price_irr=1_000_009))[1] == 10
    rows, _ = await find(sort="price")
    assert [r["hourlyRate"] for r in rows[:2]] == [1_000_000, 1_000_001]
    more, _ = await find(sort="price", after=rows[-1]["id"])
    assert more[0]["hourlyRate"] == 1_000_050

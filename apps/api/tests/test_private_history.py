"""Private history uses a human token, a POST body and only the current person's rows."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from conftest import agent_auth, auth, staff

from separ_api.crypto import cipher_for
from separ_api.domain.jalali import jalali
from separ_api.models import Case, Consultation, Lawyer, Letter, Question, Reminder

START = datetime(2026, 10, 24, 20, 30, tzinfo=UTC)


async def seed_history(maker):
    """Newest 210 rows have no match. The old group has timestamp ties and needs two pages."""
    async with maker() as session, session.begin():
        owner = await cipher_for(session, "usr_owner")
        other = await cipher_for(session, "usr_other")
        lawyers = []
        for n, name in enumerate(("همکار", "کیان نیمه‌وقت ۲", "Private Outsider")):
            lawyer = Lawyer(
                id=uuid.uuid4(),
                user_id=f"usr_lawyer{n}",
                full_name=name,
                license_number=str(n),
                license_authority="test",
                hourly_rate_irr=12000,
                status="verified",
            )
            session.add(lawyer)
            lawyers.append(lawyer)
        await session.flush()
        for i in range(241):
            foreign, older = i == 240, i >= 210
            user = "usr_other" if foreign else "usr_owner"
            cipher = other if foreign else owner
            stamp = START if older else START + timedelta(days=2 + i)
            question = "Private Outsider" if foreign else "کیان نیمه‌وقت ۲" if older else "Unrelated"
            session.add(
                Question(
                    user_id=user,
                    text_enc=cipher.seal(f"{question} • {i}"),
                    claims_enc=cipher.seal_json(
                        [{"text": "Answer marker", "citations": ["Article 451"]}] if i == 211 else []
                    ),
                    status="answered" if i == 211 else "no_answer",
                    created_at=stamp,
                )
            )
            session.add(
                Consultation(
                    user_id=user,
                    lawyer_id=lawyers[2 if foreign else int(older)].id,
                    start_time=stamp,
                    end_time=stamp + timedelta(minutes=30),
                    status="declined",
                    price_irr=12000,
                    notes_enc=cipher.seal("Never consult private notes"),
                )
            )


@pytest.mark.parametrize("endpoint", ("questions", "consultations"))
async def test_search_precedes_paging(client, maker, endpoint, caplog):
    await seed_history(maker)
    path = f"/v1/{endpoint}/search"
    query = {"q": "كيان نيمه وقت ٢", "limit": 25}

    async def search(given, headers=None):
        response = await client.post(path, headers=headers or auth(), json=given)
        assert response.status_code == 200, response.text
        assert not response.request.url.query
        assert "no-store" in response.headers["cache-control"]
        assert "Private Outsider" not in response.text
        assert "Never consult private notes" not in response.text
        return response.json()

    # The unfiltered routes retain their original contract and newest-first order.
    default = await client.get(path.removesuffix("/search"), headers=auth())
    assert default.status_code == 200
    assert "کیان" not in default.text
    first = await search(query)
    assert len(first["items"]) == 25
    cursor = first["next_cursor"]
    assert cursor == first["items"][-1]["id"]
    following = await search({**query, "cursor": cursor})
    assert len(following["items"]) == 5 and "next_cursor" not in following
    assert len({row["id"] for row in first["items"] + following["items"]}) == 30
    exact = await search({"q": "نیمهوقت کیان 2", "limit": 30})
    assert len(exact["items"]) == 30 and "next_cursor" not in exact
    assert await search({"q": "Private Outsider"}) == {"items": []}
    assert await search(query, auth("usr_other")) == {"items": []}
    assert await search(query, auth("usr_lawyer1")) == {"items": []}
    if endpoint == "questions":
        hits = await search({"q": "Marker 451"})
        assert [item["text"] for item in hits["items"]] == ["کیان نیمه‌وقت ۲ • 211"]
    else:
        assert await search({"q": "Never consult private notes"}) == {"items": []}
        for q in ("2026-10-25 00:00", jalali((START + timedelta(days=1)).date())):
            assert len((await search({"q": q, "limit": 50}))["items"]) == 30
    for value in (cursor, str(uuid.uuid4()), "not-a-cursor"):
        response = await client.post(path, headers=auth("usr_other"), json={**query, "cursor": value})
        assert response.status_code == 422
        assert query["q"] not in response.text
    assert query["q"] not in caplog.text


@pytest.mark.parametrize("endpoint", ("questions", "consultations", "offers", "letters", "reminders"))
async def test_private_search_denies_delegates_and_invalid_queries(client, endpoint, caplog):
    path = f"/v1/{endpoint}/search"
    marker = "Private_Search_Query"
    for headers, status in (
        ({}, 401),
        (auth(scope="separ.calculations:write"), 403),
        (staff("usr_staff"), 403),
        (agent_auth(), 403),
        (auth(token_type="service", aud="separ"), 403),
    ):
        response = await client.post(path, headers=headers, json={"q": marker})
        assert response.status_code == status
        assert marker not in response.text
    for body in (
        {"q": "   "},
        {"q": "%_"},
        {"q": "ــــ"},
        {"q": marker * 15},
        {"q": marker, "limit": 51},
        {"q": marker, "owner": "x"},
    ):
        response = await client.post(path, headers=auth(), json=body)
        assert response.status_code == 422
        assert marker not in response.text
    assert marker not in caplog.text


@pytest.mark.parametrize("endpoint", ("offers", "letters", "reminders"))
async def test_private_results_from_older_cases_and_drafts(client, maker, endpoint):
    path = f"/v1/{endpoint}/search"
    foreign_id, oldest_id = uuid.uuid4(), uuid.uuid4()
    case_id = uuid.uuid4()
    async with maker() as session, session.begin():
        owner = await cipher_for(session, "usr_owner")
        other = await cipher_for(session, "usr_other")
        session.add(Case(id=case_id, user_id="usr_owner", kind="contract", title_enc=owner.seal("No terms")))
        await session.flush()
        for i in range(241):
            foreign, older = i == 240, i >= 210
            user = "usr_other" if foreign else "usr_owner"
            cipher = other if foreign else owner
            stamp = START if older else START + timedelta(days=2 + i)
            marker = "Private Outsider" if foreign else "کیان نیمه‌وقت ۲" if older else "Unrelated"
            identity = foreign_id if foreign else oldest_id if i == 239 else uuid.uuid4()
            if endpoint == "offers":
                session.add(
                    Case(
                        id=identity,
                        user_id=user,
                        kind="offer",
                        title_enc=cipher.seal(marker),
                        terms_enc=cipher.seal_json({"monthly_gross_irr": 300000000}),
                        updated_at=stamp,
                    )
                )
            elif endpoint == "letters":
                session.add(
                    Letter(
                        id=identity,
                        user_id=user,
                        kind="resignation",
                        created_at=stamp,
                        data_enc=cipher.seal_json(
                            {
                                "fields": {"employer": marker},
                                "text": "Edited wording",
                                "sent": [{"to": "Hidden address"}],
                            }
                        ),
                    )
                )
            else:
                session.add(
                    Reminder(
                        id=identity,
                        user_id=user,
                        kind="deadline",
                        created_at=stamp,
                        topic="renewal",
                        due_on=stamp.date(),
                        note_enc=cipher.seal(marker),
                        case_id=case_id if i == 239 else None,
                    )
                )
        if endpoint == "offers":
            session.add(
                Case(
                    user_id="usr_owner",
                    kind="offer",
                    status="archived",
                    title_enc=owner.seal("Archived"),
                    terms_enc=owner.seal_json({"monthly_gross_irr": 200000000}),
                )
            )

    async def search(**body):
        result = await client.post(path, headers=auth(), json=body)
        assert result.status_code == 200, result.text
        assert "no-store" in result.headers["cache-control"]
        assert "Private Outsider" not in result.text
        assert "Hidden address" not in result.text
        return result.json()

    q = "كيان نيمه وقت ٢"
    first = await search(q=q)
    assert len(first["items"]) == 25
    second = await search(q=q, cursor=first["next_cursor"])
    assert len(second["items"]) == 5 and "next_cursor" not in second
    assert len({row["id"] for row in first["items"] + second["items"]}) == 30
    assert await search(q="Private Outsider") == {"items": []}
    assert (await client.post(path, headers=auth(), json={"q": q, "cursor": str(foreign_id)})).status_code == 422
    if endpoint == "offers":
        page = await search(selected=[str(k) for k in (foreign_id, case_id, oldest_id, oldest_id)])
        assert len(page["items"]) == 25
        assert [r["id"] for r in page["selected"]] == [str(oldest_id)]
        assert all(set(r) == {"id", "title"} for r in page["items"] + page["selected"])
        assert await search(q="No terms") == await search(q="Archived") == {"items": []}
        assert (await client.post(path, headers=auth(), json={"selected": [str(oldest_id)] * 5})).status_code == 422
    elif endpoint == "letters":
        assert await search(q="Hidden address") == {"items": []}
        assert "text" not in (await search(q="Edited wording"))["items"][0]
    else:
        result = await search(q="تمدید قرارداد " + jalali(START.date()), case_id=str(case_id))
        assert [r["id"] for r in result["items"]] == [str(oldest_id)]
        response = await client.post(
            path, headers=auth(), json={"q": q, "cursor": first["next_cursor"], "case_id": str(uuid.uuid4())}
        )
        assert response.status_code == 422


async def test_private_search_supports_localized_titles_and_news_dates(client, maker):
    async with maker() as session, session.begin():
        cipher = await cipher_for(session, "usr_owner")
        data = cipher.seal_json({"fields": {"employer": "Demo"}, "text": "Thank you"})
        session.add(Letter(user_id="usr_owner", kind="offer_reply", data_enc=data))
        session.add(Reminder(user_id="usr_owner", kind="offer_stage", source="jooya", occurred_at=START))
    for endpoint, query in (
        ("letters", "پاسخ به آفر"),
        ("letters", "Reply to an offer"),
        ("reminders", "جویا پیشنهاد ۲۰۲۶-۱۰-۲۵"),
        ("reminders", "Jooya offer stage"),
    ):
        response = await client.post(f"/v1/{endpoint}/search", headers=auth(), json={"q": query})
        assert response.status_code == 200 and len(response.json()["items"]) == 1

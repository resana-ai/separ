"""An open case may be chosen for a reminder even beyond the first 200 cases."""

import uuid
from datetime import UTC, datetime, timedelta

from conftest import agent_auth, auth, staff

from separ_api.crypto import cipher_for
from separ_api.models import Case
from separ_api.services.reference import today

PATH = "/v1/cases/options"


async def test_private_case_options_and_actual_reminder(client, maker, caplog):
    now = datetime.now(UTC)
    ids = [uuid.uuid4() for _ in range(242)]
    async with maker() as session, session.begin():
        for i, key in enumerate(ids):
            who = "usr_other" if i == 241 else "usr_owner"
            title = f"کیان نیمه‌وقت ۲ {i}" if i >= 210 else f"Team {i}"
            cipher = await cipher_for(session, who)
            session.add(
                Case(
                    user_id=who,
                    title_enc=cipher.seal(title),
                    kind="contract",
                    id=key,
                    updated_at=now - timedelta(minutes=i),
                    status="archived" if i == 240 else "open",
                )
            )

    async def page(**body):
        result = await client.post(PATH, json=body, headers=auth())
        assert result.status_code == 200 and "no-store" in result.headers["cache-control"]
        assert not result.request.url.query
        assert all(set(row) == {"id", "title"} for row in result.json()["items"])
        return result.json()

    cursor = None
    seen = []
    while True:
        rows = await page(cursor=cursor)
        seen += [r["id"] for r in rows["items"]]
        cursor = rows.get("next_cursor")
        if not cursor:
            break
    assert seen == list(map(str, ids[:240]))
    words = "كيان نيمه وقت ٢"
    found = await page(q=words)
    assert len(found["items"]) == 25
    last = await page(q=words, cursor=found["next_cursor"])
    assert [row["id"] for row in last["items"]] == seen[235:]
    assert "next_cursor" not in last and words not in caplog.text
    for key in ids[240:]:
        result = await client.post(PATH, headers=auth(), json={"cursor": str(key)})
        assert result.status_code == 422
    chosen = last["items"][-1]["id"]
    reminder = {"topic": "renewal", "case_id": chosen, "due_on": str(today() + timedelta(days=20))}
    result = await client.post("/v1/reminders", headers=auth(), json=reminder)
    assert result.status_code == 201
    rows = await client.get("/v1/reminders", headers=auth(), params={"case_id": chosen})
    assert [row["id"] for row in rows.json()["items"]] == [result.json()["id"]]
    assert (await client.post("/v1/reminders", headers=auth("usr_other"), json=reminder)).status_code == 404
    assert (await client.patch(f"/v1/cases/{chosen}", headers=auth(), json={"status": "archived"})).status_code == 200
    assert await page(q="کیان 239") == {"items": []}
    stale = await client.post("/v1/reminders", headers=auth(), json=reminder | {"require_open_case": True})
    assert stale.status_code == 409
    rows = await client.get("/v1/reminders", headers=auth(), params={"case_id": chosen})
    assert len(rows.json()["items"]) == 1


async def test_private_case_options_require_human_and_valid_terms(client):
    for headers, expected in (
        ({}, 401),
        (staff("usr_admin"), 403),
        (agent_auth(), 403),
        (auth(scope="separ.letters:write"), 403),
        (auth(token_type="service", aud="separ"), 403),
    ):
        assert (await client.post(PATH, headers=headers, json={})).status_code == expected
    for body in ({"q": "ــــ"}, {"limit": 51}, {"q": "x" * 201}, {"status": "archived"}, {"user_id": "usr_other"}):
        assert (await client.post(PATH, headers=auth(), json=body)).status_code == 422

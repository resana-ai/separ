import uuid
from datetime import timedelta

import pytest
from conftest import auth, new_case, reviewed_case, staff
from sqlalchemy import func, select
from test_events import event, everything_about

from separ_api.consumer import handle
from separ_api.domain.jalali import jalali
from separ_api.models import LinkedApplication, Reminder
from separ_api.services import offers
from separ_api.services.reference import today
from separ_api.services.reminders import remind_next

TERMS = {"monthly_gross_irr": 250_000_000, "weekly_hours": 44, "job_title": "توسعه‌دهنده بک‌اند"}


async def offer(client, title="پیشنهاد", **terms):
    case_id = await new_case(client, title=title, kind="offer")
    saved = await client.put(f"/v1/cases/{case_id}/terms", json=TERMS | terms, headers=auth())
    assert saved.status_code == 204, saved.text
    return case_id


async def compare(client, *ids, sub="usr_owner"):
    return await client.get("/v1/offers/compare", params={"case_id": ids}, headers=auth(sub))


async def test_pay_outside_the_reported_band_is_called_so(shafaf):
    assert (await offers.market_pay("بک‌اند", 100_000_000))["position"] == "below"
    assert (await offers.market_pay("بک‌اند", 220_000_000))["position"] == "above"
    assert (await offers.market_pay("بک‌اند", None))["position"] is None


async def test_partial_city_cannot_silently_choose_another_market(shafaf):
    market = await offers.market_pay("بک‌اند", 195_000_000, "شی")
    assert market["wider"] is True
    assert market["url"] == "http://shafaf.test/salaries/backend-developer"
    assert shafaf.asked[-1][1] == {"role": "بک‌اند", "basis": "nominal", "pay": "net"}
    shafaf.body["location"] = {"id": "city:isfahan", "name_fa": "اصفهان"}
    assert await offers.market_pay("بک‌اند", None, "شیراز") == {"status": "no_data"}


@pytest.mark.parametrize(
    "extra",
    [
        {"pay": "gross"},
        {"basis": "real"},
        {"pay_period": "annual"},
        {"p50_range": [1, 2]},
        {"p50_range": {"min": 200, "max": 100, "currency": "IRR"}},
    ],
)
async def test_incompatible_ranges_never_drive_an_offer_comparison(shafaf, extra):
    shafaf.body.update(extra)
    assert await offers.market_pay("بک‌اند", 190_000_000) == {"status": "no_data"}


@pytest.mark.parametrize(
    "url",
    ["http://other.test/salaries/developer", "http://shafaf.test/salaries/developer?private=1"],
)
async def test_only_link_to_a_registered_public_salary_page(shafaf, url):
    shafaf.body["url"] = url
    assert (await offers.market_pay("بک‌اند", None))["url"] is None


async def test_offers_are_compared_after_deductions_and_with_reported_pay(client, table, shafaf):
    first = await offer(client)
    second = await offer(client, title="دومی", monthly_gross_irr=150_000_000, weekly_hours=None, job_title=None)
    items = (await compare(client, first, second)).json()["items"]
    assert [i["id"] for i in items] == [first, second]
    net = (await client.post("/v1/calculations/net-pay", json={"gross_salary": 250_000_000})).json()["net_pay"]
    value = items[0]["value"]
    assert value["net_monthly_irr"] == net and value["net_hourly_irr"] == round(net * 12 / (44 * 52))
    market = value["market"]
    assert (market["status"], market["position"], market["people"]) == ("ok", "near", "20-49")
    assert market["published_at"] == "2026-12-01T00:00:00Z"
    assert items[1]["value"]["market"] == {"status": "no_title"} and items[1]["value"]["net_hourly_irr"] is None
    # only the job title was asked for: no amount and nobody's name
    [(path, params)] = shafaf.asked
    assert path == "/api/v1/salaries"
    assert params == {"role": TERMS["job_title"], "basis": "nominal", "pay": "net"}


async def test_without_an_approved_table_the_comparison_keeps_the_gross(client, shafaf):
    [item] = (await compare(client, await offer(client))).json()["items"]
    assert item["value"]["net_monthly_irr"] is None and item["value"]["ruleset"] is None
    assert item["value"]["market"]["position"] is None and item["terms"]["monthly_gross_irr"] == 250_000_000


@pytest.mark.parametrize(
    ("status", "body", "said"),
    [
        (0, {}, "unavailable"),
        (404, {"code": "role_not_found", "candidates": []}, "unknown_title"),
        (200, {"status": "insufficient_data"}, "no_data"),
        (500, {}, "unavailable"),
    ],
)
async def test_missing_reported_pay_is_said_plainly(client, shafaf, status, body, said):
    shafaf.status, shafaf.body = status, body
    [item] = (await compare(client, await offer(client))).json()["items"]
    assert item["value"]["market"] == {"status": said}


async def test_a_product_core_does_not_know_is_not_linked(client, core, shafaf):
    core.products = {"tajrobe"}
    assert (await client.get("/v1/neighbours")).json() == {
        "shafaf": None,
        "tajrobe": "http://tajrobe.test",
        "sohbat": None,
    }
    [item] = (await compare(client, await offer(client))).json()["items"]
    assert item["value"]["market"] == {"status": "unavailable"} and shafaf.asked == []


async def test_other_peoples_offers_cannot_be_compared(client, shafaf):
    mine = await offer(client)
    assert (await compare(client, mine, sub="usr_2")).status_code == 404
    assert (await client.put(f"/v1/cases/{mine}/terms", json=TERMS, headers=auth("usr_2"))).status_code == 404
    assert (await compare(client, *[str(uuid.uuid4()) for _ in range(5)])).status_code == 422


async def test_every_clause_is_listed_with_the_approved_law_behind_it(client, maker):
    case_id, review = await reviewed_case(client, maker)
    clauses = (await client.get(f"/v1/cases/{case_id}/clauses", headers=auth())).json()
    found = [f["title"] for c in clauses["items"] for f in c["findings"]]
    assert sorted(found) == sorted(f["title"] for f in review["flags"])
    assert clauses["sources"] == []  # nothing approved yet
    body = {
        "label": "ماده ۱۱ قانون کار",
        "title": "دوره آزمایشی",
        "keywords": ["آزمایشی"],
        "content": "متن آزمایشی",
        "text_kind": "summary",
        "source": "قانون کار",
    }
    made = await client.post("/v1/console/provisions", json=body, headers=staff("usr_staff1"))
    for reviewer in ("usr_staff1", "usr_staff2"):
        await client.post(f"/v1/console/provisions/{made.json()['id']}/sign-off", headers=staff(reviewer))
    [source] = (await client.get(f"/v1/cases/{case_id}/clauses", headers=auth())).json()["sources"]
    assert source["label"] == "ماده ۱۱ قانون کار" and source["content"] == "متن آزمایشی"


async def test_the_review_says_its_rules_are_not_signed_off_and_names_the_file(client, maker):
    case_id, review = await reviewed_case(client, maker)
    assert review["rules_signed_off"] is False
    [document] = (await client.get(f"/v1/cases/{case_id}", headers=auth())).json()["documents"]
    assert document["name"] == "sample.txt"


async def test_a_calculation_is_kept_with_the_case_and_exported(client, maker, table):
    case_id, _ = await reviewed_case(client, maker)
    body = {"type": "net_pay", "inputs": {"gross_salary": 200_000_000}, "case_id": case_id}
    assert (await client.post("/v1/calculations", json=body, headers=auth("usr_2"))).status_code == 404
    saved = (await client.post("/v1/calculations", json=body, headers=auth())).json()
    assert saved["case_id"] == case_id
    [kept] = (await client.get(f"/v1/cases/{case_id}", headers=auth())).json()["calculations"]
    assert kept["id"] == saved["id"]
    for path in (f"/v1/cases/{case_id}/report", f"/v1/calculations/{saved['id']}/report"):
        report = await client.get(path, headers=auth())
        assert report.status_code == 200 and report.content.startswith(b"%PDF-"), report.text
        assert report.headers["content-type"] == "application/pdf"
        assert (await client.get(path, headers=auth("usr_2"))).status_code == 404
    await client.delete(f"/v1/cases/{case_id}", headers=auth())
    [left] = (await client.get("/v1/calculations", headers=auth())).json()["items"]
    assert left["case_id"] is None  # the calculation is the person's own


async def test_an_empty_case_has_nothing_to_export(client):
    answer = await client.get(f"/v1/cases/{await new_case(client)}/report", headers=auth())
    assert (answer.status_code, answer.json()["code"]) == (409, "nothing_to_export")


def test_dates_in_reports_are_jalali():
    from datetime import date

    assert jalali(date(2026, 12, 23)) == "۱۴۰۵/۱۰/۰۲"
    assert jalali(date(2025, 3, 20)) == "۱۴۰۳/۱۲/۳۰"  # the last day of a leap year


# ---- reminders -----------------------------------------------------------------------------------


async def listed(client, sub="usr_owner", **params):
    return (await client.get("/v1/reminders", params=params, headers=auth(sub))).json()["items"]


async def test_a_deadline_is_announced_once_when_its_day_comes(client, maker, core):
    case_id = await new_case(client)
    body = {"topic": "answer_offer", "due_on": str(today() + timedelta(days=2)), "days_before": 2, "case_id": case_id}
    assert (await client.post("/v1/reminders", json=body | {"note": "رازی"}, headers=auth())).status_code == 201
    later = body | {"due_on": str(today() + timedelta(days=9))}
    await client.post("/v1/reminders", json=later, headers=auth())
    assert await remind_next(maker) is True
    assert await remind_next(maker) is False
    [sent] = core.calls("POST", "/notifications")
    assert "رازی" not in str(sent) and sent["link"].endswith(f"/cases/{case_id}?view=dates")
    first, second = await listed(client, case_id=case_id)
    assert (first["note"], first["days_left"], second["days_left"]) == ("رازی", 2, 9)


async def test_a_past_date_is_refused_and_reminders_are_private(client):
    body = {"topic": "other", "due_on": str(today() - timedelta(days=1))}
    answer = await client.post("/v1/reminders", json=body, headers=auth())
    assert (answer.status_code, answer.json()["code"]) == (422, "date_in_the_past")
    made = await client.post("/v1/reminders", json=body | {"due_on": str(today())}, headers=auth())
    path = f"/v1/reminders/{made.json()['id']}"
    assert (await client.patch(path, json={"status": "done"}, headers=auth("usr_2"))).status_code == 404
    assert (await client.patch(path, json={"status": "done"}, headers=auth())).status_code == 204
    assert (await client.delete(path, headers=auth())).status_code == 204
    assert await listed(client) == []


# ---- news from other products --------------------------------------------------------------------


def submitted(user_id="usr_owner", application_id="mapp_1"):
    data = {
        "application_id": "1f0e6a52-9c1d-4a7e-8b57-0a4a5f3c2d11",
        "user_id": user_id,
        "job_ref": {"source": "core", "id": "mjob_1"},
        "employer_key": "emp_1",
        "channel": "resana_apply",
        "mode": "approved",
        "approval_id": None,
        "core_application_id": application_id,
        "submitted_at": "2026-12-23T08:30:00Z",
    }
    return event("jooya.application.submitted", data)


def moved(status, application_id="mapp_1"):
    return event(
        "core.application.status_changed", {"application_id": application_id, "status": status, "product": "kadr"}
    )


def accepted(user_id="usr_owner"):
    data = {
        "new_hire_id": "nh_1",
        "tenant_id": "org_1",
        "source_ref": None,
        "resana_user_id": user_id,
        "start_date": str(today() + timedelta(days=10)),
        "employment_kind": "temporary",
        "accepted_at": "2026-12-09T06:27:53.902291+00:00",
    }
    return event("pazira.offer.accepted", data)


async def test_an_application_at_the_offer_stage_asks_for_a_review(client, maker, core):
    await new_case(client)  # someone who uses Separ
    await handle(maker, submitted())
    await handle(maker, moved("interview"))
    assert await listed(client) == []
    raw = moved("offer")
    assert await handle(maker, raw) is True
    assert await handle(maker, raw) is False
    [news] = await listed(client)
    assert (news["kind"], news["source"], news["status"]) == ("offer_stage", "core", "open")
    assert news["occurred_at"].startswith("2026-12-23")
    [sent] = core.calls("POST", "/notifications")
    assert sent["user_ids"] == ["usr_owner"]
    await handle(maker, moved("rejected"))
    assert (await listed(client))[0]["status"] == "done"


async def test_applications_of_people_unknown_to_separ_are_not_kept(maker, core):
    await handle(maker, submitted("usr_stranger"))
    await handle(maker, moved("offer"))
    async with maker() as session:
        assert await session.scalar(select(func.count()).select_from(LinkedApplication)) == 0
        assert await session.scalar(select(func.count()).select_from(Reminder)) == 0


async def test_an_accepted_offer_starts_a_contract_check(client, maker, core):
    await handle(maker, accepted())
    [news] = await listed(client)
    assert (news["kind"], news["source"], news["days_left"]) == ("offer_accepted", "pazira", 10)
    assert news["occurred_at"].startswith("2026-12-09")
    body = {"title": "قرارداد تازه", "kind": "contract", "reminder_id": news["id"]}
    assert (await client.post("/v1/cases", json=body, headers=auth("usr_2"))).status_code == 404
    case = (await client.post("/v1/cases", json=body, headers=auth())).json()
    assert case["source"] == "pazira"
    [done] = await listed(client)
    assert (done["status"], done["case_id"]) == ("done", case["id"])


async def test_an_accepted_offer_without_an_account_concerns_nobody(maker, core):
    await handle(maker, accepted(None))
    async with maker() as session:
        assert await session.scalar(select(func.count()).select_from(Reminder)) == 0


async def test_erasing_removes_reminders_and_links(client, maker, core):
    await offer(client)
    await handle(maker, submitted())
    await handle(maker, moved("offer"))
    await handle(maker, event("core.user.deleted", {"user_id": "usr_owner", "org_ids": []}))
    assert await everything_about(maker, "usr_owner") == {}

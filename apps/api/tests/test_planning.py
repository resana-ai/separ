"""Weighing offers, what-if pay, asking for more, versions of a contract, dates and letters."""

import asyncio
import json
from datetime import date, timedelta

import httpx
import pytest
from conftest import (
    CONTRACT,
    agent_auth,
    auth,
    booked,
    call_tool,
    new_case,
    reviewed_case,
    run_jobs,
    upload,
    verified_lawyer,
)

from separ_api.domain import letters
from separ_api.domain.changes import compare
from separ_api.domain.jalali import add_months, jalali, parts, year_start
from separ_api.domain.ranking import rank
from separ_api.services import negotiation
from separ_api.services.reference import today

TERMS = {
    "monthly_gross_irr": 200_000_000,
    "weekly_hours": 44,
    "leave_days": 26,
    "notice_days": 30,
    "benefits": ["meals", "health"],
    "job_title": "توسعه‌دهنده بک‌اند",
}
LAWYER = auth("usr_lawyer")


async def offer(client, title="پیشنهاد", **terms):
    case_id = await new_case(client, title=title, kind="offer")
    saved = await client.put(f"/v1/cases/{case_id}/terms", json=TERMS | terms, headers=auth())
    assert saved.status_code == 204, saved.text
    return case_id


# ---- dates ---------------------------------------------------------------------------------------


def test_persian_months_and_years():
    assert jalali(date(2026, 12, 23)) == "۱۴۰۵/۱۰/۰۲"
    assert year_start(date(2026, 12, 23)) == date(2026, 3, 21)
    assert parts(add_months(date(2026, 12, 23), 3)) == (1406, 1, 2)
    # 31 Shahrivar plus a month: Mehr has 30 days
    assert parts(add_months(date(2026, 9, 22), 1)) == (1405, 7, 30)


# ---- weights -------------------------------------------------------------------------------------


def test_a_criterion_one_offer_does_not_state_is_left_out_for_all():
    offers = {
        "a": {"take_home": 100, "benefits": None, "hours": 40, "leave": 0, "notice": 30},
        "b": {"take_home": 80, "benefits": 3, "hours": 44, "leave": 0, "notice": 15},
    }
    result = rank(offers, {"take_home": 5, "benefits": 5, "hours": 1, "leave": 1, "notice": 0})
    assert result["skipped"] == ["benefits"]
    assert [i["id"] for i in result["items"]] == ["a", "b"]
    assert result["items"][1]["parts"] == {"take_home": 80, "hours": 91, "leave": 100}
    assert result["items"][1]["score"] == round((5 * 80 + 91 + 100) / 7)
    assert rank(offers, dict.fromkeys(offers["a"], 0))["items"][0]["score"] is None


async def test_the_persons_weights_change_the_order(client, table, shafaf):
    paid = await offer(client, "پرداخت بیشتر", leave_days=10, weekly_hours=48, benefits=[])
    calm = await offer(client, "کار سبک‌تر", monthly_gross_irr=150_000_000, weekly_hours=36)

    async def order(headers=None):
        params = {"case_id": [paid, calm]}
        return (await client.get("/v1/offers/compare", params=params, headers=headers or auth())).json()["ranking"]

    default = await order()
    assert default["weights"] == dict.fromkeys(("take_home", "benefits", "hours", "leave", "notice"), 3)
    assert default["pay"] == "net" and default["items"][0]["id"] == calm
    only_pay = {"take_home": 5, "benefits": 0, "hours": 0, "leave": 0, "notice": 0}
    assert (await client.put("/v1/offers/weights", json=only_pay, headers=auth())).status_code == 204
    assert (await client.get("/v1/offers/weights", headers=auth())).json() == only_pay
    assert (await order())["items"][0] == {"id": paid, "score": 100, "parts": {"take_home": 100}}
    # another person's weights are their own
    assert (await client.get("/v1/offers/weights", headers=auth("usr_2"))).json()["take_home"] == 3
    assert (await client.put("/v1/offers/weights", json={"take_home": 9}, headers=auth())).status_code == 422
    failed, seen = await call_tool(client, "compare_offers", {"case_ids": [paid, calm]}, agent_auth())
    assert not failed and seen["ranking"]["items"][0]["id"] == paid
    assert "پرداخت بیشتر" not in str(seen)
    failed, _ = await call_tool(client, "compare_offers", {"case_ids": [paid, calm]}, agent_auth("usr_2"))
    assert failed


async def test_one_offer_with_terms_has_no_order(client, shafaf):
    first, bare = await offer(client), await new_case(client)
    params = {"case_id": [first, bare]}
    assert (await client.get("/v1/offers/compare", params=params, headers=auth())).json()["ranking"] is None


# ---- what-if pay ---------------------------------------------------------------------------------

CHANGE = {"monthly_pay": 100_000_000, "on": "2026-03-20", "raise_percent": 20, "overtime_hours": 22}


async def test_a_raise_with_overtime_and_leaving(client, table):
    result = (await client.post("/v1/calculations/scenario", json=CHANGE)).json()
    assert result["before"] == {"gross": 100_000_000, "net": 93_000_000}
    assert result["after"]["pay"] == 120_000_000 and result["after"]["overtime"] == 16_800_000
    assert result["net_pay"] == 126_501_600 and result["difference"] == 33_501_600
    assert result["leaving"] is None and result["citations"] == ["ماده ۵۹ قانون کار"]
    assert result["ruleset"] == {"version": "1404.1", "source": "test table", "effective_from": "2025-03-21"}
    assert (result["older_table"], result["formulas_signed_off"]) == (False, False)
    left = (await client.post("/v1/calculations/scenario", json=CHANGE | {"started_on": "2025-03-21"})).json()
    assert left["leaving"]["days_worked"] == 365 and left["leaving"]["severance_amount"] == 120_000_000
    assert left["leaving"]["eidi_amount"] == 3 * 71_661_840
    # only the days of the year of leaving count for the bonus
    longer = (await client.post("/v1/calculations/scenario", json=CHANGE | {"started_on": "2024-03-20"})).json()
    assert longer["leaving"]["days_worked"] == 731 and longer["leaving"]["days_this_year"] == 365


async def test_part_time_is_in_proportion_and_the_table_is_that_of_the_date(client, table):
    half = {"monthly_pay": 100_000_000, "on": "2026-12-23", "weekly_hours": 44, "new_weekly_hours": 22}
    result = (await client.post("/v1/calculations/scenario", json=half)).json()
    assert result["after"]["pay"] == 50_000_000 and result["citations"] == ["ماده ۳۹ قانون کار"]
    assert result["older_table"] is True  # 1405 has no approved table here
    early = await client.post("/v1/calculations/scenario", json=half | {"on": "2025-03-01"})
    assert (early.status_code, early.json()["code"]) == (422, "no_ruleset_for_date")
    for wrong in ({"started_on": "2027-01-01"}, {"base_salary": 200_000_000}, {"raise_percent": 900}):
        assert (await client.post("/v1/calculations/scenario", json=half | wrong)).status_code == 422


async def test_a_scenario_is_saved_with_the_case_and_in_its_pdf(client, table, shafaf):
    case_id = await offer(client)
    body = {"type": "scenario", "inputs": CHANGE | {"started_on": "2025-03-21"}, "case_id": case_id}
    saved = await client.post("/v1/calculations", json=body, headers=auth())
    assert saved.status_code == 201, saved.text
    assert saved.json()["inputs"]["on"] == "2026-03-20"
    for path in (f"/v1/cases/{case_id}/report", f"/v1/calculations/{saved.json()['id']}/report"):
        assert (await client.get(path, headers=auth())).content.startswith(b"%PDF-")
    in_toman = {k: v for k, v in CHANGE.items() if k != "monthly_pay"} | {"monthly_pay_toman": 10_000_000}
    failed, seen = await call_tool(client, "calculate_rights", {"type": "scenario", "inputs": in_toman}, agent_auth())
    assert not failed and seen["result"]["net_pay_toman"] == 12_650_160


# ---- asking for more -----------------------------------------------------------------------------

PLAN = {
    "target_monthly_irr": 260_000_000,
    "minimum_monthly_irr": 230_000_000,
    "reasons": ["چهار سال سابقهٔ کار با همین فناوری دارم"],
}


def writes(text):
    return lambda _: httpx.Response(
        200, json={"choices": [{"message": {"content": json.dumps({"message": text}, ensure_ascii=False)}}]}
    )


async def test_a_message_from_the_plan_and_reported_pay(client, table, shafaf):
    case_id = await offer(client)
    path = f"/v1/cases/{case_id}/negotiation"
    before = (await client.get(path, headers=auth())).json()
    assert before["plan"] is None and before["offer_monthly_irr"] == 200_000_000
    assert (await client.post(f"{path}/message", json={}, headers=auth())).status_code == 409
    low = PLAN | {"minimum_monthly_irr": 300_000_000}
    assert (await client.put(path, json=low, headers=auth())).status_code == 422
    assert (await client.put(path, json=PLAN, headers=auth())).status_code == 204
    seen = (await client.get(path, headers=auth())).json()
    assert seen["market"]["people"] == "20-49" and seen["target_net_irr"] < 260_000_000
    written = (await client.post(f"{path}/message", json={}, headers=auth())).json()
    text = written["message"]
    assert written["message_by"] == "template"
    assert "۲۶٬۰۰۰٬۰۰۰ تومان" in text and "۲۰ تا ۴۹ نفر" in text and "۱۴۰۵/۰۹/۱۰" in text and PLAN["reasons"][0] in text
    assert "۲۳٬۰۰۰٬۰۰۰" not in text  # the least they accept stays with them
    assert (await client.put(f"{path}/message", json={"text": "متن خودم"}, headers=auth())).status_code == 204
    # a changed target keeps the message until it is written again
    assert (await client.put(path, json=PLAN | {"reasons": []}, headers=auth())).status_code == 204
    plan = (await client.get(path, headers=auth())).json()["plan"]
    assert (plan["message"], plan["message_by"], plan["reasons"]) == ("متن خودم", "person", [])
    for method, body in (("GET", None), ("PUT", PLAN), ("DELETE", None)):
        assert (await client.request(method, path, json=body, headers=auth("usr_2"))).status_code == 404
    assert "متن خودم" in (await client.get("/v1/me/export", headers=auth())).text
    assert (await client.delete(path, headers=auth())).status_code == 204
    assert (await client.get(path, headers=auth())).json()["plan"] is None


async def test_the_models_message_may_not_bring_its_own_figures(client, table, shafaf, core):
    case_id = await offer(client)
    path = f"/v1/cases/{case_id}/negotiation"
    await client.put(path, json=PLAN, headers=auth())
    good = "با سلام، از پیشنهاد شما سپاسگزارم. با توجه به سابقهٔ کارم درخواست من ۲۶٬۰۰۰٬۰۰۰ تومان در ماه است."

    async def ask():
        """Asks, and reads the plan as the page does once the model is done."""
        asked = await client.post(f"{path}/message", json={"ai": True}, headers=auth())
        assert asked.status_code == 201, asked.text
        await asyncio.gather(*negotiation._working)
        return (await client.get(path, headers=auth())).json()["plan"]

    async def used():
        return (await client.get("/v1/usage", headers=auth())).json()["questions_per_month"]["used"]

    core.ai = writes(good.replace("۲۶٬۰۰۰٬۰۰۰", "۳۵٬۰۰۰٬۰۰۰"))
    refused = await ask()
    assert (refused["ai_status"], refused["ai_error"], refused["message_by"]) == ("failed", "ai-unverified", "template")
    assert "۳۵٬۰۰۰٬۰۰۰" not in refused["message"] and "۲۶٬۰۰۰٬۰۰۰" in refused["message"]
    core.ai = None
    down = await ask()
    assert (down["ai_status"], down["ai_error"], down["message"]) == ("failed", "ai-unavailable", refused["message"])
    assert await used() == 0
    core.ai = writes(good)
    assert (await ask())["message_by"] == "ai"
    assert await used() == 1
    [*_, sent] = core.calls("POST", "/ai/chat/completions")
    assert "230" not in str(sent) and "۲۳٬۰۰۰٬۰۰۰" not in str(sent)
    assert (await client.get(path, headers=auth())).json()["plan"]["message"] == good


async def test_a_message_is_saved_before_a_slow_model_answers(client, table, shafaf, core, monkeypatch):
    """Nothing the person gave waits for the model, it is written once, and their own words stay."""
    case_id = await offer(client)
    path = f"/v1/cases/{case_id}/negotiation"
    await client.put(path, json=PLAN, headers=auth())
    good = "با سلام، از پیشنهاد شما سپاسگزارم. با توجه به سابقهٔ کارم درخواست من ۲۶٬۰۰۰٬۰۰۰ تومان در ماه است."
    free, asked = asyncio.Event(), []

    async def slowly(facts, *, allowed):
        asked.append(facts)
        await free.wait()
        return good

    monkeypatch.setattr(negotiation, "_worded", slowly)
    monkeypatch.setattr(negotiation, "_WAITS", 0.01)

    async def ask():
        return (await client.post(f"{path}/message", json={"ai": True}, headers=auth())).json()

    async def plan():
        return (await client.get(path, headers=auth())).json()["plan"]

    for _ in range(2):
        said = await ask()
        assert (said["ai_status"], said["message_by"]) == ("preparing", "template")
    kept = await plan()
    assert (kept["message"], kept["ai_status"], kept["reasons"]) == (said["message"], "preparing", PLAN["reasons"])
    assert "ai_id" not in kept
    free.set()
    await asyncio.gather(*negotiation._working)
    done = await plan()
    assert (done["message"], done["message_by"], done["ai_status"], len(asked)) == (good, "ai", None, 1)
    # what the person writes meanwhile is theirs, and is not counted
    free.clear()
    await ask()
    await client.put(f"{path}/message", json={"text": "متن خودم"}, headers=auth())
    free.set()
    await asyncio.gather(*negotiation._working)
    mine = await plan()
    assert (mine["message"], mine["message_by"], mine["ai_status"]) == ("متن خودم", "person", None)
    assert (await client.get("/v1/usage", headers=auth())).json()["questions_per_month"]["used"] == 1
    # the process that waited ended: it says so, and can be asked for again
    free.clear()
    await ask()
    monkeypatch.setattr(negotiation, "_LOST", timedelta(0))
    assert (await plan())["ai_error"] == "interrupted"
    free.set()
    await asyncio.gather(*negotiation._working)


# ---- two versions --------------------------------------------------------------------------------


def test_lines_are_matched_to_their_rewrite():
    old = [
        ("ماده ۱", "مدت قرارداد ۱۲ ماه است."),
        ("ماده ۲", "حقوق ماهانه پرداخت می‌شود."),
        ("ماده ۳", "کارمند سفته می‌دهد."),
    ]
    new = [
        ("ماده ۱", "مدت قرارداد 12 ماه است."),
        ("ماده ۲", "حقوق ماهانه تا پنجم ماه پرداخت می‌شود."),
        ("ماده ۳", "مرخصی ۲۶ روز است."),
    ]
    rows = compare(old, new)
    assert [r["kind"] for r in rows] == ["same", "changed", "added", "removed"]
    assert [p["text"] for p in rows[1]["after"]["parts"] if p["changed"]] == ["تا پنجم ماه"]
    assert [p["text"] for p in rows[1]["before"]["parts"] if p["changed"]] == []


async def test_versions_of_a_contract(client, maker):
    case_id, _ = await reviewed_case(client, maker)
    path = f"/v1/cases/{case_id}/changes"
    one = await client.get(path, headers=auth())
    assert (one.status_code, one.json()["code"]) == (409, "one_version")
    await upload(client, case_id, "مدت دوره آزمایشی یک ماه است و از کارمند سفته دریافت نمی‌شود.")
    await run_jobs(maker)
    seen = (await client.get(path, headers=auth())).json()
    assert (seen["before"], seen["after"], seen["versions"]) == (1, 2, [1, 2])
    assert seen["resolved"] and seen["new_findings"] == []
    for finding in seen["resolved"]:
        assert finding["evidence"]
        for source in finding["evidence"]:
            assert source["version"] == 1 and source["text"] and source["text"] in CONTRACT
    assert sum(seen["counts"].values()) == len(seen["lines"]) and seen["counts"]["same"] == 0
    back = (await client.get(path, params={"before": 2, "after": 1}, headers=auth())).json()
    assert back["new_findings"] == seen["resolved"]
    assert (await client.get(path, params={"before": 7}, headers=auth())).status_code == 404
    assert (await client.get(path, headers=auth("usr_2"))).status_code == 404


# ---- dates kept ----------------------------------------------------------------------------------


async def test_dates_that_follow_from_the_terms(client):
    start = today()
    case_id = await offer(client, starts_on=str(start), probation_months=1, contract_months=12)
    path = f"/v1/cases/{case_id}/date-suggestions"
    found = {i["topic"]: i["due_on"] for i in (await client.get(path, headers=auth())).json()["items"]}
    end = add_months(start, 12) - timedelta(days=1)
    assert found == {
        "probation_end": str(add_months(start, 1) - timedelta(days=1)),
        "renewal": str(end - timedelta(days=45)),
        "notice": str(end - timedelta(days=30)),
        "contract_end": str(end),
    }
    body = {
        "topic": "renewal",
        "due_on": found["renewal"],
        "days_before": 3,
        "note": "با مدیر; تیم",
        "case_id": case_id,
    }
    assert (await client.post("/v1/reminders", json=body, headers=auth())).status_code == 201
    left = [i["topic"] for i in (await client.get(path, headers=auth())).json()["items"]]
    assert left == ["probation_end", "notice", "contract_end"]
    assert (await client.get(path, headers=auth("usr_2"))).status_code == 404
    file = await client.get("/v1/reminders/calendar", headers=auth())
    assert file.headers["content-type"].startswith("text/calendar")
    assert all(len(line.encode()) <= 75 for line in file.text.split("\r\n"))
    joined = file.text.replace("\r\n ", "")
    assert f"DTSTART;VALUE=DATE:{found['renewal'].replace('-', '')}" in joined
    assert "TRIGGER:-P2DT15H" in joined and "DESCRIPTION:با مدیر\\; تیم" in joined
    english = await client.get("/v1/reminders/calendar", params={"lang": "en", "case_id": case_id}, headers=auth())
    assert "Talk about renewing" in english.text.replace("\r\n ", "")
    assert (await client.get("/v1/reminders/calendar", headers=auth("usr_2"))).status_code == 409


# ---- a lawyer's opinion --------------------------------------------------------------------------


async def test_a_lawyers_opinion_reaches_the_owner_only(client, maker, core):
    case_id, review = await reviewed_case(client, maker)
    assert review["rules_written_on"] and review["flags"][0]["opinions"] == []
    lawyer_id = await verified_lawyer(client)
    await booked(client, lawyer_id)
    shared = await client.post(
        f"/v1/cases/{case_id}/shares", json={"lawyer_id": lawyer_id, "scope": "full"}, headers=auth()
    )
    share_id = shared.json()["id"]
    flag_id = review["flags"][0]["id"]
    path = f"/v1/shared-cases/{share_id}/flags/{flag_id}/opinion"
    said = {"verdict": "agree", "note": "با این برداشت موافقم"}
    assert (await client.put(path, json=said, headers=LAWYER)).status_code == 428
    await client.post(
        f"/v1/shared-cases/{share_id}/declaration", json={"no_conflict_of_interest": True}, headers=LAWYER
    )
    assert (await client.put(path, json=said, headers=LAWYER)).status_code == 204
    assert (await client.put(path, json=said | {"verdict": "depends"}, headers=LAWYER)).status_code == 204
    for stranger in ("usr_owner", "usr_outsider"):
        assert (await client.put(path, json=said, headers=auth(stranger))).status_code == 404
    other = path.replace(flag_id, share_id)
    assert (await client.put(other, json=said, headers=LAWYER)).status_code == 404
    seen = (await client.get(f"/v1/cases/{case_id}/review", headers=auth())).json()["flags"][0]["opinions"]
    assert [(o["lawyer_name"], o["verdict"], o["note"]) for o in seen] == [("Test Lawyer", "depends", said["note"])]
    assert (await client.get(f"/v1/cases/{case_id}/report", headers=auth())).content.startswith(b"%PDF-")
    # an agent learns the verdict, never the note, which may quote the contract
    _, agent = await call_tool(client, "review_contract", {"case_id": case_id}, agent_auth())
    assert agent["flags"][0]["opinions"][0]["note"] is None
    mine = (await client.get("/v1/me/export", headers=LAWYER)).json()["opinions_given"]
    assert [(o["verdict"], o["note"]) for o in mine] == [("depends", said["note"])]
    # the owner keeps it when the access ends; the lawyer can no longer change it
    await client.delete(f"/v1/shares/{share_id}", headers=auth())
    assert (await client.delete(path, headers=LAWYER)).status_code == 403
    kept = (await client.get(f"/v1/cases/{case_id}/review", headers=auth())).json()["flags"][0]["opinions"]
    assert len(kept) == 1


# ---- letters -------------------------------------------------------------------------------------

RESIGNATION = {
    "full_name": "سارا محمدی",
    "employer": "شرکت نمونه",
    "written_on": "2026-12-23",
    "job_title": "کارشناس فروش",
    "last_day": "2027-01-22",
}


def test_every_kind_of_letter_can_be_written():
    common = {k: RESIGNATION[k] for k in ("full_name", "employer", "written_on")}
    objection = common | {
        "subject": "wage",
        "what_happened": "حقوق دو ماه پرداخت نشده است.",
        "request": "پرداخت حقوق معوق",
    }
    certificate = common | {"job_title": "کارشناس", "started_on": "2024-03-20", "with_salary": True}
    wanted = {"resignation": RESIGNATION, "objection": objection, "certificate": certificate}
    assert set(wanted) == set(letters.FIELDS) - {"offer_reply"} == set(letters.BASIS)
    for kind, fields in wanted.items():
        text = letters.render(kind, letters.FIELDS[kind].model_validate(fields))
        assert text.startswith("تاریخ: ۱۴۰۵/۱۰/۰۲") and text.endswith("با احترام\nسارا محمدی")
        assert "None" not in text and "سپر" not in text
    ended = letters.FIELDS["certificate"].model_validate(certificate | {"ended_on": "2026-03-20"})
    assert "کار کرده‌ام" in letters.render("certificate", ended)


async def test_a_letter_is_a_draft_the_person_edits(client):
    kinds = (await client.get("/v1/letters/templates")).json()
    assert kinds["signed_off"] is False and {k["kind"] for k in kinds["items"]} == set(letters.BASIS)
    made = await client.post("/v1/letters", json={"kind": "resignation", "fields": RESIGNATION}, headers=auth())
    assert made.status_code == 201, made.text
    path = f"/v1/letters/{made.json()['id']}"
    assert "۱۴۰۵/۱۱/۰۲" in made.json()["text"] and made.json()["basis"]["citation"] == "ماده ۲۱ قانون کار"
    assert (await client.put(path, json={"text": "متن ویرایش‌شدهٔ من"}, headers=auth())).status_code == 204
    assert (await client.get(path, headers=auth())).json()["text"] == "متن ویرایش‌شدهٔ من"
    pdf = await client.get(f"{path}/report", headers=auth())
    assert pdf.content.startswith(b"%PDF-") and pdf.headers["content-type"] == "application/pdf"
    for method in ("GET", "DELETE"):
        assert (await client.request(method, path, headers=auth("usr_2"))).status_code == 404
    assert "متن ویرایش‌شدهٔ من" in (await client.get("/v1/me/export", headers=auth())).text
    assert (await client.delete(path, headers=auth())).status_code == 204
    assert (await client.get("/v1/letters", headers=auth())).json() == {"items": []}


@pytest.mark.parametrize(
    "wrong", [{"last_day": "2026-12-01"}, {"full_name": ""}, {"employer": "الف\nب"}, {"salary": 5}, {"job_title": None}]
)
async def test_a_letter_with_wrong_fields_is_refused(client, wrong):
    body = {"kind": "resignation", "fields": RESIGNATION | wrong}
    assert (await client.post("/v1/letters", json=body, headers=auth())).status_code == 422


async def test_an_agent_drafts_a_letter_for_the_person(client):
    call = {"kind": "resignation", "fields": RESIGNATION}
    failed, letter = await call_tool(client, "draft_letter", call, agent_auth())
    assert not failed and letter["signed_off"] is False and letter["edit_url"].endswith(letter["letter_id"])
    [kept] = (await client.get("/v1/letters", headers=auth())).json()["items"]
    assert kept["id"] == letter["letter_id"]
    failed, said = await call_tool(client, "draft_letter", call | {"fields": {}}, agent_auth())
    assert failed and "invalid_letter" in said


async def test_deleting_everything_takes_plans_letters_and_weights(client, shafaf):
    case_id = await offer(client)
    await client.put(f"/v1/cases/{case_id}/negotiation", json=PLAN, headers=auth())
    await client.post("/v1/letters", json={"kind": "resignation", "fields": RESIGNATION}, headers=auth())
    await client.put("/v1/offers/weights", json={"take_home": 5}, headers=auth())
    deleted = (await client.delete("/v1/me/data", headers=auth())).json()["deleted"]
    assert (deleted["letters"], deleted["offer_weights"]) == (1, 1)
    assert (await client.get("/v1/letters", headers=auth())).json() == {"items": []}
    assert (await client.get("/v1/offers/weights", headers=auth())).json()["take_home"] == 3

"""Every tool of the manifest is called once with valid values, against the real routes and the real database.

A tool that names a route that does not exist, or sends it a value it does not take, fails here.
"""

import json
from datetime import timedelta
from pathlib import Path

import sqlalchemy as sa
import yaml
from conftest import agent_auth, auth, call_tool, reviewed_case, verified_lawyer

from separ_api.services.reference import today

TOOLS = yaml.safe_load((Path(__file__).parents[3] / "deploy/resana/product.yaml").read_text(encoding="utf-8"))["tools"]
RUN = {"act": {"sub": "agent:jooya", "run": "run_1"}}
WHO = {"full_name": "سارا رضایی", "employer": "شرکت آبان", "written_on": "2026-12-23"}
# they return the page and stop there, so this test says nothing about the button on it
ONLY_THE_PAGE = {"answer_offer", "delete_saved_item"}
COPIES = 205  # more than one page of a route, which are 20 to 200 rows long
COPY = """
INSERT INTO {table} SELECT (jsonb_populate_record(CAST(NULL AS {table}),
    to_jsonb(r) || CAST(:over AS jsonb) || jsonb_build_object('id', gen_random_uuid(){unique}))).*
FROM (SELECT * FROM {table} WHERE {which} LIMIT 1) r, generate_series(1, :copies) AS n
"""


async def test_every_tool_of_the_manifest_works_with_valid_values(client, core, maker):
    called: set[str] = set()

    async def use(name, _given=None, who="usr_owner", **given):
        given = (_given or {}) | given
        if TOOLS[name] == "outward":  # the person said yes to exactly this on Core's card
            card = core.card(name, given, decided_by=who)
            core.approvals[card]["subject"] = who
        failed, answer = await call_tool(client, name, given, agent_auth(who, **RUN))
        assert not failed, f"{name}: {answer}"
        wanted = "requires_human" if name in ONLY_THE_PAGE else None
        assert wanted is None or answer["status"] == wanted, (name, answer)
        assert answer.get("status") not in {"pending_approval", *({"requires_human"} - {wanted})}, (name, answer)
        called.add(name)
        return answer

    # cases, offers and the plan for asking for more
    case_id, review = await reviewed_case(client, maker)
    case = {"case_id": case_id}
    await use("create_case", title="پیشنهاد")
    await use("update_case", case, status="open")
    await use("search_records", q="پرونده")
    for name in ("list_my_cases", "get_next_steps", "get_usage", "show_pay_tables", "list_letter_kinds"):
        await use(name)
    await use("get_case", case)
    offer = await use("add_offer", title="آبان", terms={"monthly_gross_toman": 90_000_000, "leave_days": 20})
    await use("update_offer_terms", case, monthly_gross_toman=80_000_000, contract_months=12, probation_months=1)
    await use("compare_offers", case_ids=[case_id, offer["id"]])
    await use("set_offer_priorities", leave=5)
    await use("get_offer_priorities")
    await use("save_negotiation_plan", case, target_monthly_toman=95_000_000)
    await use("get_negotiation_plan", case)
    await use("write_negotiation_message", case)
    await use("edit_negotiation_message", case, text="سلام، دربارهٔ حقوق صحبت کنیم؟")
    await use("suggest_dates", case)
    await use("dismiss_suggestion", key=f"open_risks:{case_id}")

    # the review of the contract
    await use("review_contract", case)
    found = {"review_id": review["id"]}
    await use("update_review_finding", found, flag_id=review["flags"][0]["id"], user_status="resolved")
    draft = await use("create_negotiation_draft", found, flag_ids=[review["flags"][0]["id"]])
    await use("list_negotiation_drafts", found)
    await use("edit_negotiation_draft", draft_id=draft["draft_id"], text="سلام، این بند را اصلاح کنیم؟")
    await use("review_contract_again", case)

    # letters
    letter = await use(
        "draft_letter", kind="certificate", fields=WHO | {"job_title": "کارشناس", "started_on": "2025-01-01"}
    )
    written = {"letter_id": letter["letter_id"]}
    await use("edit_letter", written, text=letter["text"] + "\nبا سپاس")
    text = (await use("get_letter", written))["text"]
    await use("list_letters")
    addressed = {"to": "hr@example.test", "reply_to": "sara@example.test", "subject": "گواهی کار"}
    await use("send_letter", written | addressed, text=text)
    assert len(core.calls("POST", "/messages")) == 1
    await use("answer_offer", case | WHO, message="پیشنهاد شما را با کمال میل می‌پذیرم.")

    # calculations, questions and dates
    pay = {"base_salary_toman": 25_000_000, "days_worked": 365}
    await use("calculate_rights", type="severance", inputs=pay)
    await use("save_calculation", type="severance", inputs=pay)
    await use("list_saved_calculations")
    failed, _ = await call_tool(client, "ask_labor_law", {"question": "سنوات چیست؟"}, agent_auth(**RUN))
    if not failed:  # nothing approved is about it, so no model was needed
        called.add("ask_labor_law")
    question = (await use("list_questions"))["items"][0]
    async with maker() as session:
        from sqlalchemy import update

        from separ_api.models import Question

        await session.execute(update(Question).values(status="failed"))
        await session.commit()
    await use("retry_question", question_id=question["id"])
    due = str(today() + timedelta(days=30))
    reminder = await use("add_reminder", topic="renewal", due_on=due)
    await use("update_reminder", reminder_id=reminder["id"], status="done")
    await use("list_reminders")

    # a lawyer, on both sides
    lawyer_id = await verified_lawyer(client)
    lawyer = {"lawyer_name": "Test Lawyer"}
    await use("find_lawyers", max_hourly_price_toman=1_500_000)
    await use("get_lawyer", lawyer_id=lawyer_id)
    for day in (5, 6):
        booking = {"lawyerId": lawyer_id, "date": str(today() + timedelta(days=day)), "time": "10:00"}
        await use("book_consultation", booking | lawyer)
    asked = (await use("list_consultation_requests", who="usr_lawyer"))["items"]
    first, second = ({"consultation_id": row["id"], "starts_at": row["startTime"]} for row in asked)
    await use("confirm_consultation", first, who="usr_lawyer")
    await use("decline_consultation", second, who="usr_lawyer")
    states = {row["id"]: row["status"] for row in (await use("list_consultations"))["items"]}
    assert states[first["consultation_id"]] != states[second["consultation_id"]]
    shared = await use("share_case_with_lawyer", case | lawyer, lawyer_id=lawyer_id, scope="summary")
    await use("list_case_shares", case)
    await use("stop_sharing_case", case | lawyer, share_id=shared["share_id"])
    await use("cancel_consultation", first | lawyer)

    # no list ends in silence: each says how many there are, and its last row can be reached
    long = [
        ("list_reminders", {}, "reminders", {}, ""),
        ("list_consultations", {}, "consultations", {}, ""),
        ("list_consultation_requests", {}, "consultations", {}, ""),
        ("list_case_shares", case, "case_shares", {"revoked_at": "2026-12-01T00:00:00Z"}, ""),
        ("list_negotiation_drafts", found, "negotiation_drafts", {}, ""),
    ]
    async with maker() as session:
        for _, _, table, over, unique in long[:2] + long[3:]:
            statement = COPY.format(table=table, unique=unique, which="true")
            await session.execute(sa.text(statement), {"over": json.dumps(over), "copies": COPIES})
        copy = COPY.format(table="lawyers", unique=", 'user_id', gen_random_uuid()", which="true")
        await session.execute(sa.text(copy), {"over": "{}", "copies": 25})
        for table in ("cases", "letters", "calculations"):
            copy = COPY.format(table=table, unique="", which="true")
            await session.execute(sa.text(copy), {"over": json.dumps({"handover_id": None}), "copies": 25})
        await session.commit()
    for name, given, *_ in long:
        who = "usr_lawyer" if name == "list_consultation_requests" else "usr_owner"
        first = await use(name, given, who=who)
        total = first["total"]
        assert total >= COPIES, name
        assert first["shown"] == f"20 of {total}", name
        assert "call again with skip=20" in first["more"], name
        last = await use(name, given, who=who, skip=total - 1)
        assert (len(last["items"]), last["shown"], "more" in last) == (1, f"1 of {total}", False), name
    for name in ("list_my_cases", "list_letters", "list_saved_calculations"):
        first = await use(name)
        assert len(first["items"]) == 20 and "cursor" in first["more"], name
        rest = await use(name, cursor=first["next_cursor"])
        assert rest["items"] and "more" not in rest, name
    first = await use("find_lawyers", limit=20)
    assert first["total"] == 26 and len(first["items"]) == 20 and "after=" in first["more"]
    rest = await use("find_lawyers", limit=20, after=first["items"][-1]["lawyer_id"])
    assert len(rest["items"]) == 6 and "more" not in rest
    steps = await use("get_next_steps")
    assert len(steps["items"]) <= 4 and len((await use("get_next_steps", more=True))["items"]) == steps["total"]

    await use("open_separ_page", goal="add_contract_file", item_id=case_id)
    await use("delete_saved_item", kind="case", item_id=case_id)
    assert (await client.get(f"/v1/cases/{case_id}", headers=auth())).status_code == 200
    assert called == set(TOOLS)

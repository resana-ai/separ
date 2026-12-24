import json
import uuid
from pathlib import Path

import pytest
import yaml
from conftest import auth, booked, new_case, reviewed_case, run_jobs, verified_lawyer
from sqlalchemy import func, select

from separ_api.consumer import HANDLERS, handle
from separ_api.core_client import CoreError
from separ_api.models import Base, CaseShare, OrgPlan, OutboxEvent, ProcessedEvent
from separ_api.relay import relay_once

MANIFEST = yaml.safe_load((Path(__file__).parents[3] / "deploy/resana/product.yaml").read_text(encoding="utf-8"))


def event(type_, data, event_id=None):
    body = {"specversion": "1.0", "id": event_id or f"evt_{uuid.uuid4().hex}", "type": type_, "source": "core"}
    body["time"] = "2026-12-23T08:30:00Z"
    return json.dumps(body | {"data": data}).encode()


def dsr(kind, user_id="usr_owner", **subject):
    who = {"user_id": user_id, "emails": ["a@b.test"], "phones": []} | subject
    return event("core.dsr.requested", {"dsr_id": "dsr_1", "kind": kind, "subject": who, "products": ["separ"]})


class Kafka:
    def __init__(self, fail_after=None):
        self.sent, self.fail_after = [], fail_after

    async def send_and_wait(self, topic, value, key, headers):
        if self.fail_after is not None and len(self.sent) >= self.fail_after:
            raise ConnectionError("Kafka is away")
        self.sent.append((topic, key.decode(), json.loads(value), headers))


async def everything_about(maker, user_id):
    """Rows naming the person, in any table that has a ``user_id``."""
    async with maker() as session:
        return {
            table.name: count
            for table in Base.metadata.tables.values()
            if "user_id" in table.c
            and (
                count := await session.scalar(select(func.count()).select_from(table).where(table.c.user_id == user_id))
            )
        }


def test_the_manifest_is_what_runs():
    events = MANIFEST["events"]
    assert set(HANDLERS) == set(events["consumes"])
    source = "".join(p.read_text() for p in (Path(__file__).parents[1] / "src/separ_api/services").glob("*.py"))
    assert all(f'"{type_}"' in source for type_ in events["publishes"])


def test_every_event_has_its_contract():
    root = Path(__file__).parents[3] / "contracts/events"
    assert {p.stem for p in root.glob("*.json")} == set(MANIFEST["events"]["publishes"])
    assert {p.stem for p in (root / "consumed").glob("*.json")} == set(MANIFEST["events"]["consumes"])


async def test_what_is_published_matches_its_contract(client, maker):
    case_id, _ = await reviewed_case(client, maker)
    await client.delete(f"/v1/cases/{case_id}", headers=auth())
    async with maker() as session:
        sent = [row.event for row in await session.scalars(select(OutboxEvent).order_by(OutboxEvent.seq))]
    # the deadline event has its own test in test_letters_out.py
    assert [e["type"] for e in sent] == [
        t for t in MANIFEST["events"]["publishes"] if t != "separ.deadline.approaching"
    ]
    for one in sent:
        path = Path(__file__).parents[3] / f"contracts/events/{one['type']}.json"
        schema = json.loads(path.read_text(encoding="utf-8"))["properties"]["data"]
        assert set(one["data"]) == set(schema["required"]) == set(schema["properties"])


async def test_the_relay_sends_each_event_once_and_in_order(client, maker):
    case_id, _ = await reviewed_case(client, maker)
    away = Kafka(fail_after=1)
    with pytest.raises(ConnectionError):
        await relay_once(maker, away)
    kafka = Kafka()
    assert await relay_once(maker, kafka) == 2  # nothing is lost when Kafka goes away
    assert await relay_once(maker, kafka) == 0
    assert [(topic, key, sent["type"]) for topic, key, sent, _ in kafka.sent] == [
        ("separ.case", case_id, "separ.case.created"),
        ("separ.review", case_id, "separ.review.completed"),
    ]
    assert kafka.sent[0][3] == [("content-type", b"application/cloudevents+json")]


async def test_a_delete_request_really_deletes(client, maker, core):
    case_id, _ = await reviewed_case(client, maker)
    lawyer_id = await verified_lawyer(client)
    await booked(client, lawyer_id, notes="راز", shareCase=True, caseId=case_id)
    body = {"type": "severance", "inputs": {"base_salary": 1000, "days_worked": 365}}
    await client.post("/v1/calculations", json=body, headers=auth())
    await client.post("/v1/questions", json={"text": "سنوات چیست؟"}, headers=auth())
    neighbour = await new_case(client, auth("usr_2"))
    raw = dsr("delete")
    assert await handle(maker, raw) is True
    assert await everything_about(maker, "usr_owner") == {}
    assert core.files == {}
    [answer] = core.calls("POST", "/dsr/dsr_1/result")
    assert answer["status"] == "completed" and answer["summary"]["deleted"]["cases"] == 1
    assert (await client.get("/v1/shared-cases", headers=auth("usr_lawyer"))).json() == {"items": []}
    assert (await client.get(f"/v1/cases/{neighbour}", headers=auth("usr_2"))).status_code == 200
    assert await handle(maker, raw) is False
    assert len(core.calls("POST", "/dsr/dsr_1/result")) == 1


async def test_a_deletion_core_cannot_confirm_is_tried_again(client, maker, core):
    await reviewed_case(client, maker)
    raw = dsr("delete")
    core.down = True
    with pytest.raises(CoreError):
        await handle(maker, raw)
    assert "cases" in await everything_about(maker, "usr_owner")
    async with maker() as session:
        assert await session.scalar(select(func.count()).select_from(ProcessedEvent)) == 0
    core.down = False
    assert await handle(maker, raw) is True
    assert await everything_about(maker, "usr_owner") == {}


async def test_an_access_request_exports_the_persons_data(client, maker, core):
    case_id, _ = await reviewed_case(client, maker)
    await client.post("/v1/questions", json={"text": "سنوات چیست؟"}, headers=auth())
    await new_case(client, auth("usr_2"), title="مال دیگری")
    await handle(maker, dsr("access"))
    [answer] = core.calls("POST", "/dsr/dsr_1/result")
    export = core.files[answer["export_file_id"]].decode()
    assert case_id in export and "سنوات چیست؟" in export and "سفته" in export
    assert "مال دیگری" not in export


async def test_a_request_about_someone_unknown_finds_nothing(client, maker, core):
    await handle(maker, dsr("access", "usr_nobody"))
    [answer] = core.calls("POST", "/dsr/dsr_1/result")
    assert answer["summary"] == {"found": False} and answer["export_file_id"] is None


async def test_a_deleted_lawyer_leaves_no_trace(client, maker, core):
    case_id, _ = await reviewed_case(client, maker)
    lawyer_id = await verified_lawyer(client)
    await booked(client, lawyer_id, shareCase=True, caseId=case_id)
    await handle(maker, event("core.user.deleted", {"user_id": "usr_lawyer", "org_ids": []}))
    assert await everything_about(maker, "usr_lawyer") == {}
    assert (await client.get("/v1/lawyers")).json() == []
    [share] = (await client.get(f"/v1/cases/{case_id}/shares", headers=auth())).json()["items"]
    assert (share["status"], share["lawyer_name"]) == ("revoked", "")
    [row] = (await client.get("/v1/consultations", headers=auth())).json()["items"]
    assert row["status"] == "cancelled"


async def test_a_revoked_consent_closes_the_share(client, maker, core):
    case_id, _ = await reviewed_case(client, maker)
    lawyer_id = await verified_lawyer(client)
    await booked(client, lawyer_id)
    await client.post(
        f"/v1/cases/{case_id}/shares",
        json={"lawyer_id": lawyer_id, "scope": "full"},
        headers=auth() | {"X-Resana-Org": "org_1"},
    )
    async with maker() as session:
        grant_id = await session.scalar(select(CaseShare.grant_id))
    data = {"grant_id": grant_id, "purpose": "lawyer_share", "product": "separ", "resource": "x"}
    await handle(maker, event("core.consent.revoked", data))
    assert (await client.get("/v1/shared-cases", headers=auth("usr_lawyer"))).json() == {"items": []}


async def test_a_changed_plan_is_read_again(client, maker, core):
    member = auth() | {"X-Resana-Org": "org_1"}
    await client.get("/v1/usage", headers=member)
    core.limits = {"questions_per_month": 7, "reviews_per_month": 1}
    assert (await client.get("/v1/usage", headers=member)).json()["questions_per_month"]["limit"] == 50
    await handle(maker, event("core.entitlement.changed", {"org_id": "org_1", "product": "kadr"}))
    async with maker() as session:
        assert await session.get(OrgPlan, "org_1") is not None
    await handle(maker, event("core.entitlement.changed", {"org_id": "org_1", "product": "separ"}))
    assert (await client.get("/v1/usage", headers=member)).json()["questions_per_month"]["limit"] == 7


async def test_what_is_not_an_event_is_skipped(maker, core):
    assert await handle(maker, b"not json") is False
    assert await handle(maker, event("core.org.created", {})) is False


async def test_no_event_without_its_change(client, maker, core):
    await run_jobs(maker)
    await client.post("/v1/cases", json={"title": ""}, headers=auth())
    async with maker() as session:
        assert await session.scalar(select(func.count()).select_from(OutboxEvent)) == 0


@pytest.mark.parametrize("kind", ["access", "delete"])
async def test_privacy_address_checked_before_reading_or_removing_data(client, maker, core, kind):
    mine = await new_case(client)
    before = await everything_about(maker, "usr_owner")
    base = {"kind": kind, "subject": {"user_id": "usr_owner"}, "products": ["separ"]}
    for value in [None, True, False, 123, "", " ", "../other", "a/b", {"x": "y"}]:
        bad = {**base, "dsr_id": value}
        with pytest.raises(CoreError, match="dsr_id"):
            await handle(maker, event("core.dsr.requested", bad))
    bad = base
    with pytest.raises(CoreError, match="dsr_id"):
        await handle(maker, event("core.dsr.requested", bad))
    for address in [[], ["tik"], None, "separ", ["separ", False]]:
        bad = {**base, "dsr_id": "dsrr_1", "products": address}
        await handle(maker, event("core.dsr.requested", bad))
    assert not core.files
    assert not core.calls("POST", "/dsr/dsrr_1/result")
    assert await everything_about(maker, "usr_owner") == before
    assert (await client.get(f"/v1/cases/{mine}", headers=auth())).status_code == 200


async def test_account_deletion_requires_a_real_user_id(client, maker, core):
    mine = await new_case(client, auth("True"))
    before = await everything_about(maker, "True")
    for value in (None, True, False, 99, "", "x/y", ["other"]):
        with pytest.raises(CoreError, match="user_id"):
            await handle(maker, event("core.user.deleted", {"user_id": value}))
    assert not core.files
    assert await everything_about(maker, "True") == before
    assert (await client.get(f"/v1/cases/{mine}", headers=auth("True"))).status_code == 200

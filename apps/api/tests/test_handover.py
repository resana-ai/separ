"""An offer that Jooya or Jaryan hands over, pay in a city, and the next steps."""

import uuid
from datetime import timedelta

import httpx
import pytest
from conftest import auth, new_case, reviewed_case

from separ_api import siblings
from separ_api.services import offers
from separ_api.services.common import now
from separ_api.services.reference import today

TERMS = {"monthly_gross_irr": 250_000_000, "job_title": "کارشناس فروش"}


class Sender:
    """``GET /v1/offer-handovers/{id}`` as agreed with Jooya and Jaryan."""

    def __init__(self) -> None:
        self.id = str(uuid.uuid4())
        self.status = 200
        self.body = {
            "id": self.id,
            "product": "jooya",
            "user_id": "usr_owner",
            "expires_at": (now() + timedelta(minutes=15)).isoformat(),
            "offer": {
                "title": "کارشناس فروش، شرکت آبان",
                "company": "شرکت آبان",
                "job_title": "کارشناس فروش",
                "city": "شیراز",
                "monthly_gross_irr": None,
                "answer_by": (today() + timedelta(days=5)).isoformat(),
            },
        }

    def handle(self, request: httpx.Request) -> httpx.Response:
        assert request.headers["authorization"] == "Bearer for-this-product"
        if self.status == 0:
            raise httpx.ConnectError("down", request=request)
        if request.url.path != f"/api/v1/offer-handovers/{self.id}":
            return httpx.Response(404, json={"code": "not_found"})
        return httpx.Response(self.status, json=self.body)


@pytest.fixture
def sender(monkeypatch, core) -> Sender:
    core.products |= {"jooya", "jaryan"}
    fake = Sender()
    monkeypatch.setattr(siblings, "_siblings", siblings.Siblings(httpx.MockTransport(fake.handle)))
    return fake


async def read(client, handover_id, sub="usr_owner", product="jooya"):
    return await client.post(
        "/v1/offers/handover",
        json={"product": product, "id": handover_id, "token": "for-this-product"},
        headers=auth(sub),
    )


async def test_reading_an_offer_shows_only_what_was_sent_and_stores_nothing(client, sender):
    offer = (await read(client, sender.id)).json()
    assert (offer["title"], offer["city"], offer["monthly_gross_irr"]) == ("کارشناس فروش، شرکت آبان", "شیراز", None)
    assert (await client.get("/v1/cases", headers=auth())).json() == {"items": [], "total": 0}


async def test_long_texts_are_cut_instead_of_losing_the_offer(client, sender):
    sender.body["offer"] |= {"title": "ع" * 400, "company": "ش" * 300, "job_title": "ک" * 300, "city": " "}
    offer = (await read(client, sender.id)).json()
    assert [len(offer[key]) for key in ("title", "company", "job_title")] == [255, 120, 120]
    assert offer["city"] is None


async def test_someone_elses_expired_unknown_or_broken_handover_is_refused(client, sender):
    assert (await read(client, sender.id, sub="usr_other")).json()["code"] == "handover_gone"
    assert (await read(client, str(uuid.uuid4()))).status_code == 404
    assert (await read(client, sender.id, product="kadr")).status_code == 422
    bare = await client.post("/v1/offers/handover", json={"product": "jooya", "id": sender.id}, headers=auth())
    assert bare.status_code == 503
    sender.body["expires_at"] = (now() - timedelta(seconds=1)).isoformat()
    assert (await read(client, sender.id)).status_code == 404
    sender.body = {"offer": "?"}
    assert (await read(client, sender.id)).status_code == 502
    sender.status = 0
    assert (await read(client, sender.id)).json()["code"] == "sender_unavailable"


async def test_a_confirmed_offer_is_kept_once_with_its_answer_date(client, sender):
    answer_by = (today() + timedelta(days=5)).isoformat()
    ref = {"product": "jooya", "id": sender.id, "token": "for-this-product"}
    body = {"title": "شرکت آبان", "terms": TERMS, "answer_by": answer_by, "handover": ref}
    first = await client.post("/v1/offers", json=body, headers=auth())
    again = await client.post("/v1/offers", json=body, headers=auth())
    assert first.status_code == 201 and first.json() == again.json()
    [case] = (await client.get("/v1/cases", headers=auth())).json()["items"]
    assert (case["source"], case["kind"], case["has_terms"]) == ("jooya", "offer", True)
    [reminder] = (await client.get("/v1/reminders", headers=auth())).json()["items"]
    assert (reminder["topic"], reminder["due_on"], reminder["case_id"]) == ("answer_offer", answer_by, case["id"])
    # another person cannot claim it
    assert (await client.post("/v1/offers", json=body, headers=auth("usr_other"))).status_code == 404


async def test_an_offer_can_be_added_by_hand(client, sender):
    made = await client.post("/v1/offers", json={"title": "دستی", "terms": TERMS}, headers=auth())
    case = (await client.get(f"/v1/cases/{made.json()['id']}", headers=auth())).json()
    assert (case["source"], case["terms"]["monthly_gross_irr"]) == ("direct", 250_000_000)


async def test_pay_is_asked_for_the_city_and_a_wider_area_is_named(shafaf):
    wide = await offers.market_pay("بک‌اند", 200_000_000, "شیراز")
    assert (wide["wider"], wide["place_fa"], wide["people"]) == (True, "سراسر ایران", "20-49")
    assert shafaf.asked[-1][1]["location"] == "city:shiraz"
    shafaf.body["location"] = {"id": "city:shiraz", "name_fa": "شیراز", "name_en": "Shiraz"}
    assert (await offers.market_pay("بک‌اند", 200_000_000, "شیراز"))["wider"] is False
    # A country query cannot present the previous city's figure as a nationwide comparison.
    assert await offers.market_pay("بک‌اند", 200_000_000, "ناکجا") == {"status": "no_data"}
    shafaf.body["location"] = {"id": "country:ir", "name_fa": "سراسر ایران", "name_en": "All of Iran"}
    unknown = await offers.market_pay("بک‌اند", 200_000_000, "ناکجا")
    assert unknown["wider"] is True and "location" not in shafaf.asked[-1][1]


async def test_next_steps_come_from_saved_rows_and_can_be_put_away(client, maker, core):
    case_id, review = await reviewed_case(client, maker)
    due = (today() + timedelta(days=3)).isoformat()
    await client.post(
        "/v1/reminders", json={"topic": "sign_contract", "due_on": due, "case_id": case_id}, headers=auth()
    )
    bare = await new_case(client, title="آفر", kind="offer")
    for title in ("الف", "ب"):
        await client.post("/v1/offers", json={"title": title, "terms": TERMS}, headers=auth())
    steps = (await client.get("/v1/advice", headers=auth())).json()["items"]
    assert [step["kind"] for step in steps][0] == "deadline" and steps[0]["date"] == due
    kinds = {step["kind"]: step for step in steps}
    assert set(kinds) == {"deadline", "open_risks", "enter_terms", "compare_offers"}
    risky = [f for f in review["flags"] if f["severity"] in ("conflict", "high_risk")]
    assert (kinds["open_risks"]["count"], kinds["open_risks"]["case_id"]) == (len(risky), case_id)
    assert kinds["enter_terms"]["case_id"] == bare and kinds["compare_offers"]["count"] == 2
    only = (await client.get("/v1/advice", params={"case_id": case_id}, headers=auth())).json()["items"]
    assert {step["case_id"] for step in only} == {case_id}
    key = kinds["enter_terms"]["key"]
    assert (await client.post("/v1/advice/dismissed", json={"key": key}, headers=auth())).status_code == 204
    left = (await client.get("/v1/advice", headers=auth())).json()["items"]
    assert "enter_terms" not in {step["kind"] for step in left}
    assert (await client.get("/v1/advice", headers=auth("usr_other"))).json() == {"items": [], "total": 0}


async def test_a_draft_can_be_edited_by_its_owner(client, maker):
    _, review = await reviewed_case(client, maker)
    drafts = f"/v1/reviews/{review['id']}/negotiation-drafts"
    draft = (await client.post(drafts, json={}, headers=auth())).json()
    saved = await client.put(f"/v1/negotiation-drafts/{draft['id']}", json={"text": "متن من"}, headers=auth())
    assert saved.status_code == 204
    assert (await client.get(drafts, headers=auth())).json()["items"][0]["text"] == "متن من"

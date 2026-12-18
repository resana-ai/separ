"""The terms of an offer, and two to four offers side by side."""

import re
import uuid
from datetime import date
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from separ_api.core_auth import Principal
from separ_api.crypto import cipher_for
from separ_api.domain.ranking import CRITERIA, rank
from separ_api.domain.text import search_text
from separ_api.errors import Problem
from separ_api.models import Case, OfferWeights, Reminder
from separ_api.services import calculations, cases
from separ_api.services.calculations import NetPayIn, Rials
from separ_api.services.history import newest_matches
from separ_api.siblings import get_siblings

Benefit = Literal[
    "meals", "transport", "health", "bonus", "training", "equipment", "flexible", "loan", "stock", "childcare"
]
Weight = Annotated[int, Field(ge=0, le=5)]


class Weights(BaseModel):
    """How much each part matters, from 0 (not at all) to 5. Equal until the person changes them."""

    model_config = ConfigDict(extra="forbid")

    take_home: Weight = 3
    benefits: Weight = 3
    hours: Weight = 3
    leave: Weight = 3
    notice: Weight = 3


class Terms(BaseModel):
    """What the person read in the offer. Everything but the pay may be unknown."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    monthly_gross_irr: Rials
    yearly_extra_irr: int | None = Field(default=None, ge=0, le=10**13)
    children_count: int = Field(default=0, ge=0, le=20)
    weekly_hours: int | None = Field(default=None, ge=1, le=100)
    contract_months: int | None = Field(default=None, ge=1, le=600)
    probation_months: int | None = Field(default=None, ge=0, le=24)
    leave_days: int | None = Field(default=None, ge=0, le=100)
    remote_days: int | None = Field(default=None, ge=0, le=7)
    insured: bool | None = None
    starts_on: date | None = None
    notice_days: int | None = Field(default=None, ge=0, le=365)
    benefits: list[Benefit] | None = Field(default=None, max_length=10)  # empty means none, None means not known
    job_title: str | None = Field(default=None, max_length=120)
    city: str | None = Field(default=None, max_length=60)


async def terms_of(session: AsyncSession, case: Case) -> Terms | None:
    if case.terms_enc is None:
        return None
    return Terms.model_validate((await cipher_for(session, case.user_id)).open_json(case.terms_enc))


async def save_terms(session: AsyncSession, principal: Principal, case_id: uuid.UUID, terms: Terms | None) -> None:
    case = await cases.owned_case(session, principal.sub, case_id, for_update=True)
    case.terms_enc = (
        (await cipher_for(session, principal.sub)).seal_json(terms.model_dump(mode="json")) if terms else None
    )
    await session.commit()


async def _place(city: str) -> str | None:
    """Shafaf suggestions are prefix matches. Only use an exact, unambiguous city."""
    status, found = await get_siblings().read("shafaf", "/v1/locations", q=city)
    items = found.get("items") if status == 200 else None
    if not isinstance(items, list):
        return None
    wanted = search_text(city).strip()
    matches = {
        place
        for item in items
        if isinstance(item, dict)
        and isinstance(place := item.get("id"), str)
        and place.startswith("city:")
        and any(
            isinstance(label, str) and search_text(label).strip() == wanted
            for label in (item.get("name_en"), item.get("name_fa"), place.removeprefix("city:"))
        )
    }
    return matches.pop() if wanted and len(matches) == 1 else None


async def _market_link(value: object) -> str | None:
    """Allow a public salary page under the registered service, without any private parameters."""
    if isinstance(value, str) and (service := await get_siblings().find("shafaf")):
        prefix = f"{service.web}/salaries/"
        if value.startswith(prefix) and re.fullmatch(r"[a-z0-9-]+(?:/[a-z0-9-]+)?/?", value[len(prefix) :]):
            return value
    return None


async def market_pay(job_title: str | None, net_irr: int | None, city: str | None = None) -> dict[str, Any]:
    """What people reported to Shafaf for the job. Only the job title and the city leave Separ; the amount is
    compared here. With too few reports for the city Shafaf answers for a wider area, and ``wider`` says so."""
    if not job_title:
        return {"status": "no_title"}
    place = await _place(city) if city else None
    where = {"location": place} if place else {}
    status, cell = await get_siblings().read(
        "shafaf", "/v1/salaries", role=job_title, basis="nominal", pay="net", **where
    )
    if status == 404 and cell.get("candidates") is not None:
        return {"status": "unknown_title"}
    if status != 200:
        return {"status": "unavailable"}
    band = cell.get("p50_range")
    if not isinstance(band, dict) or cell.get("status") != "ok" or band.get("currency") != "IRR":
        return {"status": "no_data"}
    expected = {"basis": "nominal", "pay": "net", "pay_period": "monthly", "currency": "IRR"}
    if any(cell.get(key, required) != required for key, required in expected.items()):
        return {"status": "no_data"}
    low, high = band.get("min"), band.get("max")
    if type(low) is not int or type(high) is not int or not 0 <= low < high:
        return {"status": "no_data"}
    role, location = cell.get("role"), cell.get("location")
    if not isinstance(role, dict) or not isinstance(location, dict):
        return {"status": "no_data"}
    if str(location.get("id")).startswith("city:") and location.get("id") != place:
        return {"status": "no_data"}
    position = None if net_irr is None else "below" if net_irr < low else "above" if net_irr >= high else "near"
    return {
        "status": "ok",
        "role_fa": role.get("title_fa"),
        "role_en": role.get("title_en"),
        "place_fa": location.get("name_fa"),
        "place_en": location.get("name_en"),
        "wider": bool(city) and (place is None or location.get("id") != place),
        "low_irr": low,
        "high_irr": high,
        "people": cell.get("n_bucket"),
        "published_at": cell.get("published_at"),
        "url": await _market_link(cell.get("url")),
        "position": position,
    }


async def evaluate(session: AsyncSession, terms: Terms) -> dict[str, Any]:
    """Net pay needs an approved table of the year. Without one the comparison says so and keeps the gross."""
    net: int | None = None
    ruleset = None
    try:
        inputs = NetPayIn(gross_salary=terms.monthly_gross_irr, children_count=terms.children_count)
        result, _ = await calculations.compute(session, inputs)
        net, ruleset = int(result["net_pay"]), result["ruleset"]
    except Problem as exc:
        if exc.slug != "no-ruleset-for-date":
            raise
    hours = terms.weekly_hours
    await session.commit()  # nothing was changed; gives the connection back while Shafaf is asked
    return {
        "net_monthly_irr": net,
        "net_hourly_irr": round(net * 12 / (hours * 52)) if net is not None and hours else None,
        "ruleset": ruleset,
        "market": await market_pay(terms.job_title, net, terms.city),
    }


async def search_history(
    session: AsyncSession,
    user_id: str,
    query: str | None,
    cursor: uuid.UUID | None,
    limit: int,
    selected: list[uuid.UUID],
) -> dict[str, Any]:
    """Apply eligibility before paging so older offers survive unrelated cases."""
    cipher = await cipher_for(session, user_id)
    eligible = select(Case).where(Case.user_id == user_id, Case.status == "open", Case.terms_enc.is_not(None))

    def describe(row: Case) -> tuple[str, dict[str, Any]]:
        title = cipher.open(row.title_enc)
        return search_text(title), {"id": row.id, "title": title}

    page = await newest_matches(session, eligible, Case.updated_at, query, cursor, limit, describe)
    if not selected:
        return page.body()
    checked = await session.scalars(eligible.where(Case.id.in_(selected)))
    by_id = {row.id: describe(row)[1] for row in checked}
    return page.body() | {"selected": [by_id[k] for k in dict.fromkeys(selected) if k in by_id]}


async def compare(session: AsyncSession, principal: Principal, case_ids: list[uuid.UUID]) -> list[dict[str, Any]]:
    rows = {
        case.id: (case, review)
        for case, review in (await cases.listing(session, principal.sub, limit=len(case_ids) or 1, ids=case_ids))[0]
    }
    out = []
    for case_id in dict.fromkeys(case_ids):
        if case_id not in rows:
            await cases.owned_case(session, principal.sub, case_id)  # raises "not found"
        case, review = rows[case_id]
        terms = await terms_of(session, case)
        next_deadline = await session.scalar(
            select(Reminder.due_on)
            .where(Reminder.case_id == case.id, Reminder.status == "open", Reminder.due_on.is_not(None))
            .order_by(Reminder.due_on)
            .limit(1)
        )
        out.append(
            await cases.view(session, case, review)
            | {
                "terms": terms.model_dump() if terms else None,
                "value": await evaluate(session, terms) if terms else None,
                "next_deadline": next_deadline,
            }
        )
    return out


async def weights_of(session: AsyncSession, user_id: str) -> Weights:
    row = await session.get(OfferWeights, user_id)
    return Weights.model_validate(row.weights) if row else Weights()


async def save_weights(session: AsyncSession, principal: Principal, weights: Weights) -> None:
    values = {"weights": weights.model_dump()}
    await session.execute(
        insert(OfferWeights)
        .values(user_id=principal.sub, **values)
        .on_conflict_do_update(index_elements=["user_id"], set_=values)
    )
    await session.commit()


async def ranked(session: AsyncSession, principal: Principal, items: list[dict[str, Any]]) -> dict[str, Any] | None:
    """The compared offers in the order of the person's weights. None with fewer than two that have terms."""
    known = [i for i in items if i["terms"]]
    if len(known) < 2:
        return None
    # pay after deductions, unless no approved table exists: then all of them by the gross
    net = all(i["value"]["net_monthly_irr"] is not None for i in known)
    values = {
        str(i["id"]): {
            "take_home": i["value"]["net_monthly_irr"] if net else i["terms"]["monthly_gross_irr"],
            "benefits": None if i["terms"]["benefits"] is None else len(set(i["terms"]["benefits"])),
            "hours": i["terms"]["weekly_hours"],
            "leave": i["terms"]["leave_days"],
            "notice": i["terms"]["notice_days"],
        }
        for i in known
    }
    weights = (await weights_of(session, principal.sub)).model_dump()
    return {"weights": weights, "criteria": CRITERIA, "pay": "net" if net else "gross"} | rank(values, weights)

"""Amounts of an agent are toman, whole, and said back in words: 25 for «۲۵ میلیون تومان» must never be calculated."""

import pytest
from conftest import agent_auth, auth, call_tool

from separ_api.mcp_actions import ACTIONS
from separ_api.mcp_money import WAGE, in_words, parse, to_toman
from separ_api.mcp_server import mcp_server

YEAR = {"days_worked": 365}


@pytest.mark.parametrize(
    "said",
    [
        25_000_000,
        25_000_000.0,
        "25000000",
        "25,000,000",
        "۲۵۰۰۰۰۰۰",
        "۲۵٬۰۰۰٬۰۰۰ تومان",
        "٢٥ میلیون تومان",
        "25 million toman",
        "۲۵ میلیون تومن",
        "250000000 ریال",
        "۲۵۰ میلیون ریال",
        "250,000,000 rials",
    ],
)
def test_one_amount_however_it_is_written(said):
    assert parse(said, WAGE) == 25_000_000


@pytest.mark.parametrize("said", [25, "25", "۲۵", "25 تومان", "25000", 0, -25_000_000, "25.000"])
def test_a_part_of_an_amount_is_refused(said):
    with pytest.raises(ValueError, match=r"too little|send one amount"):
        parse(said, WAGE)


@pytest.mark.parametrize(
    "said", ["25 تا 35 میلیون تومان", "۲۵ تا ۳۵", "about 25", "", None, True, "25000000 دلار", "nan"]
)
def test_what_is_not_one_amount_is_refused(said):
    with pytest.raises(ValueError, match="send one amount"):
        parse(said, WAGE)


def test_rials_sent_as_toman_need_their_unit():
    with pytest.raises(ValueError, match="may be rials"):
        parse(250_000_000, WAGE)
    assert parse("250000000 تومان", WAGE) == 250_000_000  # somebody does earn this, and it was said
    with pytest.raises(ValueError, match="too much"):
        parse("25000000 میلیون تومان", WAGE)


def test_words():
    assert in_words(25_500_000) == "۲۵ میلیون و ۵۰۰ هزار تومان (25 million 500 thousand toman)"
    assert in_words(1_000_000_007) == "۱ میلیارد و ۷ تومان (1 billion 7 toman)"
    assert in_words(0) == "۰ تومان (0 toman)"


def test_every_amount_of_an_answer_has_its_unit_in_the_name():
    calculation = {"inputs": {"gross_salary": 100, "children_count": 1}, "result": {"net_pay": 90, "year": 1404}}
    seen = to_toman({"terms": {"monthly_gross_irr": 105, "yearly_extra_irr": None}, "calculations": [calculation]})
    assert seen["terms"] == {"monthly_gross_toman": 10, "yearly_extra_toman": None}
    assert seen["calculations"][0] == {
        "inputs": {"gross_salary_toman": 10, "children_count": 1},
        "result": {"net_pay_toman": 9, "year": 1404},
    }
    assert to_toman({"hourlyRate": 50, "priceIrr": 20}) == {"hourlyRateToman": 5, "priceToman": 2}


async def test_no_tool_takes_rials(client):
    for tool in await mcp_server.list_tools():
        text = str(tool.input_schema)
        assert "_irr" not in text, tool.name
        assert "in rials" not in (tool.description or ""), tool.name
    terms = str({t.name: t.input_schema for t in await mcp_server.list_tools()}["add_offer"])
    assert "monthly_gross_toman" in terms and "In TOMAN" in terms
    assert {a.name for a in ACTIONS} >= {"add_offer", "save_calculation"}


async def test_the_calculator_refuses_a_part_and_counts_the_whole(client, table):
    async def severance(said):
        given = {"type": "severance", "inputs": {"base_salary_toman": said} | YEAR}
        return await call_tool(client, "calculate_rights", given, agent_auth())

    for part in (25, "۲۵", 250_000_000):
        failed, said = await severance(part)
        assert failed and "invalid_calculator_input" in said and "severance_amount" not in said
    for whole in (25_000_000, "۲۵ میلیون تومان", "250000000 ریال"):
        failed, seen = await severance(whole)
        assert not failed and seen["result"]["severance_amount_toman"] == 25_000_000
        assert seen["entered"] == {"base_salary_toman": in_words(25_000_000)} and "minimum_wage" not in seen
        assert next(iter(seen)) == "entered"
    old = {"type": "severance", "inputs": {"base_salary": 250_000_000} | YEAR}
    failed, said = await call_tool(client, "calculate_rights", old, agent_auth())
    assert failed and "base_salary_toman" in said


async def test_pay_below_the_minimum_is_counted_and_pointed_out(client, table):
    given = {"type": "net_pay", "inputs": {"gross_salary_toman": 5_000_000}}
    failed, seen = await call_tool(client, "calculate_rights", given, agent_auth())
    assert not failed and seen["result"]["net_pay_toman"] == 4_650_000
    assert (
        "below the minimum monthly wage of 1404" in seen["minimum_wage"] and in_words(7_166_184) in seen["minimum_wage"]
    )
    half = {"title": "نیمه‌وقت", "terms": {"monthly_gross_toman": 5_000_000, "weekly_hours": 22}}
    failed, made = await call_tool(client, "add_offer", half, agent_auth())
    assert not failed and "minimum_wage" not in made  # half the hours, more than half the minimum
    longer = {"case_id": made["id"], "weekly_hours": 44, "monthly_gross_toman": 5_000_000}
    failed, done = await call_tool(client, "update_offer_terms", longer, agent_auth())
    assert not failed and "minimum_wage" in done


async def test_without_a_table_the_minimum_is_not_claimed(client):
    given = {"type": "severance", "inputs": {"base_salary_toman": 25_000_000} | YEAR}
    failed, seen = await call_tool(client, "calculate_rights", given, agent_auth())
    assert not failed and "Not compared" in seen["minimum_wage"]


async def test_an_offer_and_a_calculation_are_kept_in_rials(client, table):
    offer = {"title": "الف", "terms": {"monthly_gross_toman": "۲۵ میلیون تومان", "yearly_extra_toman": 50_000_000}}
    failed, made = await call_tool(client, "add_offer", offer, agent_auth())
    assert not failed and made["entered"]["monthly_gross_toman"] == in_words(25_000_000)
    terms = (await client.get(f"/v1/cases/{made['id']}", headers=auth())).json()["terms"]
    assert (terms["monthly_gross_irr"], terms["yearly_extra_irr"]) == (250_000_000, 500_000_000)
    failed, said = await call_tool(client, "add_offer", offer | {"terms": {"monthly_gross_toman": 25}}, agent_auth())
    assert failed and "too little" in said
    assert len((await client.get("/v1/cases", headers=auth())).json()["items"]) == 1
    keep = {"type": "severance", "inputs": {"base_salary_toman": 25_000_000} | YEAR}
    failed, kept = await call_tool(client, "save_calculation", keep, agent_auth())
    assert not failed and kept["result"]["severance_amount_toman"] == 25_000_000
    rows = (await client.get("/v1/calculations", headers=auth())).json()["items"]
    assert rows[0]["inputs"]["base_salary"] == 250_000_000


async def test_an_input_the_tool_does_not_know_is_not_ignored(client):
    given = {"case_id": "00000000-0000-4000-8000-000000000000", "monthly_gross_irr": 250_000_000}
    failed, said = await call_tool(client, "update_offer_terms", given, agent_auth())
    assert failed and "unknown_input: monthly_gross_irr" in said

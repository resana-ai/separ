import json
import uuid

import httpx
import pytest
from conftest import CONTRACT, agent_auth, auth, reviewed_case, run_jobs, upload

from separ_api.services import comparison


def completion(raw, name="prioritize_findings", stop="tool_calls"):
    call = {"type": "function", "function": {"name": name, "arguments": raw}}
    return {"choices": [{"finish_reason": stop, "message": {"tool_calls": [call]}}]}


@pytest.mark.parametrize(
    "raw",
    [
        '{"priority":["f2","f2"]}',
        '{"priority":["f1","invented"]}',
        '{"priority":["f1"]}',
        '{"priority":["f1","f2"],"text":"legal advice"}',
        '{"priority":["f2","f1"],"priority":["f1","f2"]}',
        '{"priority":["f2",false]}',
        '{"priority":"f1"}',
    ],
)
def test_only_verified_selections_are_accepted(raw):
    with pytest.raises(ValueError):
        comparison._parse(completion(raw), {"f1": {}, "f2": {}}, 2)


def test_selection_cannot_omit_or_push_down_a_new_high_risk_finding():
    options = {
        "f1": {"change": "removed", "signal": "high_risk"},
        "f2": {"change": "added", "signal": "info"},
        "f3": {"change": "added", "signal": "conflict"},
    }

    def rank(*keys):
        return comparison._parse(completion(json.dumps({"priority": keys})), options, 2)

    with pytest.raises(ValueError):
        rank("f1", "f2")
    with pytest.raises(ValueError):
        rank("f2", "f3")
    assert rank("f3", "f2") == ["f3", "f2"]
    options["f4"] = {"change": "added", "signal": "high_risk"}
    with pytest.raises(ValueError):
        rank("f3", "f1")
    assert rank("f4", "f3") == ["f4", "f3"]


async def test_choosing_findings_stays_bound_to_one_owner_and_review_pair(client, maker, core):
    case_id, _ = await reviewed_case(client, maker)
    path = f"/v1/cases/{case_id}/changes"
    await upload(client, case_id, "مدت دوره آزمایشی یک ماه است و از کارمند سفته دریافت نمی‌شود. NEVER_SEND_548")
    await run_jobs(maker)
    original = (await client.get(path, headers=auth())).json()
    assert len(original["resolved"]) >= 2
    payload = {k: original[k] for k in ("before", "after", "before_review_id", "after_review_id")}
    payload["allow_rule_labels"] = True

    async def ask(headers, **more):
        return await client.post(path + "/highlights", headers=headers, json=payload | more)

    assert (await ask(auth("usr_other"))).status_code == 404
    assert (await ask(agent_auth())).status_code == 403
    assert (await ask(auth(scope="separ.reviews:read"))).status_code == 403
    assert (await ask(auth(scope="separ.reviews:write"))).status_code == 403
    assert (await ask(auth(), allow_rule_labels=False)).status_code == 422
    assert (await ask(auth(), before_review_id=str(uuid.uuid4()))).status_code == 409
    assert not any(path == "/ai/chat/completions" for _, path, _ in core.sent)
    assert (await ask(auth())).status_code == 503
    good = '{"priority":["f2","f1"]}'
    core.ai = lambda _: httpx.Response(200, json=completion(good, stop="length"))
    assert (await ask(auth())).status_code == 502
    core.ai = lambda _: httpx.Response(200, json=completion(good, name="share_case"))
    assert (await ask(auth())).status_code == 502
    assert (await client.get("/v1/usage", headers=auth())).json()["questions_per_month"]["used"] == 0
    core.ai = lambda _: httpx.Response(200, json=completion(good))
    result = await ask(auth())
    assert result.status_code == 200 and "no-store" in result.headers["cache-control"]
    assert result.json() == {"items": [{"group": "resolved", "index": i} for i in [1, 0]]}
    assert (await client.get("/v1/usage", headers=auth())).json()["questions_per_month"]["used"] == 1
    for _, endpoint, request in core.sent:
        if endpoint != "/ai/chat/completions":
            continue
        wire = json.dumps(request, ensure_ascii=False)
        assert all(
            value not in wire
            for value in [case_id, payload["before_review_id"], "usr_owner", CONTRACT, "NEVER_SEND_548"]
        )
        options = json.loads(request["messages"][1]["content"])
        assert all(set(option) == {"change", "signal", "label"} for option in options.values())
        assert len(request["tools"]) == 1
        assert "tool_choice" not in request

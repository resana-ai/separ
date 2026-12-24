"""Who the person is here, their export and the deletion of their data."""

from conftest import agent_auth, auth, reviewed_case, run_jobs, staff, verified_lawyer


async def test_me(client):
    data = (await client.get("/v1/me", headers=auth())).json()
    assert (data["name"], data["org_id"], data["is_lawyer"], data["is_staff"]) == ("Sara", "org_1", False, False)
    assert data["email"] == "sara@example.test"  # suggested as the reply address of a letter
    # another workspace of theirs may be chosen; a stranger's may not
    for asked, given in (("org_2", "org_2"), ("org_9", "org_1")):
        chosen = await client.get("/v1/me", headers=auth() | {"X-Resana-Org": asked})
        assert chosen.json()["org_id"] == given
    await verified_lawyer(client)
    assert (await client.get("/v1/me", headers=auth("usr_lawyer"))).json()["is_lawyer"]
    assert (await client.get("/v1/me", headers=staff("usr_staff1"))).json()["is_staff"]
    assert (await client.get("/v1/me", headers=agent_auth())).status_code == 403


async def test_export_and_delete(client, maker, core):
    case_id, _ = await reviewed_case(client, maker)
    export = await client.get("/v1/me/export", headers=auth())
    assert "attachment" in export.headers["content-disposition"]
    [case] = export.json()["cases"]
    assert case["id"] == case_id and case["reviews"][0]["flags"]
    assert (await client.delete("/v1/me/data", headers=agent_auth())).status_code == 403
    done = await client.delete("/v1/me/data", headers=auth())
    assert done.json()["deleted"]["cases"] == 1
    await run_jobs(maker)
    assert core.files == {}
    assert (await client.get("/v1/cases", headers=auth())).json() == {"items": [], "total": 0}
    assert (await client.get("/v1/me/export", headers=auth())).json()["cases"] == []
    # the person can start again, with the same monthly limit
    assert (await client.get("/v1/usage", headers=auth())).json()["reviews_per_month"]["used"] == 1
    assert (await client.post("/v1/cases", json={"title": "x"}, headers=auth())).status_code == 201

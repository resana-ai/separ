from conftest import STAFF_SCOPES as OPS
from conftest import FakeCore, staff
from httpx import AsyncClient


async def test_role_must_still_be_active_for_both_read_and_write(client: AsyncClient, core: FakeCore) -> None:
    headers = staff("usr_reviewer")
    read, write = "/v1/console/provisions", "/v1/console/rule-sets/import"
    assert (await client.get(read, headers=headers)).status_code == 200
    assert (await client.get("/v1/me", headers=headers)).json()["is_staff"]
    for change in (
        {"active": False},
        {"active": 1},
        {"sub": "usr_other"},
        {"scope": ""},
        {"scope": " ".join(scope + "-withdrawn" for scope in OPS.split())},
        {"scope": OPS.split()},
    ):
        core.staff_reply = {"active": True, "sub": "usr_reviewer", "scope": OPS} | change
        assert (await client.get(read, headers=headers)).status_code == 403
        assert not (await client.get("/v1/me", headers=headers)).json()["is_staff"]
        assert (await client.post(write, headers=headers)).status_code == 403
    for status in (307, 503):
        core.staff_reply = status
        assert (await client.get(read, headers=headers)).status_code == 503
        assert (await client.post(write, headers=headers)).status_code == 503

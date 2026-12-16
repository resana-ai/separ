"""Contract text, questions and salaries are encrypted with one key per person.

The person's key is itself wrapped by ``SEPAR_DATA_KEY``. Deleting the person's key makes everything
they stored unreadable, backups included.
"""

import json
from typing import Any

from cryptography.fernet import Fernet
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from separ_api.errors import Problem
from separ_api.models import UserKey
from separ_api.settings import get_settings


class Cipher:
    def __init__(self, key: bytes) -> None:
        self._fernet = Fernet(key)

    def seal(self, text: str) -> str:
        return self._fernet.encrypt(text.encode()).decode()

    def open(self, sealed: str) -> str:
        return self._fernet.decrypt(sealed.encode()).decode()

    def seal_json(self, value: Any) -> str:
        return self.seal(json.dumps(value, ensure_ascii=False))

    def open_json(self, sealed: str) -> Any:
        return json.loads(self.open(sealed))


def _master() -> Fernet:
    try:
        return Fernet(get_settings().SEPAR_DATA_KEY)
    except ValueError as exc:
        raise Problem(503, "encryption-unavailable", "Separ cannot store or read personal data right now") from exc


async def cipher_for(session: AsyncSession, user_id: str) -> Cipher:
    """The person's cipher, made on first use and kept for the session, so a list does not ask for it per row."""
    known: dict[str, Cipher] = session.info.setdefault("ciphers", {})
    if user_id in known:
        return known[user_id]
    master = _master()
    row = await session.get(UserKey, user_id)
    if row is None:
        wrapped = master.encrypt(Fernet.generate_key()).decode()
        await session.execute(insert(UserKey).values(user_id=user_id, wrapped_key=wrapped).on_conflict_do_nothing())
        row = await session.get_one(UserKey, user_id)
        return Cipher(master.decrypt(row.wrapped_key.encode()))  # not kept: a rollback would take this key away
    known[user_id] = Cipher(master.decrypt(row.wrapped_key.encode()))
    return known[user_id]


async def load_ciphers(session: AsyncSession, user_ids: set[str]) -> None:
    """The ciphers of several people in one query, before a list that opens something of each."""
    master, known = _master(), session.info.setdefault("ciphers", {})
    for row in await session.scalars(select(UserKey).where(UserKey.user_id.in_(user_ids))):
        known[row.user_id] = Cipher(master.decrypt(row.wrapped_key.encode()))

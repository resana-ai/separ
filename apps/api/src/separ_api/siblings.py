"""Other Resana products, found through Core's registry. Their public reads are used without a token and
without personal data. Only an offer the person sent here is read with their own token for that product.
"""

import logging
import time
from dataclasses import dataclass
from typing import Any

import httpx

from separ_api.core_client import CoreError, core_id, get_core_client
from separ_api.services.common import log

KEPT_SECONDS = 300

# httpx logs every address, and the address of a handover holds its secret id
logging.getLogger("httpx").setLevel(logging.WARNING)


@dataclass(frozen=True, slots=True)
class Sibling:
    web: str
    api: str


class Siblings:
    def __init__(self, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._http = httpx.AsyncClient(transport=transport, timeout=4, headers={"User-Agent": "separ-api"})
        self._known: dict[str, tuple[float, Sibling | None]] = {}

    async def find(self, product: str) -> Sibling | None:
        """``None`` when Core does not know the product, or cannot be asked now."""
        kept = self._known.get(product)
        if kept and time.monotonic() - kept[0] < KEPT_SECONDS:
            return kept[1]
        try:
            found = await get_core_client().call("GET", f"/products/{core_id('product', product)}")
        except CoreError as exc:
            if exc.status != 404:
                return None  # ask again next time
            found = {}
        web = str(found.get("public_url") or "").rstrip("/")
        # the registry names the MCP address, which the product's API serves
        api = str((found.get("mcp") or {}).get("url") or "").rstrip("/").removesuffix("/mcp")
        sibling = Sibling(web, api) if web and api else None
        self._known[product] = (time.monotonic(), sibling)
        return sibling

    async def read(
        self, product: str, path: str, *, token: str | None = None, **params: str
    ) -> tuple[int, dict[str, Any]]:
        """``token`` is the person's own, exchanged at Core for this product. ``(status, body)``; status 0 when the product is not there or does not answer."""
        sibling = await self.find(product)
        if sibling is None:
            return 0, {}
        try:
            response = await self._http.get(
                sibling.api + path, params=params, headers={"Authorization": f"Bearer {token}"} if token else {}
            )
            body = response.json()
        except (httpx.HTTPError, ValueError):
            log.warning("%s did not answer", product)
            return 0, {}
        return response.status_code, body if isinstance(body, dict) else {}


_siblings: Siblings | None = None


def get_siblings() -> Siblings:
    global _siblings
    if _siblings is None:
        _siblings = Siblings()
    return _siblings

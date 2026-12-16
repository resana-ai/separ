"""Load the shipped legal summaries as drafts: ``python -m separ_api.import_provisions``.

Never runs by itself. Nothing it loads is used until two reviewers approve it in the console.
"""

import asyncio

from separ_api.db import sessions
from separ_api.services.reference import import_provisions


async def main() -> None:
    async with sessions()() as session:
        print(f"{await import_provisions(session)} provisions added as drafts")


if __name__ == "__main__":
    asyncio.run(main())

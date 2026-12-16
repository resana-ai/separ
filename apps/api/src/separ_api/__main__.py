"""Serve the API: ``python -m separ_api``."""

import os

import uvicorn

from separ_api.settings import get_settings


def main() -> None:
    port = int(os.environ.get("PORT", "8000"))
    # the access log would hold the ids of people's cases
    uvicorn.run(
        "separ_api.main:create_app",
        factory=True,
        host=os.environ.get("HOST", "0.0.0.0"),
        port=port,
        access_log=get_settings().ENVIRONMENT != "production",
        server_header=False,
    )


if __name__ == "__main__":
    main()

"""Alembic from the installed package: ``python -m separ_api.migrate upgrade head``."""

import os
import sys
from pathlib import Path

from alembic.config import CommandLine, Config

from separ_api.settings import get_settings


def config(url: str | None = None) -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", str(Path(__file__).parent / "migrations"))
    cfg.set_main_option("path_separator", "os")
    cfg.set_main_option(
        "sqlalchemy.url", (url or os.environ.get("DATABASE_URL") or get_settings().DATABASE_URL).replace("%", "%%")
    )
    return cfg


def main() -> None:
    cli = CommandLine(prog="python -m separ_api.migrate")
    options = cli.parser.parse_args(sys.argv[1:] or ["upgrade", "head"])
    if not hasattr(options, "cmd"):
        cli.parser.error("name a command, such as: upgrade head")
    cli.run_cmd(config(), options)


if __name__ == "__main__":
    main()

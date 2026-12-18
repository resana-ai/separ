"""Ask the real model the questions of golden.jsonl: ``uv run python prompts/answer_with_citations/eval.py``.

It runs the code the API runs (``separ_api.services.questions``) through Resana Core, so it needs
``CORE_API_URL`` and ``CORE_CLIENT_SECRET``. Without them it says so and exits with 2: nothing was checked.
"""

import asyncio
import json
import os
import sys
from dataclasses import dataclass
from importlib import resources
from pathlib import Path

from separ_api.core_client import CoreError, get_core_client
from separ_api.domain.law import rank_provisions
from separ_api.services.questions import write_claims

GOLDEN_FILE = Path(__file__).parent / "golden.jsonl"


@dataclass(frozen=True)
class Provision:
    label: str
    content: str
    keywords: list[str]


def provisions() -> list[Provision]:
    raw = json.loads(resources.files("separ_api").joinpath("data/provisions.json").read_text(encoding="utf-8"))
    return [Provision(p["label"], p["content"], p["keywords"]) for p in raw]


async def passes(sample: dict, known: list[Provision]) -> bool:
    sources = {f"p{n}": p for n, p in enumerate(rank_provisions(sample["question"], known))}
    claims = await write_claims(sample["question"], sources) if sources else []
    text = " ".join(claim["text"] for claim in claims)
    cited = {label for claim in claims for label in claim["citations"]}
    if not sample["expected_citations"]:
        return not claims
    return set(sample["expected_citations"]) <= cited and all(
        any(word in text for word in options) for options in sample["expected_words"]
    )


async def main() -> None:
    if not os.environ.get("CORE_API_URL") or not os.environ.get("CORE_CLIENT_SECRET"):
        print("Not run: set CORE_API_URL and CORE_CLIENT_SECRET to reach the model through Core")
        sys.exit(2)
    samples = [json.loads(line) for line in GOLDEN_FILE.read_text(encoding="utf-8").splitlines() if line.strip()]
    known, failed = provisions(), []
    try:
        for sample in samples:
            try:
                if not await passes(sample, known):
                    failed.append(sample["id"])
            except CoreError as exc:
                failed.append(f"{sample['id']} ({exc.status} {exc.code})")
    finally:
        await get_core_client().aclose()
    print(f"{len(samples) - len(failed)}/{len(samples)} samples passed" + (f"; failed: {failed}" if failed else ""))
    sys.exit(bool(failed))


if __name__ == "__main__":
    asyncio.run(main())

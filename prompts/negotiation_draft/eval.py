"""Check the negotiation templates against golden.jsonl: ``uv run python prompts/negotiation_draft/eval.py``.

The message is built from fixed sentences (``separ_api.domain.negotiation``); no model writes it.
"""

import json
import sys
from dataclasses import dataclass
from pathlib import Path

from separ_api.domain.negotiation import negotiation_text

GOLDEN_FILE = Path(__file__).parent / "golden.jsonl"


@dataclass(frozen=True)
class Point:
    title: str
    citation: str
    recommendation: str = ""


def main() -> None:
    samples = [json.loads(line) for line in GOLDEN_FILE.read_text(encoding="utf-8").splitlines() if line.strip()]
    failed = []
    for sample in samples:
        text = negotiation_text([Point(**f) for f in sample["flags"]], [Point(**m) for m in sample["missing_items"]])
        if not all(phrase in text for phrase in sample["expected_phrases"]):
            failed.append(sample["id"])
    print(f"{len(samples) - len(failed)}/{len(samples)} samples passed" + (f"; failed: {failed}" if failed else ""))
    sys.exit(bool(failed))


if __name__ == "__main__":
    main()

"""Check the contract rules against golden.jsonl: ``uv run python prompts/classify_clause/eval.py``.

Clauses are classified by fixed rules (``separ_api.domain.rules``); no model does it.
"""

import json
import sys
from pathlib import Path

from separ_api.domain.rules import analyze

GOLDEN_FILE = Path(__file__).parent / "golden.jsonl"


def main() -> None:
    samples = [json.loads(line) for line in GOLDEN_FILE.read_text(encoding="utf-8").splitlines() if line.strip()]
    failed = []
    for sample in samples:
        found = {(r.category, r.severity, r.citation) for r, _ in analyze(sample["clause_text"]).flags}
        wanted = {(e["category"], e["severity"], e["citation"]) for e in sample["expected"]}
        if found != wanted:
            failed.append(sample["id"])
    print(f"{len(samples) - len(failed)}/{len(samples)} samples passed" + (f"; failed: {failed}" if failed else ""))
    sys.exit(bool(failed))


if __name__ == "__main__":
    main()

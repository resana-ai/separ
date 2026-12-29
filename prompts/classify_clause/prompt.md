# classify_clause

No model reads the contract. Clauses are checked by the fixed rules in
`apps/api/src/separ_api/domain/rules.py` (pack `rp-2026-12`), so the words of a contract cannot add a rule, a
citation or a severity.

Severities: `conflict`, `high_risk`, `ambiguous`, `info`. A clause no rule matches gets no flag.

`golden.jsonl` lists clauses with every flag they must raise, including clauses that must raise none.
Check them with `uv run python prompts/classify_clause/eval.py`.

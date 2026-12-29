# answer_with_citations

The one place a model writes for Separ. The prompt is `_SYSTEM` in
`apps/api/src/separ_api/services/questions.py`; it goes to Resana Core's `/ai/chat/completions`, which chooses the
model, temperature 0, 900 tokens, JSON.

The model sees only provisions two reviewers signed off that match the question's keywords. Each sentence must name
the ids it rests on. A sentence without one, or with an id that was not listed, is dropped; if none is left, the
person is told there is no answer. Every number, period, amount, percentage and article number must stand, with its
unit, in a provision the sentence names or in the question (`domain/figures.py`). If one does not, the model is asked
once more; if it is still wrong, the approved text itself is shown in that sentence's place. If the model cannot be reached or answers in another form, the API returns 503 and
the question does not count.

`uv run python prompts/answer_with_citations/eval.py` asks the real model the questions in `golden.jsonl`. It needs
`CORE_API_URL` and `CORE_CLIENT_SECRET`, and exits with 2 when they are missing.

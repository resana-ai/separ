.PHONY: dev test e2e lint evals reference
dev:       ## run the full stack locally
	docker compose up --build --watch
lint:      ## lint and type-check everything
	uv run ruff check . && uv run ruff format --check . && uv run mypy
	pnpm -r lint && pnpm -r typecheck
test:      ## unit + integration tests
	uv run pytest --cov
	pnpm -r test
e2e:       ## browser journey against a running stack, see docs/rules/build-and-run-guide.md
	pnpm --filter ./apps/web e2e
evals:     ## prompt checks; the last one asks a model through Core and needs its settings
	uv run python prompts/classify_clause/eval.py
	uv run python prompts/negotiation_draft/eval.py
	uv run python prompts/answer_with_citations/eval.py
reference: ## OpenAPI file, reference catalog and the web app's API types
	uv run python scripts/build_reference.py
	pnpm --filter ./apps/web api:types

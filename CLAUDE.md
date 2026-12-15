# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## State of the repo

Pre-implementation scaffold ("Timber Studio", an agentic AI platform for designing wooden furniture). There are no commits yet. The only code is a placeholder `main.py`, `pyproject.toml` has no dependencies, and there is no `src/`, `tests/` or `scripts/`. `README.md` is empty.

The real specification is in `docs/final-plan.md` (written in Polish, ~50 KB). `docs/plan.md` is an earlier brainstorm. Both are gitignored, so they exist only locally. Read `final-plan.md` before designing anything. It treats its own architecture as preferences, not fixed decisions, and asks for the simplest vertical slice first (§24-25, §28).

## UI reference

Before building any UI, read `docs/design/v2-ui-reference.md` (current layout: chat + live 3D model, details hidden on demand) and `design-system/MASTER.md` (tokens). Screen mockups: `docs/design/mockups-v2/` and the canvas linked in the reference. `docs/design/ux-spec.md` §4-5 are superseded by v2.

## Commands

Python 3.11 (`.python-version`), managed with `uv`.

- Run: `uv run python main.py`
- Pre-commit hooks: `uv run pre-commit run --all-files` (or `pre-commit install`)

`.pre-commit-config.yaml` was copied from another project and expects things that do not exist yet. Hooks will fail until these are created or the config is trimmed:
- `src/` (pyrefly type check, `pytest --cov=src`)
- `tests/`, with pytest markers `e2e`, `e2e_gcp`, `integration`, `slow`, `benchmark_cloud_run`, `experiment`, `spec_requirement`
- `scripts/check_yaml.py`, `scripts/check_requirement_coverage.py`, `scripts/check_openai_model_aliases.py`
- `uv.lock`
- OpenSpec (`openspec/`)

The `web-tests` hook runs `pnpm --dir web test` (vitest) when files under `web/` or `openspec/` change.

Once code exists, the hook pipeline is ruff (`--no-fix` lint, format check), pyrefly, a pytest run with `--cov-fail-under=30` (excluding e2e/integration/slow markers), and `uv lock --check`. A single test: `uv run pytest tests/path/test_x.py::test_name`.

## Intended architecture (from `docs/final-plan.md`)

Planned stack: Python/FastAPI/Pydantic backend, LangGraph agent runtime, CadQuery/Open Cascade for CAD (CadQuery vs build123d is an open question), React + Three.js frontend, SSE streaming, SQLite locally and Postgres in production, Docker, and Cloud Run. Start as a modular monolith and don't add dependencies before they're needed.

Principles that shape every design decision:
- **The agent decides, deterministic engines compute.** The LLM never does geometry, physics or optimization by hand when a tool exists. A single Lead Design Agent comes first. Specialist subagents come later and work only on snapshots, never mutating the main model.
- **Hybrid project representation.** A Pydantic/JSON semantic model holds intent, requirements, references, parts, joints and materials, with stable entity IDs. Executable CAD code is a second layer. There is no custom CAD DSL.
- **Independent verification gate.** Task completion goes through a gate that doesn't depend on the LLM and returns Pass, Repair or Inconclusive. The harness enforces cost, token and iteration limits, timeouts, permissions, schema validation and part locks. It also invalidates stale analyses.
- **Project state is separate from conversation state.** Project revisions, agent checkpoints and the event store must stay synchronized, to support time travel and branching.
- **Untrusted input.** Agent-generated code runs in a sandbox. Fetched URLs and reference content need SSRF protection, prompt-injection handling and size limits.
- **References are persistent project entities** (Reference Board), not message attachments. Facts extracted from a source are stored separately from model interpretation.

## Other local files

- `.ai/cezar/` holds local agent-tooling state, with `launch-key` and `runs/`. Never commit it.
- `.gitignore` is also copied from another project and has entries for Label Studio and `annotations/` that don't apply here. It ignores `.claude/*` except `settings.json`, and `docs/specs/`, `docs/superpowers/`, `docs/plan.md` and `docs/final-plan.md`.

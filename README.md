# Timber Studio

Agentic AI platform for designing wooden furniture. Run backend and frontend together with `scripts/dev.sh`
(http://127.0.0.1:5173), or the backend alone with `uv run uvicorn src.app:create_default_app --factory`.

## Configuration

Settings come from environment variables or a `.env` file in the project root (loaded with python-dotenv at backend
startup). Precedence: **real environment > `.env` > defaults**. Empty values count as unset. Quickstart:

```
cp .env.example .env     # then edit it
# e.g. OPENAI_API_KEY=... (the provider is picked from the keys present)
scripts/dev.sh
```

| Variable | Default | Meaning |
|---|---|---|
| `TIMBER_PROVIDER` | from the keys | `openai` if `OPENAI_API_KEY` is set, else `anthropic` if `ANTHROPIC_API_KEY` is set, else `openai` without a key (the UI asks for one). `scripted` is an explicit offline **demo** with a fake agent trace, never the default |
| `ANTHROPIC_API_KEY` / `OPENAI_API_KEY` | unset | key for the chosen provider; without it the app starts and a run fails with `ProviderUnavailable` |
| `TIMBER_MODEL` | per provider | chat model; default `claude-sonnet-5-5` (Anthropic), `gpt-4.1-mini` (OpenAI) |
| `TIMBER_REASONING_EFFORT` | unset | OpenAI only; set `none` for reasoning models such as `gpt-6-luna` (they reject function tools otherwise) |
| `TIMBER_DB` | `data/timber.db` | SQLite file |
| `TIMBER_MAX_ITERATIONS` | `8` | model turns per run |
| `TIMBER_MAX_TOOL_CALLS` | `20` | tool calls per run |
| `TIMBER_VERIFY` | `on` | `on`/`off`: verification gate after design changes |
| `TIMBER_WARMUP` | `on` | `on`/`off`: import CadQuery in the background at startup |
| `TIMBER_LIVE_AGENT` | `on` | `off` turns the live agent off (runs return 403; for replay-only demos) |
| `TIMBER_BYOK` | `on` | `off` refuses keys sent through Settings (the key is managed by the server) |
| `TIMBER_CUSTOM_CODE` | `off` | capability flag for agent-written code (nothing uses it yet) |
| `TIMBER_ENV_FILE` | `./.env` | read this dotenv file instead (real environment only) |

An invalid value stops startup with an error naming the variable (never its value). Key values are never logged or
returned by the API.

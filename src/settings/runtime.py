"""Operations on the live Settings object: views, patches, key handling, persistence, run guard."""

from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field, StringConstraints

from src.api.runs import Settings
from src.settings import catalog
from src.store.settings import SettingsStore

PROVIDERS = ("anthropic", "openai")
CEILINGS = {
    "max_iterations": 64,
    "max_tool_calls": 200,
    "max_context_turns": 64,
    "max_context_tokens": 1_000_000,
}
KEY_PREFIX = {"anthropic": "sk-ant-", "openai": "sk-"}
PERSISTED = (
    "provider",
    "model",
    "max_iterations",
    "max_tool_calls",
    "max_context_turns",
    "max_context_tokens",
    "autonomy",
    "detail_level",
)

KeySource = Literal["none", "environment", "memory"]


class SettingsPatch(BaseModel):
    model_config = {"extra": "forbid"}

    provider: Literal["anthropic", "openai"] | None = None
    model: (
        Annotated[
            str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
        ]
        | None
    ) = None
    max_iterations: int | None = Field(
        default=None, ge=1, le=CEILINGS["max_iterations"]
    )
    max_tool_calls: int | None = Field(
        default=None, ge=1, le=CEILINGS["max_tool_calls"]
    )
    max_context_turns: int | None = Field(
        default=None, ge=1, le=CEILINGS["max_context_turns"]
    )
    max_context_tokens: int | None = Field(
        default=None, ge=1000, le=CEILINGS["max_context_tokens"]
    )
    autonomy: Literal["agentic", "ask"] | None = None
    detail_level: Literal["basic", "advanced", "developer"] | None = None


def key_source(s: Settings, provider: str) -> KeySource:
    if provider in s.memory_keys:
        return "memory"
    return "environment" if provider in s.env_keys else "none"


def current_key(s: Settings, provider: str | None = None) -> str | None:
    p = provider or s.provider
    return s.memory_keys.get(p) or s.env_keys.get(p)


def has_key(s: Settings) -> bool:
    return s.provider == "scripted" or current_key(s) is not None


def validate_key(provider: str, key: str) -> str | None:
    """A field-level message, or None when the key looks acceptable (the real check is the connection test)."""
    if not key.strip():
        return "api_key: the key is empty"
    if len(key) > 256 or any(ch.isspace() for ch in key):
        return "api_key: the key must be one token of at most 256 characters"
    prefix = KEY_PREFIX[provider]
    if not key.startswith(prefix):
        return f"api_key: must start with {prefix}"
    return None


def settings_view(s: Settings) -> dict[str, Any]:
    return {
        "provider": s.provider,
        "model": s.model,
        "max_iterations": s.max_iterations,
        "max_tool_calls": s.max_tool_calls,
        "max_context_turns": s.max_context_turns,
        "max_context_tokens": s.max_context_tokens,
        "autonomy": s.autonomy,
        "detail_level": s.detail_level,
        "keys": {p: key_source(s, p) for p in PROVIDERS},
        "key_status": s.key_state.get(s.provider, "unverified"),
        "ceilings": CEILINGS,
    }


def config_payload(s: Settings) -> dict[str, Any]:
    source = key_source(s, s.provider) if s.provider != "scripted" else "none"
    return {
        "provider": s.provider,
        "has_key": has_key(s),
        "model": s.model,
        "key_storage": None if source == "none" else source,
        "autonomy": s.autonomy,
        "limits": {
            "max_iterations": s.max_iterations,
            "max_tool_calls": s.max_tool_calls,
        },
        "capabilities": {
            "live_agent": s.live_agent,
            "byok": s.byok,
            "custom_code": s.custom_code,
        },
    }


def apply_patch(s: Settings, patch: SettingsPatch) -> None:
    values = patch.model_dump(exclude_none=True)
    if (
        "provider" in values
        and values["provider"] != s.provider
        and "model" not in values
    ):
        values["model"] = catalog.DEFAULT_MODELS[values["provider"]]
    for name, value in values.items():
        setattr(s, name, value)


def persist(store: SettingsStore, s: Settings) -> None:
    store.save({name: getattr(s, name) for name in PERSISTED})


def restore(store: SettingsStore, s: Settings) -> None:
    saved = store.load()
    if saved:  # persisted choices win over environment defaults, but only valid ones
        try:
            apply_patch(
                s, SettingsPatch(**{k: v for k, v in saved.items() if k in PERSISTED})
            )
        except ValueError:
            pass


def set_key(s: Settings, provider: str, key: str) -> None:
    s.memory_keys[provider] = key
    s.key_state.pop(provider, None)


def delete_key(s: Settings, provider: str) -> None:
    s.memory_keys.pop(provider, None)
    s.key_state.pop(provider, None)


def run_blocker(s: Settings) -> tuple[int, str] | None:
    """Why a new run may not start (status, user-visible reason), or None."""
    if not s.live_agent:
        return (
            403,
            "This deployment replays recorded runs only; the live agent is turned off.",
        )
    if s.provider != "scripted" and s.key_state.get(s.provider) == "invalid":
        return (
            422,
            "The API key was rejected by the provider. Open Settings and enter a valid key.",
        )
    return None


def raise_budget(s: Settings) -> bool:
    """Double both limits up to the ceilings; False when already at them."""
    new_iter = min(s.max_iterations * 2, CEILINGS["max_iterations"])
    new_calls = min(s.max_tool_calls * 2, CEILINGS["max_tool_calls"])
    changed = (new_iter, new_calls) != (s.max_iterations, s.max_tool_calls)
    s.max_iterations, s.max_tool_calls = new_iter, new_calls
    return changed

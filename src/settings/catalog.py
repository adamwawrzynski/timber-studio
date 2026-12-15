"""Static model catalog: capability notes and a rough cost per agent iteration (an estimate, not a quote)."""

from dataclasses import dataclass

# approx_usd_per_iteration assumes ~8k input and ~1k output tokens per provider turn at approximate list prices;
# prices change, so the UI always labels the figure "estimate".


@dataclass(frozen=True)
class ModelInfo:
    id: str
    label: str
    vision: bool
    tool_calling: bool
    approx_usd_per_iteration: float


CATALOG: dict[str, list[ModelInfo]] = {
    "anthropic": [
        ModelInfo("claude-sonnet-5-5", "Claude Sonnet 5.5", True, True, 0.04),
        ModelInfo("claude-opus-5-5", "Claude Opus 5.5", True, True, 0.2),
        ModelInfo("claude-haiku-5-5", "Claude Haiku 5.5", True, True, 0.013),
    ],
    "openai": [
        ModelInfo("gpt-4.1-mini", "GPT-4.1 mini", True, True, 0.005),
        ModelInfo("gpt-4.1", "GPT-4.1", True, True, 0.024),
    ],
}
DEFAULT_MODELS = {"anthropic": "claude-sonnet-5-5", "openai": "gpt-4.1-mini"}


def find(provider: str, model: str) -> ModelInfo | None:
    return next((m for m in CATALOG.get(provider, []) if m.id == model), None)

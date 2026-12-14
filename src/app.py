"""Default composition: env settings -> FastAPI app with the agent loop wired in.

Run: `uv run uvicorn src.app:create_default_app --factory`
"""

import os
from collections.abc import Callable
from pathlib import Path
from typing import Literal, cast

from fastapi import FastAPI

from src.agent.builtin_tools import default_tools
from src.agent.providers.anthropic import DEFAULT_MODEL, AnthropicProvider
from src.agent.providers.base import LLMProvider
from src.agent.providers.scripted import ScriptedProvider
from src.agent.runner import make_runner
from src.api.app import create_app
from src.api.runs import Settings


def create_default_app() -> FastAPI:
    provider = os.environ.get("TIMBER_PROVIDER", "scripted")
    if provider not in ("scripted", "anthropic"):
        raise ValueError(
            f"TIMBER_PROVIDER must be 'scripted' or 'anthropic', got {provider!r}"
        )
    api_key = os.environ.get("ANTHROPIC_API_KEY") or None
    model = os.environ.get(
        "TIMBER_MODEL", DEFAULT_MODEL if provider == "anthropic" else "scripted"
    )
    db_path = os.environ.get("TIMBER_DB", "data/timber.db")
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    factory: Callable[[], LLMProvider]
    if provider == "anthropic":
        # Built per run: a missing key fails the run (ProviderUnavailable), never app startup.
        def factory() -> LLMProvider:
            return AnthropicProvider(api_key=api_key, model=model)
    else:
        factory = ScriptedProvider.plant_stand

    return create_app(
        db_path=db_path,
        settings=Settings(
            provider=cast(Literal["scripted", "anthropic"], provider),
            model=model,
            api_key=api_key,
        ),
        runner=make_runner(factory, default_tools()),
    )

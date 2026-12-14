"""Default composition: env settings -> FastAPI app with the agent loop wired in.

Run: `uv run uvicorn src.app:create_default_app --factory`
"""

import contextlib
import os
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Literal, cast

from fastapi import FastAPI

from src.agent.builtin_tools import default_tools
from src.agent.providers.anthropic import DEFAULT_MODEL, AnthropicProvider
from src.agent.providers.base import LLMProvider
from src.agent.providers.openai import DEFAULT_MODEL as OPENAI_DEFAULT_MODEL
from src.agent.providers.openai import OpenAIProvider
from src.agent.providers.scripted import ScriptedProvider
from src.agent.runner import make_runner
from src.api.app import create_app
from src.api.runs import Settings
from src.geometry.cadquery_kernel import CadQueryKernel
from src.verify.gate import VerificationGate
from src.verify.models import VerifyConfig
from src.verify.tool import verify_design_tool


def create_default_app() -> FastAPI:
    provider = os.environ.get("TIMBER_PROVIDER", "scripted")
    if provider not in ("scripted", "anthropic", "openai"):
        raise ValueError(
            f"TIMBER_PROVIDER must be 'scripted', 'anthropic' or 'openai', got {provider!r}"
        )
    key_var, default_model = {
        "anthropic": ("ANTHROPIC_API_KEY", DEFAULT_MODEL),
        "openai": ("OPENAI_API_KEY", OPENAI_DEFAULT_MODEL),
    }.get(provider, ("ANTHROPIC_API_KEY", "scripted"))
    api_key = os.environ.get(key_var) or None
    model = os.environ.get("TIMBER_MODEL", default_model)
    db_path = os.environ.get("TIMBER_DB", "data/timber.db")
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    factory: Callable[[], LLMProvider]
    if provider in ("anthropic", "openai"):
        # Built per run: a missing key fails the run (ProviderUnavailable), never app startup.
        provider_cls = AnthropicProvider if provider == "anthropic" else OpenAIProvider

        def factory() -> LLMProvider:
            return provider_cls(api_key=api_key, model=model)
    else:
        factory = ScriptedProvider.plant_stand

    kernel = CadQueryKernel()
    config = VerifyConfig()
    gate = (
        None
        if os.environ.get("TIMBER_VERIFY") == "off"
        else VerificationGate(kernel, config)
    )
    if os.environ.get("TIMBER_WARMUP") != "off":
        # The first cadquery import takes seconds; pay it off the request path. Failure is the gate's INCONCLUSIVE.
        threading.Thread(target=_warm_up, args=(kernel,), daemon=True).start()

    return create_app(
        db_path=db_path,
        settings=Settings(
            provider=cast(Literal["scripted", "anthropic", "openai"], provider),
            model=model,
            api_key=api_key,
        ),
        runner=make_runner(
            factory, [*default_tools(), verify_design_tool(kernel, config)], gate=gate
        ),
        kernel=kernel,
    )


def _warm_up(kernel: CadQueryKernel) -> None:
    with contextlib.suppress(
        Exception
    ):  # best effort: a missing kernel shows up as INCONCLUSIVE
        kernel.build([])

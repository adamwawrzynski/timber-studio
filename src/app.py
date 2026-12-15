"""Default composition: env settings -> FastAPI app with the agent loop wired in.

Run: `uv run uvicorn src.app:create_default_app --factory`
"""

import contextlib
import dataclasses
import logging
import os
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Literal, cast

from dotenv import load_dotenv
from fastapi import FastAPI

from src.agent.builtin_tools import default_tools
from src.agent.furniture_tools import furniture_tools
from src.agent.prompts import SYSTEM_PROMPT
from src.agent.providers.anthropic import DEFAULT_MODEL, AnthropicProvider
from src.agent.providers.base import LLMProvider
from src.agent.providers.openai import DEFAULT_MODEL as OPENAI_DEFAULT_MODEL
from src.agent.providers.openai import OpenAIProvider
from src.agent.providers.scripted import ScriptedProvider
from src.agent.questions import QuestionBroker, ask_user_tool
from src.agent.runner import make_runner
from src.agent.types import Budget
from src.api.app import create_app
from src.api.runs import Settings
from src.geometry.cadquery_kernel import CadQueryKernel
from src.verify.gate import VerificationGate
from src.verify.models import VerifyConfig
from src.verify.tool import verify_design_tool


def _env(name: str) -> str | None:
    return os.environ.get(name) or None  # empty counts as unset


def _switch(name: str) -> bool:
    value = (_env(name) or "on").lower()
    if value not in ("on", "off"):
        raise ValueError(f"{name} must be 'on' or 'off'")  # never echo the value
    return value == "on"


def _budget() -> Budget:
    limits: dict[str, int] = {}
    for field in dataclasses.fields(Budget):
        name = f"TIMBER_{field.name.upper()}"
        raw = _env(name)
        if raw is None:
            continue
        try:
            value = int(raw)
        except ValueError:
            value = 0
        if value <= 0:
            raise ValueError(f"{name} must be a positive integer")
        limits[field.name] = value
    return Budget(**limits)


def create_default_app() -> FastAPI:
    # Real environment variables win over the file; a missing file is fine.
    load_dotenv(_env("TIMBER_ENV_FILE") or Path.cwd() / ".env", override=False)
    logging.basicConfig(
        level=(_env("TIMBER_LOG_LEVEL") or "INFO").upper(),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    # Never the scripted demo by default: a keyless start must show the no-key state, not a fake agent run.
    provider = _env("TIMBER_PROVIDER") or (
        "anthropic"
        if _env("ANTHROPIC_API_KEY") and not _env("OPENAI_API_KEY")
        else "openai"
    )
    if provider not in ("scripted", "anthropic", "openai"):
        raise ValueError(
            f"TIMBER_PROVIDER must be 'scripted', 'anthropic' or 'openai', got {provider!r}"
        )
    key_var, default_model = {
        "anthropic": ("ANTHROPIC_API_KEY", DEFAULT_MODEL),
        "openai": ("OPENAI_API_KEY", OPENAI_DEFAULT_MODEL),
    }.get(provider, ("ANTHROPIC_API_KEY", "scripted"))
    api_key = _env(key_var)
    model = _env("TIMBER_MODEL") or default_model
    db_path = _env("TIMBER_DB") or "data/timber.db"
    budget = _budget()
    verify, warmup = _switch("TIMBER_VERIFY"), _switch("TIMBER_WARMUP")
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    factory: Callable[[], LLMProvider]
    if provider in ("anthropic", "openai"):
        # Built per run: a missing key fails the run (ProviderUnavailable), never app startup.
        provider_cls = AnthropicProvider if provider == "anthropic" else OpenAIProvider

        def factory() -> LLMProvider:
            return provider_cls(api_key=api_key, model=model, system=SYSTEM_PROMPT)
    else:
        factory = ScriptedProvider.plant_stand

    kernel = CadQueryKernel()
    config = VerifyConfig()
    gate = VerificationGate(kernel, config) if verify else None
    if warmup:
        # The first cadquery import takes seconds; pay it off the request path. Failure is the gate's INCONCLUSIVE.
        threading.Thread(target=_warm_up, args=(kernel,), daemon=True).start()

    questions = QuestionBroker()
    return create_app(
        db_path=db_path,
        settings=Settings(
            provider=cast(Literal["scripted", "anthropic", "openai"], provider),
            model=model,
            api_key=api_key,
        ),
        runner=make_runner(
            factory,
            [
                *default_tools(),
                *furniture_tools(),
                ask_user_tool(questions),
                verify_design_tool(kernel, config),
            ],
            budget=budget,
            gate=gate,
        ),
        kernel=kernel,
        questions=questions,
    )


def _warm_up(kernel: CadQueryKernel) -> None:
    with contextlib.suppress(
        Exception
    ):  # best effort: a missing kernel shows up as INCONCLUSIVE
        kernel.build([])

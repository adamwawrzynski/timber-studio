"""Default composition: env settings -> FastAPI app with the agent loop wired in.

Run: `uv run uvicorn src.app:create_default_app --factory`
"""

import contextlib
import dataclasses
import logging
import os
import threading
from pathlib import Path
from typing import Literal, cast

from dotenv import load_dotenv
from fastapi import FastAPI

from src.agent.builtin_tools import default_tools
from src.agent.furniture_tools import furniture_tools
from src.agent.plan_tools import PlanFlow
from src.agent.preference_brief import build_brief
from src.agent.preference_learning import learn_preferences
from src.agent.preference_llm import (
    EXTRACTION_PROMPT,
    LLMPreferenceExtractor,
    extraction_model,
)
from src.agent.preference_tools import preference_tools
from src.agent.prompts import SYSTEM_PROMPT
from src.agent.providers.anthropic import DEFAULT_MODEL, AnthropicProvider
from src.agent.providers.base import LLMProvider
from src.agent.providers.openai import DEFAULT_MODEL as OPENAI_DEFAULT_MODEL
from src.agent.providers.openai import OpenAIProvider
from src.agent.providers.scripted import ScriptedProvider
from src.agent.questions import QuestionBroker, ask_user_tool
from src.agent.readiness import ReadinessFlow
from src.agent.reference_tools import reference_tools
from src.agent.requirement_tools import requirement_tools
from src.agent.runner import make_runner
from src.agent.types import Budget
from src.api.app import create_app
from src.api.runs import Settings
from src.geometry.cadquery_kernel import CadQueryKernel
from src.settings import catalog
from src.settings.autonomy import guard_tools
from src.settings.runtime import current_key, restore
from src.store.sqlite import Store
from src.verify.gate import VerificationGate
from src.verify.models import VerifyConfig
from src.verify.tool import verify_design_tool


def _env(name: str) -> str | None:
    return os.environ.get(name) or None  # empty counts as unset


def _switch(name: str, default: str = "on") -> bool:
    value = (_env(name) or default).lower()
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
    learning = _switch("TIMBER_PREFERENCE_LEARNING")
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    store = Store(db_path)
    settings = Settings(
        provider=cast(Literal["scripted", "anthropic", "openai"], provider),
        model=model,
        api_key=api_key,
        max_iterations=budget.max_iterations,
        max_tool_calls=budget.max_tool_calls,
        max_context_turns=budget.max_context_turns,
        max_context_tokens=budget.max_context_tokens,
        live_agent=_switch("TIMBER_LIVE_AGENT"),
        byok=_switch("TIMBER_BYOK"),
        custom_code=_switch("TIMBER_CUSTOM_CODE", default="off"),
    )
    for name, var in (("anthropic", "ANTHROPIC_API_KEY"), ("openai", "OPENAI_API_KEY")):
        if _env(var):
            settings.env_keys.setdefault(name, _env(var) or "")
    restore(
        store.app_settings, settings
    )  # the user's saved (non-secret) choices win over env defaults

    def factory() -> LLMProvider:
        # Built per run from the live settings: a missing key fails the run (ProviderUnavailable), never app startup.
        if settings.provider == "scripted":
            return ScriptedProvider.plant_stand(planned=True)
        provider_cls = (
            AnthropicProvider if settings.provider == "anthropic" else OpenAIProvider
        )
        info = catalog.find(settings.provider, settings.model)
        return provider_cls(
            api_key=current_key(settings),
            model=settings.model,
            system=SYSTEM_PROMPT,
            vision=bool(info and info.vision),
            image_resolver=store.references.image_by_token,
        )

    kernel = CadQueryKernel()
    config = VerifyConfig()
    gate = VerificationGate(kernel, config) if verify else None
    if warmup:
        # The first cadquery import takes seconds; pay it off the request path. Failure is the gate's INCONCLUSIVE.
        threading.Thread(target=_warm_up, args=(kernel,), daemon=True).start()

    def extraction_provider() -> LLMProvider:
        provider_cls = (
            AnthropicProvider if settings.provider == "anthropic" else OpenAIProvider
        )
        return provider_cls(
            api_key=current_key(settings),
            model=extraction_model(
                settings.provider, settings.model, _env("TIMBER_PREFERENCE_MODEL")
            ),
            system=EXTRACTION_PROMPT,
        )

    extractor = LLMPreferenceExtractor(extraction_provider) if learning else None

    async def learn(project_id: str) -> None:
        if extractor is not None and settings.provider != "scripted":
            await learn_preferences(store, extractor, project_id)

    questions = QuestionBroker()
    plan = PlanFlow(store)
    readiness = ReadinessFlow(questions)
    tools = readiness.guard(
        plan.guard(
            guard_tools(
                [
                    *default_tools(),
                    *furniture_tools(),
                    *plan.tools(),
                    *readiness.tools(),
                    ask_user_tool(questions),
                    verify_design_tool(kernel, config),
                    *requirement_tools(store),
                    *reference_tools(store),
                    *preference_tools(store),
                ],
                store,
                settings,
            )
        )
    )
    app = create_app(
        db_path=db_path,
        settings=settings,
        runner=make_runner(
            factory,
            tools,
            budget=lambda: Budget(
                settings.max_iterations,
                settings.max_tool_calls,
                settings.max_context_turns,
                settings.max_context_tokens,
            ),
            gate=gate,
            plan_check=plan.open_steps,
            brief=lambda: build_brief(store),
            learn=learn if extractor else None,
        ),
        kernel=kernel,
        store=store,
        questions=questions,
    )
    app.state.provider_builder = lambda _settings: factory()
    app.state.preference_extractor = extractor
    return app


def _warm_up(kernel: CadQueryKernel) -> None:
    with contextlib.suppress(
        Exception
    ):  # best effort: a missing kernel shows up as INCONCLUSIVE
        kernel.build([])

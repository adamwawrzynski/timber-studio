"""Settings, BYOK keys, connection test, model catalog, budget raise and approvals (SETTINGS-001..006)."""

import asyncio
from dataclasses import asdict
from typing import Any

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel

from src.agent.providers.base import ProviderUnavailable
from src.agent.types import ChatMessage
from src.api.runs import Settings
from src.settings import catalog, redact
from src.settings.runtime import (
    PROVIDERS,
    SettingsPatch,
    apply_patch,
    current_key,
    delete_key,
    persist,
    raise_budget,
    set_key,
    settings_view,
    validate_key,
)
from src.store.sqlite import Store

TEST_TIMEOUT_S = 20.0


class KeyBody(BaseModel):
    api_key: str


def _reason(exc: Exception) -> str:
    """Map a provider failure to a fixed reason; the exception text is never used (it may echo a key)."""
    name, status = type(exc).__name__, getattr(exc, "status_code", None)
    if status in (401, 403) or "Authentication" in name or "PermissionDenied" in name:
        return "invalid_key"
    if status == 404 or "NotFound" in name:
        return "model_not_found"
    if isinstance(exc, ProviderUnavailable):
        return "unavailable"
    if (
        "Connection" in name
        or "Timeout" in name
        or isinstance(exc, (OSError, TimeoutError))
    ):
        return "unreachable"
    return "unavailable"


def make_settings_router() -> APIRouter:
    router = APIRouter()

    def settings_of(request: Request) -> Settings:
        return request.app.state.settings

    def store_of(request: Request) -> Store:
        return request.app.state.store

    @router.get("/settings")
    async def get_settings(request: Request) -> dict[str, Any]:
        return settings_view(settings_of(request))

    @router.patch("/settings")
    async def patch_settings(patch: SettingsPatch, request: Request) -> dict[str, Any]:
        s = settings_of(request)
        apply_patch(s, patch)
        persist(store_of(request).app_settings, s)
        return settings_view(s)

    @router.put("/settings/keys/{provider}", status_code=204)
    async def put_key(provider: str, body: KeyBody, request: Request) -> Response:
        s = settings_of(request)
        if provider not in PROVIDERS:
            raise HTTPException(404, f"unknown provider {provider}")
        if not s.byok:
            raise HTTPException(
                403, "This deployment manages the API key on the server."
            )
        problem = validate_key(provider, body.api_key)
        if problem:
            raise HTTPException(422, problem)
        old = s.memory_keys.get(provider)
        if old:
            redact.forget(old)
        redact.register(body.api_key)
        set_key(s, provider, body.api_key)
        return Response(status_code=204)

    @router.delete("/settings/keys/{provider}", status_code=204)
    async def remove_key(provider: str, request: Request) -> Response:
        s = settings_of(request)
        if provider not in PROVIDERS:
            raise HTTPException(404, f"unknown provider {provider}")
        old = s.memory_keys.get(provider)
        if old:
            redact.forget(old)
        delete_key(s, provider)
        return Response(status_code=204)

    @router.post("/settings/test")
    async def test_connection(request: Request) -> dict[str, Any]:
        s = settings_of(request)
        if s.provider != "scripted" and current_key(s) is None:
            return {"ok": False, "reason": "no_key"}
        try:
            provider = request.app.state.provider_builder(s)
            await asyncio.wait_for(
                provider.complete([ChatMessage("user", "ping")], []), TEST_TIMEOUT_S
            )
        except Exception as exc:  # noqa: BLE001 - mapped to a fixed reason; never echo the message
            reason = _reason(exc)
            if reason == "invalid_key":
                s.key_state[s.provider] = "invalid"
            return {"ok": False, "reason": reason}
        s.key_state[s.provider] = "verified"
        return {"ok": True}

    @router.get("/settings/models")
    async def models() -> dict[str, Any]:
        return {
            "defaults": catalog.DEFAULT_MODELS,
            "providers": {
                p: [asdict(m) for m in ms] for p, ms in catalog.CATALOG.items()
            },
        }

    @router.post("/settings/budget/raise")
    async def raise_limits(request: Request) -> dict[str, Any]:
        s = settings_of(request)
        raised = raise_budget(s)
        persist(store_of(request).app_settings, s)
        return {
            "max_iterations": s.max_iterations,
            "max_tool_calls": s.max_tool_calls,
            "raised": raised,
        }

    @router.post("/projects/{project_id}/approvals", status_code=201)
    async def grant_approval(project_id: str, request: Request) -> dict[str, bool]:
        store = store_of(request)
        if store.get_project(project_id) is None:
            raise HTTPException(404, f"project {project_id} not found")
        store.app_settings.grant_approval(project_id)
        return {"granted": True}

    return router

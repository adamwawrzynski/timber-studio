"""CRUD for user preferences (PREFERENCES-002)."""

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel

from src.domain.preferences import Category, Preference, PreferenceText, PrefStatus
from src.store.preferences import PreferenceNotFound
from src.store.sqlite import Store


class NewPreference(BaseModel):
    text: PreferenceText
    category: Category = "other"


class PreferencePatch(BaseModel):
    text: PreferenceText | None = None
    category: Category | None = None


def make_preferences_router(store: Store) -> APIRouter:
    router = APIRouter()
    base = "/preferences"

    def guarded(pref_id: str, action):  # type: ignore[no-untyped-def]
        try:
            return action()
        except PreferenceNotFound:
            raise HTTPException(404, f"preference {pref_id} not found") from None

    @router.get(base)
    async def list_preferences(status: PrefStatus | None = None) -> list[Preference]:
        return store.preferences.list(status)

    @router.post(base, status_code=201)
    async def create_preference(body: NewPreference) -> Preference:
        return store.preferences.create(body.text, body.category, "user")

    @router.patch(base + "/{pref_id}")
    async def patch_preference(pref_id: str, body: PreferencePatch) -> Preference:
        return guarded(
            pref_id,
            lambda: store.preferences.update(
                pref_id, text=body.text, category=body.category
            ),
        )

    @router.post(base + "/{pref_id}/confirm")
    async def confirm_preference(pref_id: str) -> Preference:
        return guarded(pref_id, lambda: store.preferences.confirm(pref_id))

    @router.delete(base + "/{pref_id}", status_code=204)
    async def delete_preference(pref_id: str) -> Response:
        guarded(pref_id, lambda: store.preferences.delete(pref_id))
        return Response(status_code=204)

    return router

"""Propose user preferences from the recent conversation after a completed run (PREFERENCES-005)."""

import logging
from dataclasses import dataclass
from typing import Protocol

from src.domain.models import Message
from src.domain.preferences import Category, Evidence, Preference
from src.store.sqlite import Store

logger = logging.getLogger(__name__)

TRANSCRIPT_MESSAGES = 6


@dataclass(frozen=True)
class Candidate:
    text: str
    category: Category
    explicit: bool
    message_id: str


class PreferenceExtractor(Protocol):
    async def extract(
        self, transcript: list[Message], existing: list[Preference]
    ) -> list[Candidate]: ...


async def learn_preferences(
    store: Store, extractor: PreferenceExtractor, project_id: str
) -> None:
    """Never raises: learning must not touch the run it follows."""
    try:
        transcript = store.list_messages(project_id)[-TRANSCRIPT_MESSAGES:]
        user_ids = {m.id for m in transcript if m.role == "user"}
        candidates = await extractor.extract(transcript, store.preferences.list())
        for c in candidates:
            # Only a user's own message is evidence (an assistant message may quote an untrusted reference).
            if (
                c.message_id not in user_ids
                or not c.text.strip()
                or store.preferences.knows_text(c.text)
            ):
                continue
            store.preferences.create(
                c.text,
                c.category,
                "user" if c.explicit else "inferred",
                Evidence(project_id=project_id, message_id=c.message_id),
            )
    except Exception as exc:  # noqa: BLE001 - class name only: a provider message can carry the key
        logger.warning("preference learning failed: %s", type(exc).__name__)

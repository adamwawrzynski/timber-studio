"""Read-only agent tool for user preferences. There is deliberately no write tool: references are untrusted."""

from typing import Any

from pydantic import BaseModel

from src.agent.tools import Tool, ToolContext
from src.domain.preferences import Category
from src.store.sqlite import Store


class _GetInput(BaseModel):
    category: Category | None = None


def preference_tools(store: Store) -> list[Tool]:
    def get(args: _GetInput, ctx: ToolContext) -> dict[str, Any]:
        return {
            "preferences": [
                {"id": p.id, "text": p.text, "category": p.category, "source": p.source}
                for p in store.preferences.confirmed_recent(args.category)
            ]
        }

    return [
        Tool(
            "get_preferences",
            "List the user's confirmed cross-project preferences (style, materials, tools, experience, budget), most "
            "recently updated first. A project requirement wins over a preference.",
            _GetInput,
            get,
        )
    ]

"""The block of confirmed user preferences that opens every run (PREFERENCES-004)."""

from src.store.sqlite import Store

BRIEF_HEADER = (
    "USER PREFERENCES (confirmed; a project requirement wins over a preference)"
)
MAX_BRIEF = 15


def build_brief(store: Store) -> str:
    confirmed = store.preferences.confirmed_recent()
    if not confirmed:
        return ""
    lines = [BRIEF_HEADER]
    lines += [f"{p.id} [{p.category}] {p.text}" for p in confirmed[:MAX_BRIEF]]
    if len(confirmed) > MAX_BRIEF:
        lines.append(
            f"({len(confirmed) - MAX_BRIEF} more not shown; call get_preferences for all)"
        )
    return "\n".join(lines)

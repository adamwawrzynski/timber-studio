"""Context trimming: old tool results are replaced by a stub so the history stays valid but small."""

from dataclasses import replace

from src.agent.types import ChatMessage, ToolResult

KEEP_TURNS = 2  # shortcut: fixed tail kept intact; make it a setting if agents need more recent results
_NOTE = "older tool result removed to save context; call the tool again if you need it"


def _stub(result: ToolResult) -> ToolResult:
    summary = result.output.get("summary")
    output = {"elided": True, "note": _NOTE}
    if isinstance(summary, str):
        output["summary"] = summary
    return replace(result, output=output)


def trim_history(messages: list[ChatMessage], keep_turns: int = KEEP_TURNS) -> bool:
    """Stub the tool results of all but the last `keep_turns` assistant turns, in place.

    Messages, tool calls and ids stay, so every tool_use keeps its tool_result. True when anything changed.
    """
    assistants = [i for i, m in enumerate(messages) if m.role == "assistant"]
    if len(assistants) <= keep_turns:
        return False
    cutoff = assistants[-keep_turns] if keep_turns else len(messages)
    changed = False
    for i, message in enumerate(messages[:cutoff]):
        if message.role == "tool" and any(
            not r.output.get("elided") for r in message.tool_results
        ):
            messages[i] = replace(
                message,
                tool_results=[
                    r if r.output.get("elided") else _stub(r)
                    for r in message.tool_results
                ],
            )
            changed = True
    return changed

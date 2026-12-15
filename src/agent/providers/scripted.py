"""Deterministic provider for tests and the keyless demo mode."""

import re
from collections.abc import Callable
from typing import Any

from src.agent.types import AssistantTurn, ChatMessage, ToolCall, ToolSpec, Usage

Turn = AssistantTurn | Callable[[list[ChatMessage]], AssistantTurn]


class ScriptedProvider:
    def __init__(self, turns: list[Turn]) -> None:
        self._turns = list(turns)
        self._calls = 0

    async def complete(
        self,
        messages: list[ChatMessage],
        tool_specs: list[ToolSpec],
        on_text: Callable[[str], None] | None = None,
    ) -> AssistantTurn:
        turn = self._turns.pop(0) if self._turns else AssistantTurn(text="Done.")
        if callable(turn):
            turn = turn(messages)
        if on_text:
            for chunk in re.findall(r"\S+\s*", turn.text):
                on_text(chunk)
        calls = []
        for call in turn.tool_calls:  # ids are rewritten so every replay is identical
            self._calls += 1
            calls.append(ToolCall(f"call_{self._calls}", call.name, call.input))
        return AssistantTurn(turn.text, calls, Usage(input_tokens=10, output_tokens=5))

    @classmethod
    def plant_stand(cls, planned: bool = False) -> "ScriptedProvider":
        """`planned`: also use the readiness and plan tools, as the app (which requires both before editing) does."""

        def part(
            name: str, size: list[float], pos: list[float], color: str = "#c9a66b"
        ) -> ToolCall:
            args: dict[str, Any] = {
                "name": name,
                "size_mm": size,
                "position_mm": pos,
                "material": "oak",
                "color": color,
            }
            return ToolCall("", "add_part", args)

        def dowel(a: str, b: str, at: list[float], axis: str) -> ToolCall:
            args: dict[str, Any] = {
                "part_id": a,
                "with_part": b,
                "kind": "dowel",
                "glue": True,
                "position_mm": at,
                "axis": axis,
                "width_mm": 10,
                "length_mm": 30,
            }
            return ToolCall("", "add_joint", args)

        def done(step: int) -> list[ToolCall]:
            if not planned:
                return []
            return [ToolCall("", "update_plan_step", {"step": step, "status": "done"})]

        steps = ["Base", "Two uprights", "Three shelves"]
        plan = (
            [
                ToolCall(
                    "",
                    "assess_readiness",
                    {
                        "furniture_type": "plant stand",
                        "overall_size_mm": [300, 1000, 300],
                    },
                ),
                ToolCall("", "set_plan", {"steps": [{"text": s} for s in steps]}),
            ]
            if planned
            else []
        )

        def summary(messages: list[ChatMessage]) -> AssistantTurn:
            n = sum("part_id" in r.output for m in messages for r in m.tool_results)
            return AssistantTurn(
                f"The plant stand is ready: {n} parts, about 100 cm tall."
            )

        return cls(
            [
                AssistantTurn(
                    "I'll start with the base.",
                    [*plan, part("Base", [300, 20, 300], [0, 10, 0]), *done(1)],
                ),
                AssistantTurn(
                    "Now the two uprights.",
                    [
                        part("Upright left", [40, 1000, 40], [-130, 520, 0]),
                        part("Upright right", [40, 1000, 40], [130, 520, 0]),
                        *done(2),
                    ],
                ),
                AssistantTurn(
                    "Finally three shelves.",
                    [
                        part(f"Shelf {i}", [300, 20, 250], [0, y, 0], "#e0c48e")
                        for i, y in enumerate((300, 600, 900), 1)
                    ]
                    + done(3),
                ),
                summary,
                # Only reached when a completion gate asks for a repair (the shelves cut through the uprights).
                AssistantTurn(
                    "The shelves overlap the uprights, so I'll replace them with narrower ones and glue every "
                    "touching pair with a dowel.",
                    [
                        ToolCall("", "remove_part", {"part_id": f"P-00{i}"})
                        for i in (4, 5, 6)
                    ]
                    + [
                        part(f"Shelf {i}", [220, 20, 250], [0, y, 0], "#e0c48e")
                        for i, y in enumerate((300, 600, 900), 1)
                    ]
                    + [
                        dowel(a, b, at, axis)
                        for a, b, at, axis in [
                            ("P-001", "P-002", [-130, 20, 0], "y"),
                            ("P-001", "P-003", [130, 20, 0], "y"),
                            *(
                                (f"P-00{n}", upright, [x, y, 0], "x")
                                for n, y in ((7, 300), (8, 600), (9, 900))
                                for upright, x in (("P-002", -110), ("P-003", 110))
                            ),
                        ]
                    ],
                ),
                AssistantTurn("The plant stand is ready: 6 parts, about 100 cm tall."),
            ]
        )

"""Part mutation rules shared by every ProjectState: the lock is enforced here, once (AGENT-LOOP-070)."""

from typing import Any

from src.agent.ports import NewPart, PartLocked, PartNotFound
from src.domain.models import Part, Revision

IMMUTABLE_FIELDS = ("id", "locked")


def find(parts: list[Part], part_id: str) -> Part:
    for part in parts:
        if part.id == part_id:
            return part
    raise PartNotFound(part_id)


def apply_changes(parts: list[Part], changes: dict[str, dict[str, Any]]) -> list[Part]:
    """New list with `changes` applied; raises before returning if any part is unknown, locked or invalid."""
    for part_id, fields in changes.items():
        if find(parts, part_id).locked:
            raise PartLocked(part_id)
        if forbidden := [f for f in IMMUTABLE_FIELDS if f in fields]:
            raise ValueError(f"{', '.join(forbidden)} cannot be changed")
    return [
        Part.model_validate({**p.model_dump(), **changes[p.id]})
        if p.id in changes
        else p
        for p in parts
    ]


def remove(parts: list[Part], part_id: str) -> list[Part]:
    """Drop a part. Refused when it, or a part it is joined to, is locked (a lock cannot be bypassed via joints)."""
    part = find(parts, part_id)
    if part.locked:
        raise PartLocked(part_id)
    partners = {j.with_part for j in part.joints}
    for other in parts:
        if other.id in partners and other.locked:
            raise PartLocked(other.id)
    return [_without_joints_to(p, part_id) for p in parts if p.id != part_id]


def _without_joints_to(part: Part, other_id: str) -> Part:
    joints = part.joints
    kept = [j for j in joints if j.with_part != other_id]
    return (
        part if len(kept) == len(joints) else part.model_copy(update={"joints": kept})
    )


class PartMutations:
    """Mixin: add/update/remove on top of `current_parts`, `_commit` and `_new_part_id`."""

    def current_parts(self) -> list[Part]:
        raise NotImplementedError

    def _commit(self, run_id: str, summary: str, parts: list[Part]) -> Revision:
        raise NotImplementedError

    def _new_part_id(self) -> str:
        raise NotImplementedError

    def update_parts(
        self, changes: dict[str, dict[str, Any]], *, run_id: str, summary: str
    ) -> tuple[list[Part], Revision]:
        parts = apply_changes(self.current_parts(), changes)
        revision = self._commit(run_id, summary, parts)
        return [find(parts, part_id) for part_id in changes], revision

    def update_part(
        self, part_id: str, changes: dict[str, Any], *, run_id: str, summary: str
    ) -> tuple[Part, Revision]:
        (part,), revision = self.update_parts(
            {part_id: changes}, run_id=run_id, summary=summary
        )
        return part, revision

    def add_parts(
        self, specs: list[NewPart], *, run_id: str, summary: str
    ) -> tuple[list[Part], Revision]:
        new = [Part(id=self._new_part_id(), **s.model_dump()) for s in specs]
        return new, self._commit(run_id, summary, [*self.current_parts(), *new])

    def add_part(
        self, spec: NewPart, *, run_id: str, summary: str
    ) -> tuple[Part, Revision]:
        (part,), revision = self.add_parts([spec], run_id=run_id, summary=summary)
        return part, revision

    def remove_part(self, part_id: str, *, run_id: str, summary: str) -> Revision:
        return self._commit(run_id, summary, remove(self.current_parts(), part_id))

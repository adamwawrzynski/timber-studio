## Why

The agent can create a joint (`add_joint`) but never undo or correct one. In a real run the agent reported: "the model offers no tool to delete or change existing joints, and J-001–J-010 have to go because they fix the shelves permanently". The only escape today is `remove_part` plus `add_part`, which loses the part id, its lock and its history, and leaves any dowel part (`with_dowel=true`) behind as an orphan. Joint positions are absolute and do not follow `move_part` (`guidance.py` says so), so every move or resize forces the agent to fix joints it cannot edit. Several related gaps make the same loop slow and error-prone: no batch edit (ten joints, several shelves = a dozen single-purpose calls and revisions), and no way to read contact distances and bounds that `joint_validity` already computes, so the agent does geometry in its head.

## What Changes

- **`remove_joints`** (`joint_ids`, optional `keep_dowels`): removes joints from their parts in one revision (also a one-sided joint) and, by default, the dowel part that `add_joint(with_dowel=true)` created for a dowel joint.
- **`update_joints`** (`joint_ids` + `position_mm` or `delta_mm`, `axis`, `width_mm`, `length_mm`, `thickness_mm`): changes joints on both parts in one revision (a dowel part follows); `delta_mm` shifts joints after a move. `kind`, `role` and the joined parts stay.
- **`remove_parts`** and **`move_parts`**: several parts in one atomic revision, through a new port method `edit_parts`. The lock check there also closes a bypass through one-sided joints (today also in `remove_part`).
- **`get_contacts`** (read-only, optional `part_id`, `within_mm`): pairs of parts within `within_mm` with distance, overlap volume and face-contact area, plus the bounds of the parts involved, measured on the bare shapes (no joints), the numbers `joint_validity` relies on.
- `add_joint` no longer reuses a joint id whose dowel part still exists.
- The four mutating tools are in `MUTATING_TOOLS` (approval, plan and readiness guards apply) and described in the system prompt and `guidance.py`.

Out of scope (see `design.md`, open questions): making `move_part` carry joints along, joint ids in `get_project_summary`, `undo`/`revert` for the agent, an agent `lock_part` (locks stay user-only).

## Capabilities

### New Capabilities
None.

### Modified Capabilities
- `agent-loop`: ADDED AGENT-LOOP-084..089. No existing requirement is modified or removed.

## Impact

`src/agent/furniture_tools.py`, `src/agent/parts_ops.py` (`edit_parts`, lock rule in `remove`) and `src/agent/ports.py`, a new `src/agent/contact_tools.py` (kernel read tool), `src/settings/autonomy.py` (`MUTATING_TOOLS`), `src/agent/prompts.py`, `src/verify/guidance.py` (mention the new tools in the repair text), `src/app.py` (registration), tests under `tests/`. `tests/test_settings_autonomy.py` already asserts every furniture tool is in `MUTATING_TOOLS`; a new default-app test covers the rest of the tool list.

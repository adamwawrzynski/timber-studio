## Context

`add_joint` writes a mirrored record on both parts through `update_parts`. The port, the lock rules (`parts_ops.apply_changes`, `remove`) and the kernel measurements (`BuiltModel.measure/distance_mm/common_volume_mm3/contact_area_mm2`) already exist; the tools just do not expose joint removal, joint edits, batches or contacts. `_Update` ignores a `joints` field silently (Pydantic default), so `update_part` cannot be used as a workaround.

## Decisions

- **One new port method, `edit_parts(changes, remove_ids)`**, in `PartMutations`: check everything, apply `changes`, remove the parts from that result, strip joints naming removed parts, one `_commit`. It serves `remove_parts` and `remove_joints` (with the dowel part) and makes every tool one revision, one `revision.created`, one step link (AGENT-LOOP-102), no half-applied state. Rejected: two revisions as in `add_joint(with_dowel)` (an accepted shortcut there, not a pattern for a destructive tool), and a loop of `remove_part` calls (not atomic).
- **Lock hole fixed on the way**: `parts_ops.remove` looks only at the removed part's *own* joints, so a locked part holding a one-sided joint naming the removed part loses that joint (a bypass of AGENT-LOOP-081's own guarantee, also in today's `remove_part`). `edit_parts` checks both directions; since `remove` is shared, `remove_part` is fixed too. This only tightens the one-sided case, which two-sided joints never hit.
- **Joint tools are batches.** `remove_joints` and `update_joints` take id lists (the reported case is ten joints; the usual repair after a move is the same shift on several joints, hence `delta_mm`). `move_parts` is a thin batch over `update_parts`.
- **`move_part` carrying joints** is still not done here (open question 1). Cost comparison: with `update_joints(delta_mm)` one extra call per move fixes all joints of the moved parts; carrying them automatically would save that call but change an existing tool (a MODIFIED AGENT-LOOP-080, owner-only).
- **Dowel part = `cylinder` named `Dowel <joint_id>`.** No link field on `Joint` (no domain change). `remove_joints` removes it by default (`keep_dowels=false`, because the orphan is the complaint), reports `dowels_missing`, fails on two matches listing both ids, and `update_joints` keeps it in sync. To keep ids from colliding with left-over dowel parts, `add_joint` skips ids named by `Dowel J-n` parts (AGENT-LOOP-089). A renamed dowel is not detected (reported as missing). Rejected: `Joint.dowel_part_id` (cleaner, but a domain and store change; reconsider if renames show up in real runs).
- **`remove_part` does not clean up dowels** (a cascade in a one-purpose tool); the prompt says to run `remove_joints` first.
- **`mirror_missing` repair is `remove_joints` + `add_joint`**: `update_joints` refuses a one-sided joint; `remove_joints` accepts it (only the holder's lock matters, because only the holder changes).
- **`get_contacts` builds the design without joints**, as `joint_validity` does, so bounds match the ones `off_part`, `too_long` and `not_touching` use; `part_interference` and `connectivity` use the jointed build. Pairs of a dowel part with the parts its joint joins are omitted (the bare build has no holes, so they would show phantom overlap). Takes the kernel and `VerifyConfig` (`contact_tolerance_mm`) like `verify_design_tool`; `asyncio.to_thread`; kernel failures end the step with the VERIFY-007 messages (`geometry kernel unavailable`, else the class name; the tool catches and re-raises, as the loop would otherwise surface `str(exc)`). With `part_id` only that part's pairs are measured; without it the pair loop is O(n^2) like `part_interference` (shortcut: bbox broad phase past ~50 parts). Output capped at 50 pairs, not the time. Tests use a stub `GeometryKernel` with scripted numbers.
- **Guard coverage:** the four mutating tools are returned by `furniture_tools()`, so the existing `<= MUTATING_TOOLS` test covers them; a default-app test over the tool specs the provider receives (scripted run, as `test_default_app_verify.py`) checks that every other tool is on an explicit "does not change the design" list.
- **No domain change**: `Joint` and `Part` are untouched. `add_joint` changes only in id allocation.
- **Batch limits (50)** bound one tool call and one revision. `parts_changed` lists every part whose data changed or that was removed.

## Spec drift found by the conflict check

Canonical AGENT-LOOP-081 does not mention `add_joint`'s `with_dowel` parameter or the `Dowel <joint_id>` part it creates (the code has both). This change defines the dowel part inside AGENT-LOOP-084 instead of MODIFYING 081, which is reserved for the owner; bringing 081 up to date is a separate small change. AGENT-LOOP-086 adds a `ProjectState` method outside the list in AGENT-LOOP-080 and is therefore ADDED, not MODIFIED.

## Risks

- `update_joints` can create a joint that `joint_validity` rejects (off the part, too long). Intended: the gate and `verify_design` catch it, as with `add_joint`; the tool does not re-implement the rules.
- A renamed dowel part is not found by name: `update_joints` leaves it, `remove_joints` leaves it; `verify_design` then reports interference or a floating part.
- `get_contacts` time grows with the part count.

## Scope

One change, ordered so the joint tools (the reported problem) come first and `get_contacts` last. `get_contacts` carries most of the open risk and is separable: the owner can split it into its own change or drop it (AGENT-LOOP-087 and its parts of 088 go); `move_parts` is a thin wrapper and can go the same way.

## Open questions for the owner

1. **Should `move_part` carry the part's joints along** (shift each joint by the delta, on both sides)? A MODIFIED AGENT-LOOP-080 (owner-only). Not included.
2. **Joint ids in `get_project_summary`** (today a count; `get_joints` has the ids) would modify AGENT-LOOP-004. Not included.
3. `undo`/`revert_to_revision` for the agent: not included; needs a decision on branching history.

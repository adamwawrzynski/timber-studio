# requirements — Code Paths

Diagram of `src/store/requirements.py`, `src/api/requirements_routes.py`, `src/agent/requirement_tools.py` and
`src/verify/requirement_staleness.py`, annotated with the IDs from `spec.md`. Not diagrammed (no branching): the pydantic
models in `src/domain/requirements.py`, `RequirementStore.get/list/confirm/delete` (one lookup or one UPDATE) and the web
components (covered by REQUIREMENTS-006 tests).

## `RequirementStore.create`

```mermaid
flowchart TD
    S(["create(project, text, priority, source)"]) --> A{"text non-blank, priority and source valid?"}
    A -- no --> E(["ValidationError, nothing stored"])
    A -- yes --> B["seq = max(seq incl. deleted rows) + 1 per project"]
    B --> C{"source is user?"}
    C -- yes --> D["status confirmed"]
    C -- no --> F["status proposed (inferred or reference)"]
    D --> G(["insert and return REQ-nnn"])
    F --> G

    B -.->|"REQUIREMENTS-001<br/>S1 Ids are allocated per project and not reused"| R1[["REQUIREMENTS-001"]]
    E -.->|"REQUIREMENTS-001<br/>S2 Source decides the initial status and invalid values are rejected"| R1
    D -.->|"REQUIREMENTS-001<br/>S2"| R1
    F -.->|"REQUIREMENTS-001<br/>S2"| R1
```

## `apply_requirement_staleness`

Read-time link between edits and checks; stored events are never rewritten.

```mermaid
flowchart TD
    S(["apply_requirement_staleness(store, project, report)"]) --> A{"report already stale, or no check lists requirement_ids?"}
    A -- yes --> R(["return report unchanged"])
    A -- no --> B["ran_at = end of the newest ok verify_design step for report.revision_id"]
    B --> C{"step found?"}
    C -- no --> R
    C -- yes --> D["edited = requirements with updated_at or deleted_at after ran_at, intersected with the ones the checks depend on"]
    D --> E{"edited empty?"}
    E -- yes --> R2(["return report unchanged"])
    E -- no --> F["each check that depends on an edited id becomes STALE with message naming the ids"]
    F --> G(["recompute verdict (decide) and summary, return the copy"])

    G -.->|"REQUIREMENTS-004<br/>S1 Edit marks only the dependent check STALE"| R4[["REQUIREMENTS-004"]]
    R2 -.->|"REQUIREMENTS-004<br/>S2 An edit before the check ran does not stale it"| R4
    R2 -.->|"REQUIREMENTS-004<br/>S3 Confirming does not stale a check"| R4
```

## Requirement tools (`requirement_tools`)

```mermaid
flowchart TD
    T(["tool call"]) --> P["project = store.get_run(ctx.run_id).project_id"]
    P --> K{"which tool?"}
    K -- add_requirement --> A["create(text, priority, source): inferred or reference become proposed"]
    K -- update_requirement --> U{"id exists?"}
    U -- no --> X(["tool error, nothing stored"])
    U -- yes --> V["update text/priority only, status and source untouched"]
    K -- get_requirements --> G["list with changed_since_revision = updated_at after the current revision"]
    A --> O(["output, never a revision"])
    V --> O
    G --> O

    A -.->|"REQUIREMENTS-003<br/>S1 Inferred requirement is proposed"| R3[["REQUIREMENTS-003"]]
    V -.->|"REQUIREMENTS-003<br/>S2 Update keeps status and source"| R3
    X -.->|"REQUIREMENTS-003<br/>S3 Unknown id is a tool error"| R3
    G -.->|"REQUIREMENTS-005<br/>S1 Changed flag follows the current revision"| R5[["REQUIREMENTS-005"]]
```

## Routes (`make_requirements_router`)

```mermaid
flowchart TD
    H(["request on /projects/id/requirements..."]) --> P{"project exists?"}
    P -- no --> N1(["404"])
    P -- yes --> B{"body valid (non-blank text, known priority)?"}
    B -- no --> U(["422, nothing stored"])
    B -- yes --> M{"method"}
    M -- "POST" --> C(["201, source user, confirmed"])
    M -- "PATCH or confirm or DELETE" --> Q{"requirement exists?"}
    Q -- no --> N2(["404"])
    Q -- yes --> O(["200 view, or 204 on delete"])

    C -.->|"REQUIREMENTS-002<br/>S1 Create and list"| R2[["REQUIREMENTS-002"]]
    O -.->|"REQUIREMENTS-002<br/>S2 Edit, S3 Confirm"| R2
    N2 -.->|"REQUIREMENTS-002<br/>S4 Delete and unknown ids"| R2
    U -.->|"REQUIREMENTS-002<br/>S5 Invalid input is rejected"| R2
```

## Known gaps

- No built-in check sets `requirement_ids` yet; the Phase 6 dimension/requirement check must, otherwise the staleness path is exercised only by stored reports that carry the field.
- `changed_since_revision` compares timestamps, not revision contents.

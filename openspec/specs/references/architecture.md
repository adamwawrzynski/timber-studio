# references — Code Paths

Diagram of `src/references/guard.py`, `src/references/fetch.py`, `src/api/references_routes.py`, `src/agent/reference_tools.py`
and the provider image path in `src/agent/providers/`, annotated with IDs from `spec.md`. Not diagrammed: the pydantic models,
`ReferenceStore` CRUD (one statement each) and the web panel (REFERENCES-008 tests).

## `check_url`

```mermaid
flowchart TD
    S(["check_url(url, resolver)"]) --> A{"blank, whitespace or control characters, or unparsable?"}
    A -- yes --> X(["BlockedUrl: not a valid link"])
    A -- no --> B{"scheme is http or https?"}
    B -- no --> X2(["BlockedUrl: only http and https"])
    B -- yes --> C{"host present, no user:password, port empty or 80 or 443?"}
    C -- no --> X3(["BlockedUrl"])
    C -- yes --> D{"localhost, .localhost, .local, .internal?"}
    D -- yes --> X4(["BlockedUrl: local network"])
    D -- no --> E["addresses = literal (decimal, hex, octal, IPv6) or resolver(host, port)"]
    E --> F{"no address?"}
    F -- yes --> X5(["BlockedUrl: not resolvable"])
    F -- no --> G{"every address global, non-multicast (IPv4-mapped, 6to4 unwrapped, NAT64 refused)?"}
    G -- no --> X6(["BlockedUrl: private or local address"])
    G -- yes --> OK(["CheckedUrl(host, port, addresses)"])

    X -.->|"REFERENCES-002<br/>S1 Dangerous targets are refused with a reason"| R2[["REFERENCES-002"]]
    X2 -.-> R2
    X3 -.-> R2
    X4 -.-> R2
    X6 -.->|"REFERENCES-002<br/>S2 A hostname that resolves to a private address is refused"| R2
    OK -.->|"REFERENCES-002<br/>S3 A public https URL is accepted"| R2
```

## `fetch_url`

```mermaid
flowchart TD
    S(["fetch_url(url)"]) --> W["asyncio.wait_for(..., 10 s)"]
    W --> H["hop: check_url, then GET the validated IP with Host header and SNI, fresh client, no cookies"]
    H --> BL{"BlockedUrl?"}
    BL -- yes --> RB(["status blocked + reason"])
    BL -- no --> RD{"redirect status?"}
    RD -- yes --> RC{"3 redirects used?"}
    RC -- yes --> RF(["failed: too many redirects"])
    RC -- no --> H
    RD -- no --> OK{"200, allowed content type, body at most 1 MiB?"}
    OK -- no --> RF2(["failed + reason"])
    OK -- yes --> T{"image?"}
    T -- yes --> RI(["fetched: bytes + facts"])
    T -- no --> RT(["fetched: visible text (scripts and styles removed) + facts"])
    W -.-> TO(["failed: did not answer in time"])

    RB -.->|"REFERENCES-003<br/>S1 A redirect to a private address is refused"| R3[["REFERENCES-003"]]
    RF -.->|"REFERENCES-003<br/>S2 Size, type and redirect limits are enforced"| R3
    RF2 -.-> R3
    RT -.->|"REFERENCES-003<br/>S3 A page yields facts and untrusted content"| R3
    TO -.->|"REFERENCES-003<br/>S4 A timeout becomes a failed result"| R3
```

## Routes (`make_references_router`)

```mermaid
flowchart TD
    P(["POST references or references/image"]) --> J{"project exists?"}
    J -- no --> N(["404"])
    J -- yes --> K{"kind"}
    K -- url --> F["fetch_url, store with status fetched, blocked or failed and the reason, 201"]
    K -- image --> I{"type allowed, at most 5 MiB, valid base64, magic bytes match?"}
    I -- "type, base64 or bytes wrong" --> U(["422"])
    I -- "too large" --> L(["413"])
    I -- ok --> OK(["201 fetched, facts incl. PNG width and height"])

    OK -.->|"REFERENCES-004<br/>S1 A valid PNG is stored with facts"| R4[["REFERENCES-004"]]
    U -.->|"REFERENCES-004<br/>S2 Bad uploads are rejected"| R4
    L -.-> R4
    F -.->|"REFERENCES-005<br/>S1 blocked, S2 fetched and untrusted"| R5[["REFERENCES-005"]]
```

## `get_reference` and `set_reference_interpretation`

```mermaid
flowchart TD
    G(["get_reference(id)"]) --> A{"image token?"}
    A -- yes --> B(["output: image_token, facts, no bytes"])
    A -- no --> C["facts with markers removed, excerpt omitted; content quoted between UNTRUSTED_REFERENCE_DATA markers after removing any marker inside the text"]
    C --> D(["output: untrusted true, notice, facts, content"])
    I(["set_reference_interpretation(id, text, confidence)"]) --> J{"confidence in 0..1 and reference exists?"}
    J -- no --> E(["tool error, stored value unchanged"])
    J -- yes --> K(["interpretation stored, facts untouched"])

    D -.->|"REFERENCES-006<br/>S1 quoted and untrusted, S2 cannot close the quote"| R6[["REFERENCES-006"]]
    B -.->|"REFERENCES-006<br/>S4 An image reference returns a token, not bytes"| R6
    K -.->|"REFERENCES-006<br/>S3 Interpretation goes through the tool"| R6
    E -.-> R6
```

## Provider image path (`attached_image`)

```mermaid
flowchart TD
    S(["tool result with image_token"]) --> A{"vision on, resolver set, token resolves?"}
    A -- no --> N(["plain JSON output, request unchanged"])
    A -- yes --> B{"provider"}
    B -- anthropic --> C(["tool_result content: text block + image block"])
    B -- openai --> D(["user message with image_url data URI after the tool messages"])

    C -.->|"REFERENCES-007<br/>S1"| R7[["REFERENCES-007"]]
    D -.->|"REFERENCES-007<br/>S2"| R7
    N -.->|"REFERENCES-007<br/>S3 No vision, no image"| R7
```

## Known gaps

- `get_reference` for an image returns a token only; the model sees the pixels only with a vision-capable catalog entry.
- DNS is resolved once and the connection is pinned to that address; an unusual redirect target on a non-standard port is refused by the port rule.

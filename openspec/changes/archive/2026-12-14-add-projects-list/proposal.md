## Why

The web app can only reopen the one project id kept in the browser, so a user has no way to see their earlier projects or
deliberately start a new one. A project list is the backend half of a project picker (docs/design/ux-spec.md §3, "Your projects").

## What Changes

- `GET /api/projects` returns every project, newest activity first, with name, timestamps and message and revision counts.
- `docs/design/event-contract.md` documents the endpoint.

Non-goals: rename, delete, pagination, search, per-user ownership.

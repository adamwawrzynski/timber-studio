## ADDED Requirements

### Requirement: BACKEND-API-030 — List projects
`GET /api/projects` SHALL return a JSON array of all projects, newest activity first. Each item SHALL have exactly the keys `id`,
`name`, `created_at`, `updated_at`, `message_count` and `revision_count`. `updated_at` SHALL be the latest of the project's
`created_at` and the creation time of its messages, revisions and runs. With no projects the response SHALL be `[]`.

#### Scenario: BACKEND-API-030.S1 — Empty database
- **WHEN** `GET /api/projects` is called on an app with no projects
- **THEN** the response is 200 with body `[]`

#### Scenario: BACKEND-API-030.S2 — Item shape and counts
- **WHEN** a project has two messages and one revision and `GET /api/projects` is called
- **THEN** the single item has exactly the keys `id`, `name`, `created_at`, `updated_at`, `message_count` and `revision_count`, with `message_count` 2 and `revision_count` 1

#### Scenario: BACKEND-API-030.S3 — Newest activity first
- **WHEN** project A is created before project B, and then a message is added to A
- **THEN** the list returns A before B

#### Scenario: BACKEND-API-030.S4 — An empty project reports its creation time
- **WHEN** a project has no messages, revisions or runs
- **THEN** its `updated_at` equals its `created_at` and both counts are 0

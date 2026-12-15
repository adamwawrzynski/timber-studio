## MODIFIED Requirements

### Requirement: BACKEND-API-004 — Health and configuration endpoints
`GET /api/health` SHALL return `{"status": "ok"}`. `GET /api/config` SHALL return an object that contains at least `{"provider", "has_key"}` taken from the app settings (the remaining keys are defined by SETTINGS-004): `has_key` SHALL be true for the `scripted` provider, and for `anthropic` SHALL be true only when an API key is configured. The response SHALL NOT contain the key or any part of it.

#### Scenario: BACKEND-API-004.S1 — Health check
- **WHEN** a client requests `GET /api/health`
- **THEN** the response is 200 with `{"status": "ok"}`

#### Scenario: BACKEND-API-004.S2 — Scripted provider config
- **WHEN** the app is configured with provider `scripted` and a client requests `GET /api/config`
- **THEN** the response contains `"provider": "scripted"` and `"has_key": true`

#### Scenario: BACKEND-API-004.S3 — Anthropic without a key
- **WHEN** the app is configured with provider `anthropic` and no key
- **THEN** `GET /api/config` contains `"provider": "anthropic"` and `"has_key": false`

#### Scenario: BACKEND-API-004.S4 — Anthropic with a key never leaks it
- **WHEN** the app is configured with provider `anthropic` and the key `sk-test-secret`
- **THEN** `GET /api/config` returns `has_key: true` and the response body does not contain `sk-test-secret`

# Changelog

## 0.4.0

- Added optional OpenAI Responses API integration for read-only failure triage with strict structured output.
- Added authenticated per-failure analysis route and dashboard action. Only allowlisted metadata is transmitted.
- Added seven tests including mocked provider success, failure, authentication and metadata minimization. 31 tests total.
- No live provider call validated, no autonomous actions or RAG implemented.

## 0.3.0

- Added a same-origin browser dashboard at `/dashboard` with no new dependencies.
- Added authenticated `/v1/dashboard` snapshot API for all-time metrics, failure groups and recent history.
- Added client-side source, outcome and correlation ID/error filters for the most recent 100 rows.
- Expanded automated tests from 18 to 24; existing integration and reliability tests retained.

## 0.2.0

- Added API-key authentication to invoice and transaction routes.
- Added local SQLite transaction metadata and protected history API.
- Added safe failure behavior when configuration or storage is unavailable.
- Preserved the two source-specific XML/XSLT mappings and canonical invoice output.
- Expanded the automated test suite from 10 to 18 tests; existing integration scenarios now use test authentication.

## 0.1.0

- Initial local proof of concept: REST, XML/XSLT, canonical JSON, validation and correlation IDs.

## 1.0.0 — Portfolio demonstration scope
- Default offline deterministic incident triage with curated playbook references.
- Optional Ollama adapter and retained OpenAI adapter, both mock-tested.
- One-click fictional sample generation and human review status recording.
- 34 automated tests passed; live model and new laptop validation pending.

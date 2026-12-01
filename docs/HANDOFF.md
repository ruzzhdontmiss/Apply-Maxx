# Agent handoff — 2026-12-01

## Current state

Apply-Maxx has a Vite/React landing page and local-only workspace preview plus a new FastAPI/SQLAlchemy backend foundation. The folder is **not a Git repository**, so there is no branch, commit history or diff to inspect.

## Verified commands

```sh
uv run ruff check backend
uv run pytest
npm run build
npm run lint
```

All passed on 2026-12-01. Pytest has upstream FastAPI/TestClient deprecation warnings only.

## Implemented backend contracts

- Cookie-authenticated sign-up, sign-in, sign-out and `GET /api/v1/me`.
- User-scoped profile and candidate-fact CRUD with explicit `approved` state.
- Private resume metadata plus presigned S3 upload/download URLs and a completion endpoint that verifies/parses PDFs into an unapproved draft fact.
- Greenhouse, Lever and Ashby public-board adapters, normalized job persistence and provider/external-ID deduplication.
- Saved jobs, deterministic match records, applications and agent-run history.

## Important limits

- The frontend is not wired to the API; it is still a clearly labelled in-memory preview.
- Database tables are created via SQLAlchemy `create_all`; Alembic migrations are not set up.
- There is no CSRF strategy beyond `SameSite=Lax`, no rate limiting, and no production monitoring.
- MinIO bucket bootstrap/lifecycle policy is not automated.
- Provider adapters need pagination, retry/backoff, integration tests and configured boards before production use.
- The matcher is deterministic lexical scoring, not an enabled LLM/embedding semantic matcher.
- Application event history, resume artifact generation and outreach are not implemented.

## Suggested next sequence

1. Connect the React client to auth/profile/fact APIs and remove the local-preview state once parity is reached.
2. Add Alembic, CSRF protection, secure production cookie settings, rate limits and error monitoring.
3. Add MinIO bucket provisioning and end-to-end resume upload/parse tests.
4. Add fixture/contract tests for all three ATS providers, pagination and failure handling.
5. Add a schema-validated optional AI provider with evaluation fixtures, retaining deterministic matching as fallback.

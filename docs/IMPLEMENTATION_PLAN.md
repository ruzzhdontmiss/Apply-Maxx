# Implementation plan

## Phase 0 — complete

- Audited workspace: only `AGENT.md` existed; no Git metadata, dependencies, app code, tests, assets, or deployment configuration were present.
- Baseline checks could not run because no project existed. Node `v26.13.0` and npm `11.20.0` are available.

## Phase 1 — landing page

| File | Change |
| --- | --- |
| `package.json` | Minimal React/Vite tooling and quality commands. |
| `src/main.tsx` | Accessible landing-page content and functional local form validation. |
| `src/styles.css` | Apply-Maxx visual system, responsive layouts and motion handling. |
| `index.html` | Application entry and metadata. |

Acceptance: verify lint, type/build output, hero URL and resume validation, keyboard focus, and desktop/mobile layouts.

Status: complete. The landing page uses only local client-side validation until a secure onboarding backend exists; it does not upload files or import LinkedIn data.

## Backend foundation — complete

- Added a clearly labelled in-memory workspace for profile-fact review, deterministic local match estimates, sample-only discovery cards, save state, and an approval-gated application preparation record.
- This is deliberately not represented as authentication, private upload/storage, provider discovery, AI generation, or a submission system. Those require a server, database, private storage, configured ATS providers, and an authentication decision.

- FastAPI, SQLAlchemy, PostgreSQL/MinIO Docker services and environment configuration are now included.
- Accounts use signed HTTP-only sessions; profile fact ownership is covered by API tests.
- Private S3-compatible signed resume URLs, public ATS adapters, normalized persistence, deterministic evidence matching and agent-run history are included.

## Remaining product phases — complete (Phase 6, Phase 7 & Phase 8)

1. **Phase 6 (Full-Stack Integration)**: Connected Vite + React client to FastAPI cookie auth, profile/facts CRUD, private signed S3 resume upload/parsing, Greenhouse/Lever/Ashby discovery with search/filters/pagination, deterministic matching, application tracker with event history, and agent activity with safe retries.
2. **Phase 7 (AI Intelligence & Infrastructure Hardening)**:
   - Added Alembic migrations (`0001_initial`, `0002_phase7`), automated MinIO bucket & CORS provisioning, double-submit CSRF protection, sliding-window rate limiting, and structured JSON logging with safe error handling.
   - Added provider-independent LLM requirement extraction (`backend/app/ai.py`) with Pydantic validation, prompt-injection defense, timeouts/retries, and deterministic fallback.
   - Added **Resume Studio** (`ResumeArtifact` immutable versioning, approved-fact-only markdown generation, and `fpdf2` PDF export).
   - Added **Outreach Studio** (`OutreachContact` provenance, recruiter/founder/referral templates, editable `OutreachDraft`, and explicit human approval; automatic sending remains disabled).
3. **Phase 8 (Autonomous Agent Orchestration)**:
   - Added Temporal durable workflow definitions & worker (`backend/app/temporal_workflows.py`, `backend/app/temporal_worker.py`) alongside the PostgreSQL-backed Supervisor (`backend/app/orchestration.py`) with idempotency keys, bounded retries, cancellation, restart recovery, and human approval waits.
   - Added Target Companies (`TargetCompany`), durable `ApprovalRequest` queue with payload-hash invalidation, append-only `AuditEvent` trail, server-side daily caps, and optional Redis-backed distributed rate limiting.
4. **Phase 9 (Real-World Integration & Production Validation)**:
   - Hardened Greenhouse, Lever, and Ashby adapters with bounded retries/backoff, malformed-record guards, and `posted_at` normalization; verified live ingestion against `greenhouse:stripe`, `lever:zoox`, and `ashby:linear`.
   - Validated real Docker Compose infrastructure: PostgreSQL 17 (`alembic upgrade head` across `0001`–`0003`), Redis 7 (`429` rate-limit enforcement), and MinIO (`cgr.dev/chainguard/minio:latest` with `MINIO_API_CORS_ALLOW_ORIGIN` and presigned PUT/GET).
   - Added `POST /api/v1/workflows/scheduled-discovery` and full-stack Playwright E2E coverage (`tests/e2e/apply_maxx.spec.ts`).
5. **Phase 10 (Multi-Source Job Aggregation, Freshness Intelligence & LLM Integration)**:
   - Added `Remotive`, `RemoteOK`, `Arbeitnow`, `Adzuna`, `Jooble`, and `USAJOBS` adapters plus `JobSourceState` registry (`GET /api/v1/sources`) and `docs/JOB_SOURCE_MATRIX.md` documenting all global and India-focused portals honestly.
   - Added Phase 10 `Job` freshness & normalization columns (`0004_phase10`), 3-tier deduplication, `posted_at` vs `first_seen_at` separation, 7-day default freshness filter, multi-facet filtering/sorting, and `AsyncOpenAI` / `AsyncAnthropic` SDK integration (`GET /api/v1/llm/status`).
6. **Phase 11A (Cost-Optimized LLM Provider Architecture)**:
   - Made DeepSeek (`AI_PROVIDER=deepseek`, `AI_MODEL=deepseek-flash`, `DEEPSEEK_BASE_URL=https://api.deepseek.com`) the default provider while retaining OpenAI, Anthropic, and optional Gemini support.
   - Added per-task routing (`AI_ROUTE_EXTRACTION`, `AI_ROUTE_DRAFTING`, `AI_ROUTE_REASONING`), `LLMUsageLog` (`0005_phase11a`), daily/monthly USD budget caps with graceful deterministic fallback, `GET /api/v1/llm/usage`, `POST /api/v1/llm/health-check`, and evaluation fixtures (`backend/tests/test_phase11a.py`).
5. **Phase 12 (Core Product Completion):**
   - Refined `#how` landing copy (`A little closer to the career you imagined.` with 3 steps).
   - Added `0006_phase12` migration (`DismissedJob`, `SavedSearch`, `CoverLetter`, `Application.next_action`, `follow_up_at`, `submitted_at`) and `backend/app/phase12_routes.py`.
   - Added daily curated shortlist (`GET /api/v1/curated`), job dismiss (`POST/DELETE /api/v1/jobs/{id}/dismiss`), saved searches (`GET/POST/DELETE /api/v1/saved-searches`), fact-grounded cover letters (`POST /api/v1/jobs/{id}/cover-letter`, `PATCH /api/v1/cover-letters/{id}`), 12-stage application tracking, and real Overview analytics (`GET /api/v1/analytics/overview`), verified in `backend/tests/test_phase12.py` and `tests/e2e/apply_maxx.spec.ts`.
6. **Brand & Visual QA (Post-Phase 12):**
   - Typography: `--font-sans` prioritizes `'Roobert'` with `'Plus Jakarta Sans'` (Google Fonts) as the open-source geometric fallback because Roobert is a commercial typeface not bundled in the repository.
   - Editorial warm ivory (`#F8F6F2`), deep ink (`#24211E`), and burnt-orange (`#D96842`) system across landing, auth, and workspace views, with `4px` corners, zero background grids/cursive/gradients, updated `BrandMark` & `OfferLetterHero`, and enhanced `CopilotChat`.

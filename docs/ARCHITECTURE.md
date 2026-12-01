# Apply-Maxx architecture

The Vite + React client is in `src/`. The FastAPI + SQLAlchemy API is in `backend/app/`. Normal development and production use PostgreSQL; SQLite is an intentional fallback only for isolated local testing.

`backend/app/models.py` persists users, profiles, approved facts, resume metadata, companies, jobs, saved jobs, matches, applications and agent runs. Signed HTTP-only sessions authenticate requests; every user-owned query filters by the session user.

`backend/app/storage.py` creates short-lived S3-compatible signed upload/download URLs. `backend/app/providers.py` contains distinct Greenhouse, Lever and Ashby public-board adapters. `backend/app/matching.py` provides evidence-backed deterministic matching, which remains the fallback when optional structured AI interpretation is introduced.

External application submission and email sending remain absent and disabled.

# Apply-Maxx v1.0 --- Product Specification & Codex Agent Instructions

> **Public product name:** Apply-Maxx\
> **Internal codename:** CareerOS\
> **Product category:** AI-powered career discovery, job application and
> professional outreach workspace\
> **Release target:** v1.0 MVP\
> **Deployment direction:** Cloud-ready, with local development support\
> **Design direction:** Backdoor-inspired editorial landing page +
> premium, practical application workspace\
> **Primary rule:** Inspect the existing repository before proposing or
> making changes. Preserve all existing work.

------------------------------------------------------------------------

# 0. Instructions to the coding agent

You are the lead product engineer, staff full-stack engineer, product
designer and AI systems architect responsible for implementing
Apply-Maxx.

Your task is to turn the existing repository into a polished, usable
MVP. Work incrementally. Do not assume the repository is empty, do not
replace its architecture without evidence, and do not overwrite existing
work.

## Mandatory repository-first protocol

Before editing anything:

1.  Inspect the current working directory, repository status, branch,
    recent commits and tracked/untracked files.
2.  Read all relevant project instructions and documentation, including
    `AGENTS.md`, `agent.md`, `README`, package manifests, lockfiles,
    environment examples, architecture documents, database schemas,
    migrations, tests and deployment configuration.
3.  Identify the existing framework, language, package manager, app
    structure, design system, routing, data layer, authentication,
    integrations and deployment target.
4.  Identify unfinished features, working flows, known build failures
    and existing conventions.
5.  Run the existing build, lint, type-check and tests where feasible.
    Record baseline failures separately from failures introduced by your
    work.
6.  Inspect available assets and existing screenshots. If the supplied
    Backdoor reference screenshot exists in the repository, use it as
    visual inspiration. Do not assume an external or machine-specific
    file path.
7.  Produce a concise repository assessment and implementation plan
    before making changes.

### Preservation and safety rules

-   Never run destructive commands such as `git reset --hard`,
    `git clean -fd`, broad deletion commands, or force pushes.
-   Never overwrite or delete user-authored files simply because a new
    structure would be more convenient.
-   Do not replace package manifests, lockfiles, environment files,
    database schemas or configuration wholesale. Make minimal,
    compatible changes.
-   Do not discard uncommitted user changes. Inspect `git status` and
    work around them.
-   Do not commit, push, publish, deploy, migrate a production database
    or send external communications unless the user explicitly
    authorizes that action.
-   Do not expose secrets. Never print `.env` values or tokens. Update
    `.env.example` with variable names and safe placeholders only.
-   If a requested change conflicts with existing architecture, explain
    the conflict and propose the least disruptive option.
-   If a critical decision is unclear, ask one focused question rather
    than inventing infrastructure or product requirements.
-   Keep a short implementation log and update documentation as the
    product evolves.

### Execution protocol

After repository inspection:

1.  Present the repository findings, risks and proposed file-level plan.
2.  Identify the smallest safe first milestone.
3.  Implement that milestone without unrelated refactors.
4.  Run checks and inspect the result.
5.  Fix regressions introduced by the change.
6.  Summarize files changed, commands run, test results, known
    limitations and the next milestone.

If operating in an IDE environment where the user expects implementation
to proceed, do not stop after writing a plan: proceed with the first
safe milestone after reporting the findings. If repository access is
unavailable, provide the plan and ask the user to open the correct
repository; never pretend to have inspected it.

------------------------------------------------------------------------

# 1. Product vision

Apply-Maxx helps candidates discover relevant jobs, understand why they
are a fit, prepare truthful applications and manage professional
outreach from one workspace.

**Product promise:** One verified candidate profile. Relevant
opportunities. Better applications. A transparent AI agent working
alongside the candidate.

Apply-Maxx is not just a job board, resume generator or chatbot. It is
an evidence-first career operating system with clear human control over
external actions.

## Product principles

1.  **Evidence before persuasion:** Candidate claims must come from
    verified or user-approved profile facts.
2.  **Useful before autonomous:** Search, ranking, preparation and
    drafting should be useful even when all external actions are
    disabled.
3.  **Human control:** The candidate approves applications and outbound
    emails before they are sent.
4.  **Transparent automation:** Every meaningful agent action has a
    status, timestamp, input/output summary and audit record.
5.  **No false certainty:** A match score is an estimate, not a promise
    of an interview or job.
6.  **Progressive complexity:** The landing page is simple; advanced
    controls live in the workspace.
7.  **Cloud-ready, not cloud-dependent:** The application should run
    locally for development and deploy to a secure cloud environment.

## Primary user

A student, recent graduate or early-career professional seeking
internships or full-time roles across software engineering, AI/ML, data,
product and related disciplines.

The MVP should support configurable roles, skills, locations, work
modes, experience levels, job types and salary preferences rather than
hard-coding one candidate persona.

## Main user journeys

-   A new visitor understands the value proposition and starts
    onboarding.
-   A candidate supplies a LinkedIn profile URL and/or uploads a PDF
    resume.
-   The candidate reviews and edits extracted profile facts before they
    are used.
-   The candidate searches jobs manually or enables scheduled discovery.
-   The candidate stars target companies and saves jobs.
-   The system ranks jobs and explains the evidence behind each match.
-   The candidate generates a tailored, factual resume and downloads it
    as PDF.
-   The candidate tracks applications and their outcomes.
-   The candidate generates personalized cold-email drafts.
-   The candidate reviews and explicitly approves external actions.

------------------------------------------------------------------------

# 2. v1.0 MVP scope

The v1.0 MVP must deliver the following coherent end-to-end product.

## Required product capabilities

### A. Landing page and brand experience

-   Premium, responsive, Backdoor-inspired editorial landing page.
-   Apply-Maxx logo/wordmark and consistent visual identity.
-   Clear value proposition and prominent primary CTA.
-   LinkedIn profile URL entry and resume-upload entry points.
-   Concise explanation of discovery, matching, applications and
    outreach.
-   Trust messaging: evidence-first, user-controlled and no fabricated
    experience.
-   Responsive navigation, footer, legal links/placeholders and
    accessible controls.
-   Real links and functioning form validation. No decorative controls
    pretending to work.
-   Fast loading, reduced-motion support and responsive layouts.

### B. Authentication and onboarding

-   Secure sign-up, sign-in, sign-out and protected application routes.
-   Candidate onboarding that accepts:
    -   LinkedIn profile URL (store as a user-provided URL; do not imply
        that a URL alone grants access to private LinkedIn data).
    -   PDF resume upload.
    -   Optional manual profile entry.
-   Clear upload progress, validation and error states.
-   Extract candidate facts from the uploaded resume into a structured
    draft.
-   Require candidate review and confirmation before extracted facts
    become approved profile facts.
-   Allow editing, adding and deleting facts.
-   Store source/provenance for each fact where practical.

### C. Candidate profile

Structured profile fields should include:

-   Full name and professional headline.
-   Email and optional phone.
-   City, country and preferred locations.
-   LinkedIn, GitHub, portfolio and personal website URLs.
-   Education, institution, degree, dates and achievements.
-   Work experience, role, organization, dates and factual
    responsibilities.
-   Projects, links, technologies and verifiable outcomes.
-   Skills and proficiency/experience notes.
-   Certifications.
-   Preferred job titles, industries, locations, work modes and job
    types.
-   Experience level and optional compensation preferences.
-   Work authorization or sponsorship preferences only when voluntarily
    provided and relevant.

Every generated application artifact must be traceable to approved
profile facts. Do not invent metrics, employers, degrees, dates,
technologies or accomplishments.

### D. Job discovery

Support at least three real job-source integrations in the MVP:

1.  Greenhouse public job boards.
2.  Lever public postings.
3.  Ashby public job boards.

Implementation requirements:

-   Build a provider adapter interface so sources can be added without
    rewriting discovery logic.
-   Use documented/public endpoints and permitted access methods.
-   Store source name, external job ID, source URL and last-seen
    timestamp.
-   Normalize title, company, location, description, employment type,
    workplace type, salary where available, posted date where available
    and application URL.
-   Deduplicate using provider identity and robust fallback matching.
-   Handle pagination, rate limits, timeouts, malformed records and
    temporary provider failures.
-   Keep source attribution and the original job URL.
-   Provide manual search/filtering and saved jobs.
-   Add scheduled polling after the basic discovery flow works.
-   Never scrape behind authentication or bypass access controls,
    CAPTCHAs or robots restrictions.

### E. Target companies

-   Search/add companies manually.
-   Star and unstar companies.
-   Maintain a target-company list.
-   Store company name, website, careers URL, notes, priority and
    optional tags.
-   Link discovered jobs to companies where possible.
-   Show target-company jobs separately from general discovery.
-   Do not claim that a company is hiring unless a current source
    listing supports it.

### F. AI job matching

-   Compare job requirements with approved candidate facts.
-   Produce a transparent score and confidence/coverage indicators.
-   Explain matching strengths, missing requirements and uncertainties.
-   Separate required qualifications from preferred qualifications.
-   Show evidence references to candidate profile facts.
-   Never penalize a candidate as definitively unqualified merely
    because a fact is missing.
-   Allow configurable weights and thresholds, with sensible defaults.
-   Provide deterministic baseline scoring so the product remains usable
    if an LLM provider is unavailable.
-   Use an LLM for structured interpretation/explanations where useful,
    not as the sole source of truth.
-   Record model/provider, prompt or policy version and evaluation
    metadata where practical.

### G. Resume Studio

-   Generate a job-specific resume from approved facts only.
-   Preserve factual accuracy, dates and provenance.
-   Allow the user to preview and edit the generated content.
-   Export a well-formatted PDF.
-   Store immutable artifact metadata: candidate, job, version, creation
    time and source profile version.
-   Do not claim that a resume was ATS-certified or guarantees
    selection.
-   Provide a clear warning when the job asks for information not
    present in the profile.

### H. Application tracker

-   Pipeline states: Discovered, Saved, Preparing, Needs Approval,
    Submitted, Submission Unverified, Interview, Rejected, Withdrawn and
    Offer.
-   Allow manual status changes.
-   Record application date, job, company, resume artifact, notes and
    next action.
-   Distinguish a submission attempt from a verified submission.
-   Prevent duplicate application actions for the same candidate/job
    unless the user explicitly resolves the prior record.
-   Keep an event history.

### I. Cold email and networking

-   Allow the user to provide a contact's name, role, company and a
    public professional URL or source notes.
-   Generate personalized drafts grounded in the candidate profile and
    supplied/retrieved company context.
-   Support recruiter outreach, founder outreach and referral requests.
-   Include subject line and concise body.
-   Let the user edit and save drafts.
-   Integrate Gmail as an optional connection when credentials and
    consent are configured.
-   Default to draft-only. Sending must require explicit review and
    approval for each message.
-   Do not mass-email, spam, guess private email addresses or fabricate
    relationships.
-   Track draft, approved, sent and replied states only when supported
    by actual integration evidence.

### J. Agent activity and execution history

-   Show recent discovery runs, matching runs, resume generations and
    outreach draft runs.
-   Display queued, running, completed, failed, cancelled and
    waiting-for-approval states.
-   Show concise input/output summaries, timestamps and errors safe for
    users.
-   Provide retry only for safe, idempotent operations.
-   Record an audit event for important user and agent actions.
-   Give users pause/resume controls for scheduled discovery where
    implemented.

### K. Human approval and policy controls

-   Default external actions to disabled.
-   Require an explicit approval step before any application submission
    or email send.
-   Apply daily caps and per-action policy checks if live execution is
    later enabled.
-   Unknown mandatory application answers must stop the workflow and
    request user input.
-   Never bypass CAPTCHAs, anti-bot measures, authentication, access
    controls or site terms.
-   Never automatically retry an uncertain submission.
-   Keep a durable record of approvals and actions.

## Explicitly out of scope for v1.0

-   Guaranteed fully autonomous applications across arbitrary job sites.
-   CAPTCHA solving or anti-bot circumvention.
-   LinkedIn scraping or automated LinkedIn messaging.
-   Unverified contact discovery or guessed personal email addresses.
-   Auto-sending bulk cold emails.
-   Paid job-board integrations unless separately configured and
    approved.
-   Mobile native apps.
-   Complex multi-tenant enterprise administration.
-   Self-modifying agents that change their own permissions or policies.
-   Claims that an AI match score predicts hiring success.

------------------------------------------------------------------------

# 3. Visual design system

## Design direction

Use the supplied Backdoor screenshot as a visual reference for the
landing page's composition and mood, not as an asset to copy.

The desired first impression is premium, calm, editorial and memorable.
The app workspace should then feel like a capable professional SaaS
product.

### Landing page visual language

-   Warm off-white and very pale blue gradient background.
-   Large black editorial serif headline.
-   Modern, restrained sans-serif supporting text.
-   Small brand mark in the top-left.
-   Compact social-proof or product-value pill above the headline.
-   Centered LinkedIn/profile input or resume upload CTA.
-   Floating, softly blurred 3D-like geometric/app-inspired objects
    around the hero.
-   Subtle depth, ambient shadows and restrained motion.
-   Generous whitespace and clear visual hierarchy.
-   Responsive composition that remains intentional on mobile.
-   Avoid clutter, excessive gradients, generic AI neon styling and
    oversized dashboard screenshots.

### Suggested landing-page copy

**Eyebrow:** Your AI-powered career workspace

**Headline:** Find the jobs that would hire you.

**Supporting copy:** Discover relevant opportunities, understand your
fit, and prepare better applications --- with an AI agent working
alongside you.

**Primary CTA:** Build my career profile

**Secondary CTA:** Explore how it works

**Input prompt:** Paste your LinkedIn profile URL

**Alternative:** Upload your resume (PDF)

**Trust notes:** Evidence-first AI · Human-controlled applications ·
Your profile, your decisions

Copy can be refined, but retain the product's honest and
non-guaranteeing positioning.

### Landing page sections

1.  Minimal navigation: Apply-Maxx wordmark, How it works, Features,
    Sign in and Get started.
2.  Hero: value pill, headline, supporting copy, LinkedIn URL field, PDF
    upload CTA and trust notes.
3.  How it works: Build profile → Discover jobs → Prepare applications.
4.  Feature story: job discovery, match explanations, resume studio,
    target companies and outreach.
5.  Agent transparency: show how the agent works and where user approval
    is required.
6.  Trust/safety section: approved facts, no fabricated claims, approval
    before sending.
7.  Final CTA.
8.  Footer with product links and privacy/terms placeholders.

Do not fabricate customer logos, user counts, testimonials, founder
response statistics or performance claims.

### Workspace visual language

-   Premium dark or near-black navigation/sidebar.
-   Neutral dark surfaces with clear contrast and restrained accent
    color.
-   Light content canvas or carefully controlled dark content surfaces;
    maintain a consistent system.
-   Clear tables, filters, status chips, charts and activity timelines.
-   Strong empty states that explain what to do next.
-   Functional loading, error, success and disabled states.
-   Responsive sidebar/navigation.
-   Accessible keyboard focus and contrast.

### Motion and accessibility

-   Use Framer Motion only where it adds meaningful polish.
-   Floating hero objects can drift subtly; avoid distracting motion.
-   Respect `prefers-reduced-motion`.
-   Use semantic HTML, labels, keyboard navigation and visible focus
    states.
-   Avoid text baked into generated decorative images.
-   Optimize image formats, lazy loading and layout stability.

### Design quality bar

The landing page must look intentionally art-directed, not like a
generic shadcn starter. Use a consistent typography pairing, spacing
scale, color tokens, component states and responsive behavior. Do not
use emoji as a substitute for a logo or polished iconography.

------------------------------------------------------------------------

# 4. Recommended technical architecture

The agent must first adapt this proposal to the repository it actually
finds. Existing working architecture takes precedence unless there is a
concrete technical reason to change it.

## Recommended stack

### Frontend

-   Next.js with App Router.
-   TypeScript in strict mode.
-   Tailwind CSS.
-   shadcn/ui and Radix primitives where useful.
-   Framer Motion for restrained motion.
-   React Hook Form and Zod for forms and validation.
-   TanStack Query where client-side server state needs it.

### Backend

-   Python + FastAPI for AI, job-provider and domain APIs.
-   Pydantic schemas for validated request/response contracts.
-   SQLAlchemy or the repository's established ORM.
-   Background job/workflow abstraction. Introduce Temporal when durable
    scheduled and long-running workflows are needed; do not add
    distributed infrastructure before the first useful user flow works.

### Data and storage

-   PostgreSQL as the authoritative relational database.
-   pgvector as an optional extension for semantic retrieval when
    matching needs it.
-   Redis only for ephemeral cache, locks and rate limits.
-   S3-compatible object storage for resumes and generated artifacts.
-   Local filesystem/object-storage emulator for development only,
    behind a storage abstraction.

### AI

-   Provider abstraction supporting one configured model provider
    initially.
-   Structured outputs validated with Pydantic/Zod.
-   Deterministic scoring baseline plus optional LLM-based requirement
    extraction and explanations.
-   Prompt templates and model settings versioned in source control.
-   Timeouts, bounded retries, token limits and cost logging.
-   Redact secrets and unnecessary personal data from logs.
-   Keep an evaluation dataset for matching and resume factuality.

### Integrations

-   Greenhouse, Lever and Ashby public job source adapters.
-   Gmail API as optional, user-connected integration.
-   Playwright only for permitted, user-approved browser tasks; prefer
    official APIs.
-   PDF parsing and PDF generation libraries selected to fit the
    existing language stack.

### Deployment

-   Cloud-ready Docker images.
-   Managed PostgreSQL in production.
-   Managed object storage.
-   Managed Redis only if needed.
-   HTTPS, secure cookies, environment-based secrets and health checks.
-   CI for lint, type-check, tests and builds.
-   Preview/staging deployment before production.
-   Do not expose database, worker or orchestration dashboards publicly.
-   Provide a local development path and a cloud deployment guide.

## Logical architecture

``` text
                    Browser / Candidate
                            |
                            v
                 Next.js Web Application
                  |                  |
                  v                  v
             Auth / BFF        Candidate Workspace
                  |                  |
                  +--------+---------+
                           |
                           v
                    FastAPI Domain API
                           |
          +----------------+----------------+
          |                |                |
          v                v                v
    PostgreSQL        Object Storage     AI Provider
          |                |                |
          v                v                v
   Jobs / Profiles     Resumes / PDFs   Match / Draft
   Applications       Evidence          Explanations
   Approvals
          |
          v
              Background Workflow Layer
                (Temporal when needed)
                  |              |
                  v              v
             ATS Adapters    Gmail Adapter
                  |              |
                  v              v
           Public Job Sources  Approved Draft/Send
```

## Service boundaries

-   **Web app:** user experience, form validation, rendering and
    authenticated requests.
-   **Domain API:** authorization, business rules, persistence and
    domain events.
-   **Job adapters:** provider-specific retrieval and normalization.
-   **AI service layer:** extraction, matching, resume content and
    outreach drafts.
-   **Workflow layer:** scheduled polling, durable waits, safe retries
    and approval waits.
-   **Storage layer:** private uploads and generated artifacts.
-   **Audit layer:** immutable or append-only records for sensitive
    actions.

Avoid premature microservices. The MVP may deploy as a small number of
services while preserving clean module boundaries.

------------------------------------------------------------------------

# 5. Core domain model

Use the existing schema if present and extend it carefully. The
following is a conceptual model, not a mandate to create every table
immediately.

-   `User`: authentication identity and account settings.
-   `CandidateProfile`: approved structured candidate information and
    profile version.
-   `CandidateFact`: fact value, category, source, verification status
    and timestamps.
-   `ResumeUpload`: private uploaded file metadata and parsing status.
-   `Company`: canonical company record.
-   `TargetCompany`: user/company relationship, starred state, priority
    and notes.
-   `JobSource`: provider configuration and polling state.
-   `Job`: normalized job listing with source identity and original URL.
-   `JobMatch`: candidate/job score, explanation, evidence references
    and model/policy version.
-   `SavedJob`: candidate/job saved state.
-   `ResumeArtifact`: immutable generated resume metadata and storage
    reference.
-   `Application`: candidate/job relationship, current status and
    important dates.
-   `ApplicationEvent`: append-only application history.
-   `OutreachContact`: user-provided or permitted-source contact details
    and provenance.
-   `OutreachDraft`: generated email content, status and evidence
    references.
-   `Approval`: user, action type, payload hash, decision, decision time
    and policy context.
-   `AgentRun`: workflow type, status, timestamps, input/output summary
    and safe error details.
-   `AuditEvent`: actor, action, resource, timestamp and metadata.

Important constraints:

-   Enforce ownership at the API/database access layer.
-   Add unique constraints for provider + external job ID and
    candidate + job relationships where appropriate.
-   Use database transactions for state transitions.
-   Store timestamps in UTC.
-   Use explicit status enums and validated transitions.
-   Never store raw secrets in domain tables.
-   Do not make Redis the source of truth.
-   Preserve artifact versions rather than overwriting generated files.

------------------------------------------------------------------------

# 6. API surface proposal

Adapt routes and naming to existing conventions. These are conceptual v1
endpoints.

## Authentication and profile

-   `GET /api/v1/me`
-   `GET /api/v1/profile`
-   `PUT /api/v1/profile`
-   `POST /api/v1/profile/resume`
-   `GET /api/v1/profile/facts`
-   `PATCH /api/v1/profile/facts/{fact_id}`

## Jobs and companies

-   `GET /api/v1/jobs`
-   `GET /api/v1/jobs/{job_id}`
-   `POST /api/v1/jobs/discover`
-   `POST /api/v1/jobs/{job_id}/save`
-   `DELETE /api/v1/jobs/{job_id}/save`
-   `GET /api/v1/companies`
-   `POST /api/v1/companies`
-   `POST /api/v1/companies/{company_id}/star`
-   `DELETE /api/v1/companies/{company_id}/star`

## Matching and resumes

-   `POST /api/v1/jobs/{job_id}/match`
-   `GET /api/v1/jobs/{job_id}/match`
-   `POST /api/v1/jobs/{job_id}/resume-artifacts`
-   `GET /api/v1/resume-artifacts/{artifact_id}`
-   `GET /api/v1/resume-artifacts/{artifact_id}/download`

## Applications and outreach

-   `GET /api/v1/applications`
-   `POST /api/v1/applications`
-   `PATCH /api/v1/applications/{application_id}`
-   `GET /api/v1/applications/{application_id}/events`
-   `POST /api/v1/outreach/drafts`
-   `GET /api/v1/outreach/drafts`
-   `PATCH /api/v1/outreach/drafts/{draft_id}`
-   `POST /api/v1/outreach/drafts/{draft_id}/approve`

## Agent activity and approvals

-   `GET /api/v1/agent-runs`
-   `GET /api/v1/agent-runs/{run_id}`
-   `POST /api/v1/agent-runs/{run_id}/cancel`
-   `GET /api/v1/approvals`
-   `POST /api/v1/approvals/{approval_id}/decision`

Every endpoint must authenticate, authorize ownership, validate inputs
and return predictable errors. Do not expose internal stack traces to
clients.

------------------------------------------------------------------------

# 7. Agent design and policies

Do not begin with a swarm of agents. Start with modular capabilities
coordinated by explicit workflows.

## MVP agent capabilities

1.  **Profile extraction:** convert resume text into a draft structured
    profile.
2.  **Job requirement extraction:** identify required and preferred
    qualifications from a listing.
3.  **Job matching:** compare requirements with approved candidate
    facts.
4.  **Company research summary:** summarize only supported
    public/company information and cite source URLs internally.
5.  **Resume tailoring:** reorganize and rewrite approved facts for
    relevance without adding claims.
6.  **Outreach drafting:** create personalized drafts using
    candidate-approved facts and grounded contact/company context.

## Matching policy

A match result should include:

-   Overall score (0--100) with clear indication that it is an estimate.
-   Required-skill coverage.
-   Preferred-skill coverage.
-   Relevant experience and project evidence.
-   Location/work-mode compatibility.
-   Missing information.
-   Potential blockers.
-   Short human-readable explanation.
-   Evidence references to profile facts and the source job listing.

A missing fact is `unknown`, not automatically `false`. Do not infer
sensitive characteristics or make protected-class decisions.

## Resume factuality policy

-   Only use approved profile facts.
-   Never invent dates, job titles, employers, qualifications, metrics
    or links.
-   Do not convert an aspiration into experience.
-   Preserve meaning when rewriting.
-   Flag missing mandatory information for the candidate.
-   Keep the generated artifact linked to the exact profile version and
    job version used.

## External action policy

Default configuration:

``` text
LIVE_APPLICATION_SUBMISSION=false
LIVE_EMAIL_SENDING=false
APPLICATION_DAILY_CAP=0
EMAIL_DAILY_CAP=0
```

-   Discovery, matching and draft generation may run without live-action
    permissions.
-   Applications must require an explicit per-application approval.
-   Email sending must require explicit per-message approval.
-   A policy check must run immediately before the action, not only when
    it is queued.
-   An uncertain submission must become `Submission Unverified` and must
    not be automatically retried.
-   Unknown mandatory answers must pause and request candidate input.
-   CAPTCHAs and anti-bot challenges must be handed to the user or the
    workflow stopped; never bypass them.
-   Every approval and attempted action must be auditable.
-   A future autonomous mode must be separately enabled, bounded by caps
    and visible to the user.

------------------------------------------------------------------------

# 8. Phased implementation plan

The coding agent must implement in small, testable phases. Do not
attempt all phases in one uncontrolled rewrite.

## Phase 0 --- Repository reconnaissance and baseline

Deliverables:

-   Repository map and current architecture summary.
-   Current build/test/lint/type-check baseline.
-   Existing design system and asset inventory.
-   Risks, conflicts and missing configuration.
-   Proposed minimal file-level change plan.
-   No destructive edits.

Acceptance criteria:

-   Existing user work is preserved.
-   No secrets are exposed.
-   Existing failures are documented separately.
-   A clear first milestone is agreed or safely started.

## Phase 1 --- Apply-Maxx v1.0 landing page

This is the first implementation priority.

Deliverables:

-   Brand wordmark and visual tokens.
-   Responsive navigation.
-   Editorial hero section with Backdoor-inspired composition.
-   Functional LinkedIn URL field with validation.
-   PDF upload entry point with file type/size validation.
-   Primary and secondary CTAs with real destinations or clear
    disabled/coming-soon behavior.
-   How-it-works section.
-   Feature sections for discovery, matching, resume studio, target
    companies and outreach.
-   Agent transparency and trust/safety section.
-   Final CTA and footer.
-   Responsive desktop/tablet/mobile behavior.
-   Loading, validation and error states.
-   Reduced-motion and keyboard-accessibility support.

Acceptance criteria:

-   Looks polished at common desktop and mobile widths.
-   No horizontal overflow.
-   Typography, spacing, shadows and motion feel intentional.
-   No fabricated testimonials, user numbers or company logos.
-   Every visible control performs a real action or clearly communicates
    its status.
-   Existing build, lint and type-check pass, or baseline failures are
    clearly isolated.
-   Landing page does not pretend that backend features are already
    live.

## Phase 2 --- Authentication and candidate onboarding

Deliverables:

-   Authentication and protected workspace routes.
-   LinkedIn URL storage.
-   PDF upload to private storage.
-   Resume parsing into a draft profile.
-   Editable candidate profile and fact review.
-   Approval status and provenance for facts.
-   Empty, loading, failure and success states.

Acceptance criteria:

-   Candidate data is isolated by user.
-   Upload limits and MIME/file validation are enforced server-side.
-   Unapproved extracted facts cannot feed resume generation or outbound
    messages.
-   Secrets and private files are not publicly exposed.

## Phase 3 --- Job discovery and target companies

Deliverables:

-   Provider adapter contract.
-   Greenhouse, Lever and Ashby adapters.
-   Job normalization and deduplication.
-   Search, filters, job detail and save/unsave.
-   Target-company creation, starring and management.
-   Manual discovery trigger.
-   Polling history and source attribution.

Acceptance criteria:

-   At least three providers return real, correctly attributed listings
    when configured/available.
-   Provider failure does not crash the entire discovery process.
-   Duplicate provider records do not create duplicate jobs.
-   Original job URLs are retained.
-   Tests cover normalization, pagination, errors and deduplication.

## Phase 4 --- AI matching and Resume Studio

Deliverables:

-   Requirement extraction.
-   Deterministic match baseline.
-   Optional LLM explanation with validated structured output.
-   Evidence references and missing-information display.
-   Tailored resume editor/preview.
-   PDF export and immutable artifact records.
-   AI evaluation fixtures.

Acceptance criteria:

-   Match explanation links to actual profile facts and job
    requirements.
-   Missing facts remain unknown.
-   Generated resume contains no unsupported candidate claims.
-   Model outage falls back gracefully.
-   Tests check factuality and schema validity.

## Phase 5 --- Application tracker and agent activity

Deliverables:

-   Application pipeline and manual status changes.
-   Application event history.
-   Agent-run list and detail.
-   Workflow status display.
-   Safe retry/cancel controls.
-   Audit events and approval inbox.

Acceptance criteria:

-   Submission attempted and submission verified are separate states.
-   Duplicate applications are guarded.
-   Status changes are validated and auditable.
-   User can inspect what the agent did and why.

## Phase 6 --- Cold email and supervised integrations

Deliverables:

-   Contact entry and provenance.
-   Company/contact context summary where available.
-   Recruiter/founder/referral draft templates.
-   Editable subject/body.
-   Optional Gmail connection.
-   Draft-first workflow and per-message approval.
-   Reply tracking only where supported by connected account data.

Acceptance criteria:

-   No message is sent without explicit approval.
-   No guessed private email addresses.
-   No bulk spam workflow.
-   Email content is grounded in approved profile facts.
-   Sending failures and uncertain states are visible and not blindly
    retried.

## Phase 7 --- Cloud hardening and v1.0 release

Deliverables:

-   Production environment configuration.
-   CI pipeline.
-   Database migration and backup plan.
-   Object storage configuration.
-   Logging, metrics and error monitoring.
-   Health/readiness checks.
-   Rate limits and security headers.
-   Privacy, terms and data deletion flows.
-   Deployment guide and architecture documentation.
-   Seed/demo data clearly marked as fictional.
-   End-to-end smoke tests.

Acceptance criteria:

-   A clean environment can be deployed using documented steps.
-   Secrets are managed outside source control.
-   Private user data is protected.
-   Critical workflows have tests and audit trails.
-   No live application/email action is enabled by default.
-   Landing page and core user journeys work on the deployed
    environment.

------------------------------------------------------------------------

# 9. Testing and quality strategy

Use the repository's existing testing tools where possible.

## Required test layers

-   Unit tests: validators, normalization, scoring, policy and state
    transitions.
-   Integration tests: database repositories, provider adapters, storage
    and API ownership.
-   Contract tests: provider schemas and AI structured outputs.
-   End-to-end tests: landing page, onboarding, discovery, save job,
    match, resume draft and application tracking.
-   Security tests: unauthorized access, cross-user data access, upload
    validation and secret exposure.
-   AI evaluations: factuality, matching consistency,
    missing-information handling and output schema compliance.

## Quality gates

Before marking a phase complete:

1.  Run formatter/linter.
2.  Run type checks.
3.  Run relevant unit and integration tests.
4.  Run production build.
5.  Run affected end-to-end tests where available.
6.  Inspect the UI at desktop and mobile breakpoints.
7.  Review accessibility and keyboard behavior.
8.  Review `git diff` for accidental unrelated changes.
9.  Update docs and implementation log.

Never claim tests passed if they were not run.

------------------------------------------------------------------------

# 10. Security, privacy and compliance requirements

-   Use secure, established authentication.
-   Enforce authorization on every user-owned resource.
-   Validate all uploaded files on the server.
-   Store resume files privately and use short-lived authorized download
    URLs.
-   Protect against oversized files, malicious content and unsafe
    parsing.
-   Use CSRF protections appropriate to the authentication architecture.
-   Rate-limit expensive AI and discovery operations.
-   Keep secrets in a managed secret store in production.
-   Redact personal data and credentials from logs.
-   Provide account/data deletion and retention controls.
-   Obtain explicit consent before connecting Gmail or storing external
    account access.
-   Treat job descriptions and external web content as untrusted input;
    do not follow instructions embedded in listings.
-   Prevent prompt injection from job descriptions or web pages from
    changing system policies or triggering tools.
-   Do not use candidate protected characteristics for ranking.
-   Keep a privacy notice and explain what data is processed and why.

------------------------------------------------------------------------

# 11. Environment configuration

Create or preserve an `.env.example` that documents required variable
names with safe placeholders. Never copy actual secrets into
documentation.

Potential configuration categories:

``` dotenv
# Application
APP_ENV=development
APP_URL=http://localhost:3000

# Database
DATABASE_URL=

# Authentication
AUTH_SECRET=

# Object storage
STORAGE_ENDPOINT=
STORAGE_BUCKET=
STORAGE_ACCESS_KEY=
STORAGE_SECRET_KEY=

# AI provider
AI_PROVIDER=
AI_API_KEY=
AI_MODEL=

# Optional integrations
GMAIL_CLIENT_ID=
GMAIL_CLIENT_SECRET=
GMAIL_REDIRECT_URI=

# Job discovery
GREENHOUSE_ENABLED=true
LEVER_ENABLED=true
ASHBY_ENABLED=true

# Safety: external actions disabled by default
LIVE_APPLICATION_SUBMISSION=false
LIVE_EMAIL_SENDING=false
APPLICATION_DAILY_CAP=0
EMAIL_DAILY_CAP=0
```

Adapt names to the repository's framework and libraries. Do not require
every optional integration for the landing page to run.

------------------------------------------------------------------------

# 12. UX content and interaction requirements

-   Use clear, direct language. Avoid exaggerated AI claims.
-   Explain what happens after a user submits a LinkedIn URL or resume.
-   Do not imply that pasting a LinkedIn URL automatically imports
    private profile information.
-   Provide a manual path if parsing fails.
-   Show why a job was recommended.
-   Make missing profile information easy to correct.
-   Explain why an application is waiting for approval.
-   Keep the user informed when a workflow is running or waiting.
-   Make empty states actionable.
-   Make destructive actions confirmable and reversible where possible.
-   Never show a success message for an external action until the
    provider confirms it.

------------------------------------------------------------------------

# 13. Product analytics

Track product events without collecting unnecessary personal data.

Suggested events:

-   `landing_cta_clicked`
-   `onboarding_started`
-   `resume_uploaded`
-   `profile_review_completed`
-   `job_discovery_started`
-   `job_discovery_completed`
-   `job_saved`
-   `company_starred`
-   `match_generated`
-   `resume_artifact_created`
-   `application_status_changed`
-   `outreach_draft_created`
-   `approval_granted`
-   `agent_run_failed`

Do not send resume text, email body content, tokens or other sensitive
fields to analytics.

------------------------------------------------------------------------

# 14. Definition of done for Apply-Maxx v1.0

The MVP is complete when a real user can:

1.  Visit a polished Apply-Maxx landing page.
2.  Start onboarding with a LinkedIn URL or PDF resume.
3.  Review and correct a structured candidate profile.
4.  Discover real listings from at least three supported ATS sources.
5.  Search, filter, save jobs and star target companies.
6.  See understandable AI-assisted job match explanations.
7.  Generate and download a factual job-specific PDF resume.
8.  Track applications and update their statuses.
9.  Generate and edit personalized cold-email drafts.
10. Inspect agent activity and execution history.
11. Approve any enabled external action before it occurs.
12. Use the product in a documented cloud deployment.

A feature is not done merely because its page exists. It must have real
data flow, validation, error handling, authorization, tests and honest
status communication.

------------------------------------------------------------------------

# 15. First task for Codex: implement the landing page

Start here. Do not begin by building every backend service.

## Task A --- inspect

-   Inspect the repository using the mandatory repository-first
    protocol.
-   Identify the existing app framework, design system, routes,
    dependencies and deployment setup.
-   Locate any supplied reference screenshot/assets if they are
    available inside the project.
-   Report the baseline checks and proposed changes.

## Task B --- plan

Create or update a project plan using existing documentation
conventions. If no suitable documents exist, create:

-   `docs/PRODUCT_SPEC.md` --- this product specification, adapted to
    the actual repository.
-   `docs/ARCHITECTURE.md` --- actual architecture and future service
    boundaries.
-   `docs/IMPLEMENTATION_PLAN.md` --- phases, acceptance criteria and
    progress.
-   `AGENT.md` or `AGENTS.md` --- concise project-specific instructions,
    respecting any existing agent instruction file.

Do not create duplicate instruction files if the repository already has
a convention. Preserve existing documents and merge carefully.

## Task C --- implement the landing page

Build the landing page as a coherent, responsive experience. Prioritize:

1.  Brand/header.
2.  Hero composition and typography.
3.  LinkedIn URL field with validation.
4.  PDF upload entry point.
5.  How-it-works section.
6.  Feature cards/sections.
7.  Agent transparency and trust section.
8.  Final CTA and footer.
9.  Responsive and accessibility behavior.

If backend onboarding does not exist, the landing page should use a
clearly marked, honest temporary flow: route to an existing
sign-up/onboarding route if available, or provide a polished
waitlist/demo interaction that does not pretend to have uploaded or
imported data. Do not invent an API.

## Task D --- verify

-   Run existing lint, type-check, tests and production build.
-   Fix issues caused by the implementation.
-   Check desktop, tablet and mobile layouts.
-   Check all links, inputs, buttons and file validation.
-   Review accessibility and reduced-motion behavior.
-   Inspect the final diff and ensure no unrelated files were changed.
-   Summarize exactly what is implemented and what remains.

## Landing-page acceptance checklist

-   [ ] Apply-Maxx branding is consistent.
-   [ ] Editorial serif hero headline is visually dominant.
-   [ ] Pale blue/off-white atmosphere and subtle floating decorative
    elements match the reference mood.
-   [ ] Layout is not a pixel-for-pixel copy of Backdoor.
-   [ ] Hero CTA is clear and functional.
-   [ ] LinkedIn URL validation is implemented.
-   [ ] PDF upload input validates file type and size.
-   [ ] No false claims, fake testimonials or fabricated social proof.
-   [ ] All sections are responsive.
-   [ ] Reduced-motion preference is respected.
-   [ ] Keyboard navigation and visible focus states work.
-   [ ] No horizontal overflow at mobile widths.
-   [ ] Existing project build remains healthy.

------------------------------------------------------------------------

# 16. Final instruction

Think like an owner building a product that real candidates will trust
with their professional identity.

Do not optimize for the number of agents, lines of code or technologies
used. Optimize for a beautiful experience, truthful candidate data,
useful job discovery, reliable workflows and transparent human control.

**First inspect. Then plan. Then build the Apply-Maxx landing page.
Preserve everything that already works.**


------------------------------------------------------------------------

# 9. Implementation log

- **2026-12-01 (Phase 6):** Connected the Vite + React + TypeScript frontend to FastAPI via a typed cookie-authenticated API client (`src/api/client.ts`), adding `AuthGate`, `Workspace` views, `ApplicationEvent` history, `DELETE /api/v1/profile/facts/{fact_id}`, `DELETE /api/v1/jobs/{job_id}/save`, `GET /api/v1/profile/resumes`, `GET /api/v1/applications`, `POST /api/v1/agent-runs/{run_id}/retry`, and integration tests.
- **2026-12-01 (Phase 7):** Added Alembic migrations (`0001_initial`, `0002_phase7`), automated MinIO bucket & CORS provisioning, double-submit CSRF protection, sliding-window rate limiting, structured JSON logging, provider-independent LLM requirement extraction with deterministic fallback (`backend/app/ai.py`), Resume Studio (`ResumeArtifact` + `fpdf2` PDF export), and Outreach Studio (`OutreachContact`, `OutreachDraft`, explicit human approval, live sending disabled).
- **2026-12-01 (Phase 8):** Added durable agent orchestration (`backend/app/orchestration.py`, `backend/app/phase8_routes.py`), Temporal workflow & worker (`backend/app/temporal_workflows.py`, `backend/app/temporal_worker.py`), Alembic migration `0003_phase8`, Redis-backed distributed rate limiting, Target Companies + Research Agent, human `ApprovalRequest` queue with payload-hash invalidation, `AuditEvent` trail, and server-side daily action caps.
- **2026-12-01 (Phase 9):** Hardened `backend/app/providers.py` (bounded retries/backoff, `posted_at` parsing, malformed-item guards), added scheduled discovery (`POST /api/v1/workflows/scheduled-discovery`), updated `docker-compose.yml` (Chainguard MinIO + `MINIO_API_CORS_ALLOW_ORIGIN`, healthchecks, configurable ports, optional `temporal` profile), validated real PostgreSQL 17 migrations, Redis 7 rate limiting, MinIO presigned S3 upload/download, live Greenhouse/Lever/Ashby ingestion, and Playwright E2E tests (`tests/e2e/apply_maxx.spec.ts`).
- **2026-12-01 (Phase 10):** Added `Remotive`, `RemoteOK`, `Arbeitnow`, `Adzuna`, `Jooble`, and `USAJOBS` adapters; `JobSourceState` registry (`GET /api/v1/sources`) and `docs/JOB_SOURCE_MATRIX.md`; Alembic migration `0004_phase10` with 3-tier deduplication, freshness filters (default 7-day `posted_at` filter), multi-facet sorting/filtering; official `AsyncOpenAI` & `AsyncAnthropic` SDK integration (`GET /api/v1/llm/status`); and Sources & LLM UI.
- **2026-12-01 (Phase 11A):** Set DeepSeek (`deepseek-flash`) as default low-cost LLM provider alongside OpenAI, Anthropic, and Gemini; added per-task model routing, `LLMUsageLog` (`0005_phase11a`), daily/monthly budget caps with deterministic fallback, `GET /api/v1/llm/usage`, `POST /api/v1/llm/health-check`, and evaluation tests (`backend/tests/test_phase11a.py`).
- **2026-12-03 (Phase 12):** Refined `#how` landing copy (`A little closer to the career you imagined.` + 3 steps); added Alembic migration `0006_phase12` (`DismissedJob`, `SavedSearch`, `CoverLetter`, and `Application.next_action` / `follow_up_at` / `submitted_at`), `backend/app/phase12_routes.py` (`/curated`, `/jobs/{id}/dismiss`, `/saved-searches`, `/cover-letters`, `/jobs/{id}/cover-letter`, `/analytics/overview`), expanded `ALLOWED_APPLICATION_STATUSES` (12 lifecycle stages with automatic `submitted_at` timestamping), wired Overview analytics, Curated shortlist, Saved searches, Job dismiss, Cover letters, and Follow-up tracking into `Workspace.tsx`, and added `backend/tests/test_phase12.py` + Playwright E2E coverage.

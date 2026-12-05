export interface User {
  id: string
  email: string
}

export interface CandidateProfile {
  id: string
  full_name: string | null
  headline: string | null
  linkedin_url: string | null
  version: number
}

export interface ProfileUpdateInput {
  full_name: string | null
  headline: string | null
  linkedin_url: string | null
}

export interface CandidateFact {
  id: string
  category: string
  value: string
  source: string
  approved: boolean
  created_at?: string
}

export interface FactCreateInput {
  category: string
  value: string
  approved?: boolean
}

export interface FactPatchInput {
  category?: string
  value?: string
  approved?: boolean
}

export interface ResumeUploadRecord {
  id: string
  filename: string
  content_type: string
  size_bytes: number
  status: 'awaiting_upload' | 'parsed' | 'rejected' | string
  created_at: string
}

export interface ResumeUploadUrlResponse {
  resume_id: string
  upload_url: string
  expires_in_seconds: number
}

export interface ResumeCompleteResponse {
  status: string
  draft_fact_created: boolean
  characters_extracted: number
}

export interface ResumeDownloadResponse {
  download_url: string
  expires_in_seconds: number
}

export type AtsProvider =
  | 'greenhouse'
  | 'lever'
  | 'ashby'
  | 'remotive'
  | 'remoteok'
  | 'arbeitnow'
  | 'adzuna'
  | 'jooble'
  | 'usajobs'

export type FreshnessFilter = '24h' | '3d' | '7d' | '14d' | '30d' | 'all' | 'unknown'
export type JobSortOption = 'newest' | 'best_match' | 'oldest' | 'company' | 'source'

export interface JobListing {
  id: string
  external_id: string
  source_provider?: string
  source_job_id?: string
  title: string
  company: string
  location: string | null
  location_normalized?: string | null
  description: string
  employment_type: string | null
  workplace_type: string | null
  work_mode?: string | null
  experience_min?: number | null
  experience_max?: number | null
  salary_min?: number | null
  salary_max?: number | null
  salary_currency?: string | null
  provider: AtsProvider | string
  source_url: string
  apply_url?: string | null
  posted_at: string | null
  first_seen_at?: string | null
  last_seen_at: string
  date_confidence?: 'verified' | 'provider_reported' | 'inferred' | 'unknown' | string
  date_source?: string | null
  saved: boolean
  match_score?: number | null
}

export interface JobsQuery {
  q?: string
  provider?: string
  freshness?: FreshnessFilter
  work_mode?: string
  employment_type?: string
  location?: string
  company?: string
  experience_max?: number
  salary_min?: number
  min_score?: number
  sort?: JobSortOption
  saved_only?: boolean
  limit?: number
  offset?: number
}

export interface SourceStatusRecord {
  provider: string
  display_name: string
  category: string
  enabled: boolean
  auth_status: 'public_api' | 'configured' | 'awaiting_credentials' | 'awaiting_authorization' | string
  integration_method: string
  last_sync_at: string | null
  last_error: string | null
  jobs_imported: number
  health: string
  requires_board: boolean
  docs?: string | null
}

export interface LlmStatusRecord {
  configured: boolean
  provider: string | null
  model: string | null
  fallback_provider?: string | null
  timeout_seconds: number
  max_retries: number
  max_output_tokens: number
  fallback_mode: string
}

export interface CopilotResponse {
  answer_markdown: string
  cited_fact_ids: string[]
  cited_job_ids: string[]
  provider: string
  model: string
  latency_ms: number
  fallback_used: boolean
}

export interface JobsPage {
  items: JobListing[]
  total: number
}

export interface DiscoverResult {
  found: number
  created: number
}

export interface JobMatchResult {
  job_id: string
  score: number
  required_coverage: number
  preferred_coverage: number
  evidence_fact_ids: string[]
  evidence_facts: CandidateFact[]
  missing_terms: string[]
  explanation: string
  policy_version: string
  model_version?: string
  created_at?: string
}

export interface ResumeArtifactRecord {
  id: string
  job_id: string
  profile_version: number
  version: number
  title: string
  content_markdown: string
  source_fact_ids: string[]
  missing_warnings: string[]
  stored_in_object_storage: boolean
  created_at: string
}

export type OutreachTemplateType = 'recruiter' | 'founder' | 'referral'

export interface OutreachContactRecord {
  id: string
  name: string
  role: string
  company: string
  profile_url: string | null
  email: string | null
  provenance: string
  created_at: string
}

export interface OutreachDraftRecord {
  id: string
  contact_id: string
  job_id: string | null
  template_type: OutreachTemplateType | string
  subject: string
  body: string
  source_fact_ids: string[]
  status: 'draft' | 'approved' | string
  approved_at: string | null
  gmail_ready: boolean
  created_at: string
  updated_at: string
}

export interface TargetCompanyRecord {
  id: string
  company_id: string | null
  name: string
  website: string | null
  careers_url: string | null
  ats_provider: string | null
  ats_board: string | null
  starred: boolean
  priority: number
  notes: string | null
  research_summary: string | null
  research_sources: Array<{ url: string; label: string; captured_at: string }>
  researched_at: string | null
  created_at: string
}

export interface WorkflowStepRecord {
  id: string
  agent_name: string
  stage: string
  status: string
  attempt: number
  summary: string
  error_message: string | null
  started_at: string
  completed_at: string | null
}

export interface WorkflowRunRecord {
  id: string
  workflow_type: string
  idempotency_key: string
  status: string
  current_stage: string
  input: Record<string, unknown>
  result: Record<string, unknown>
  error_message: string | null
  created_at: string
  updated_at: string
  completed_at: string | null
  steps: WorkflowStepRecord[]
}

export interface ApprovalRequestRecord {
  id: string
  workflow_id: string | null
  action_type: string
  resource_id: string
  artifact_version: number
  payload_hash: string
  proposed_action: string
  supporting_evidence: string[]
  status: 'pending' | 'approved' | 'rejected' | 'invalidated' | string
  decision_note: string | null
  decided_at: string | null
  created_at: string
}

export interface AuditEventRecord {
  id: string
  actor: string
  action: string
  resource_type: string
  resource_id: string
  metadata: Record<string, unknown>
  created_at: string
}

export type ApplicationStatus =
  | 'Interested'
  | 'Preparing'
  | 'Awaiting Approval'
  | 'Ready to apply'
  | 'Applied'
  | 'Submission Unverified'
  | 'Submitted'
  | 'Assessment'
  | 'Interview'
  | 'Offer'
  | 'Rejected'
  | 'Withdrawn'

export interface ApplicationRecord {
  id: string
  job_id: string
  job_title: string
  company: string
  provider: string | null
  source_url: string | null
  apply_url?: string | null
  status: ApplicationStatus
  notes: string | null
  next_action?: string | null
  follow_up_at?: string | null
  submitted_at?: string | null
  created_at: string
}

export interface ApplicationEventRecord {
  id: string
  event_type: string
  from_status: string | null
  to_status: string | null
  note: string | null
  created_at: string
}

export interface AgentRunRecord {
  id: string
  type: string
  status: string
  summary: string
  error_message: string | null
  metadata: Record<string, unknown>
  created_at: string
  completed_at: string | null
  retryable: boolean
}

export interface CuratedJobRecord {
  job_id: string
  title: string
  company: string
  location: string
  work_mode: string
  provider: string
  source_url: string
  apply_url: string
  posted_at: string | null
  date_confidence: string
  saved: boolean
  applied: boolean
  score: number
  required_coverage: number
  preferred_coverage: number
  missing_terms: string[]
  explanation: string
}

export interface SavedSearchRecord {
  id: string
  name: string
  query: JobsQuery & Record<string, unknown>
  alert_enabled: boolean
  last_run_at: string | null
  created_at: string
}

export interface CoverLetterRecord {
  id: string
  job_id: string
  profile_version: number
  content_markdown: string
  source_fact_ids: string[]
  approved: boolean
  created_at: string
  updated_at: string
}

export interface OverviewAnalytics {
  total_jobs_discovered: number
  new_jobs_7d: number
  saved_jobs_count: number
  dismissed_jobs_count: number
  applications_prepared: number
  applications_submitted: number
  interviews_count: number
  offers_count: number
  pipeline_breakdown: Record<string, number>
  upcoming_follow_ups: Array<{
    application_id: string
    job_title: string
    company: string
    status: string
    next_action: string | null
    follow_up_at: string
  }>
}

import type {
  AgentRunRecord,
  ApplicationEventRecord,
  ApplicationRecord,
  ApplicationStatus,
  ApprovalRequestRecord,
  AtsProvider,
  AuditEventRecord,
  CandidateFact,
  CandidateProfile,
  CopilotResponse,
  CoverLetterRecord,
  CuratedJobRecord,
  DiscoverResult,
  FactCreateInput,
  FactPatchInput,
  JobListing,
  JobMatchResult,
  JobsPage,
  JobsQuery,
  LlmStatusRecord,
  OutreachContactRecord,
  OutreachDraftRecord,
  OutreachTemplateType,
  OverviewAnalytics,
  ProfileUpdateInput,
  ResumeArtifactRecord,
  ResumeCompleteResponse,
  ResumeDownloadResponse,
  ResumeUploadRecord,
  ResumeUploadUrlResponse,
  SavedSearchRecord,
  SourceStatusRecord,
  TargetCompanyRecord,
  User,
  WorkflowRunRecord,
} from './types'

export const MAX_RESUME_BYTES = 5 * 1024 * 1024

export function getApiBaseUrl(): string {
  const configured = import.meta.env?.VITE_API_BASE_URL
  if (typeof configured === 'string' && configured.trim().length > 0) {
    return configured.trim().replace(/\/+$/, '')
  }
  return ''
}

export class ApiError extends Error {
  status: number
  details: unknown

  constructor(status: number, message: string, details?: unknown) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.details = details
  }
}

type UnauthorizedHandler = () => void
let unauthorizedHandler: UnauthorizedHandler | null = null

export function setUnauthorizedHandler(handler: UnauthorizedHandler | null): void {
  unauthorizedHandler = handler
}

function formatErrorMessage(status: number, payload: unknown): string {
  if (payload && typeof payload === 'object') {
    const record = payload as Record<string, unknown>
    if (typeof record.detail === 'string') {
      return record.detail
    }
    if (Array.isArray(record.detail) && record.detail.length > 0) {
      const first = record.detail[0] as Record<string, unknown> | undefined
      if (first && typeof first.msg === 'string') {
        const loc = Array.isArray(first.loc) ? first.loc.slice(1).join('.') : ''
        return loc ? `${loc}: ${first.msg}` : first.msg
      }
    }
  }
  switch (status) {
    case 401:
      return 'Authentication required. Please sign in.'
    case 403:
      return 'You do not have permission to perform this action.'
    case 404:
      return 'The requested resource was not found.'
    case 422:
      return 'Please check the submitted fields and try again.'
    case 500:
    case 502:
    case 503:
      return 'The server encountered an error. Please try again.'
    default:
      return `Request failed with status ${status}.`
  }
}

async function request<T>(
  path: string,
  init: RequestInit = {},
  options: { skipUnauthorizedHook?: boolean } = {},
): Promise<T> {
  const { data } = await requestWithHeaders<T>(path, init, options)
  return data
}

let memoryCsrfToken: string | null = null

function readCsrfCookie(): string | null {
  if (typeof document !== 'undefined' && document.cookie) {
    const match = document.cookie.match(/(?:^|;\s*)apply_maxx_csrf=([^;]+)/)
    if (match) return decodeURIComponent(match[1])
  }
  return memoryCsrfToken
}

async function requestWithHeaders<T>(
  path: string,
  init: RequestInit = {},
  options: { skipUnauthorizedHook?: boolean } = {},
): Promise<{ data: T; headers: Headers }> {
  const url = `${getApiBaseUrl()}${path}`
  const headers = new Headers(init.headers)
  const method = (init.method || 'GET').toUpperCase()
  const isFormData = typeof FormData !== 'undefined' && init.body instanceof FormData
  if (init.body && !isFormData && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }
  if (['POST', 'PUT', 'PATCH', 'DELETE'].includes(method) && !headers.has('X-CSRF-Token')) {
    const csrf = readCsrfCookie()
    if (csrf) {
      headers.set('X-CSRF-Token', csrf)
    }
  }

  const response = await fetch(url, {
    ...init,
    headers,
    credentials: 'include',
  })

  const responseCsrf = response.headers.get('X-CSRF-Token')
  if (responseCsrf) {
    memoryCsrfToken = responseCsrf
  }

  if (!response.ok) {
    let payload: unknown
    const contentType = response.headers.get('content-type') || ''
    if (contentType.includes('application/json')) {
      payload = await response.json().catch(() => null)
    } else {
      const text = await response.text().catch(() => '')
      payload = text ? { detail: text } : null
    }
    if (response.status === 401 && !options.skipUnauthorizedHook && unauthorizedHandler) {
      unauthorizedHandler()
    }
    throw new ApiError(response.status, formatErrorMessage(response.status, payload), payload)
  }

  if (response.status === 204) {
    return { data: undefined as T, headers: response.headers }
  }

  const data = (await response.json()) as T
  return { data, headers: response.headers }
}

export function validateCredentials(email: string, password: string): string | null {
  const trimmed = email.trim()
  if (!trimmed || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(trimmed)) {
    return 'Enter a valid email address.'
  }
  if (password.length < 12 || password.length > 128) {
    return 'Password must be between 12 and 128 characters.'
  }
  return null
}

export function validatePdfFile(file: File): string | null {
  const isPdfType = file.type === 'application/pdf' || file.name.toLowerCase().endsWith('.pdf')
  if (!isPdfType) {
    return 'Select a PDF file (.pdf).'
  }
  if (file.size <= 0) {
    return 'The selected PDF file is empty.'
  }
  if (file.size > MAX_RESUME_BYTES) {
    return 'Resume PDF must be 5 MB or smaller.'
  }
  return null
}

export function validateLinkedinUrl(raw: string): string | null {
  const trimmed = raw.trim()
  if (!trimmed) return null
  try {
    const parsed = new URL(trimmed)
    if (parsed.protocol !== 'https:' && parsed.protocol !== 'http:') {
      return 'LinkedIn URL must start with https:// or http://.'
    }
    return null
  } catch {
    return 'Enter a valid URL (for example https://www.linkedin.com/in/your-handle).'
  }
}

export const api = {
  // Auth
  signUp(email: string, password: string): Promise<User> {
    const err = validateCredentials(email, password)
    if (err) return Promise.reject(new ApiError(422, err))
    return request<User>(
      '/api/v1/auth/sign-up',
      { method: 'POST', body: JSON.stringify({ email: email.trim(), password }) },
      { skipUnauthorizedHook: true },
    )
  },

  signIn(email: string, password: string): Promise<User> {
    const err = validateCredentials(email, password)
    if (err) return Promise.reject(new ApiError(422, err))
    return request<User>(
      '/api/v1/auth/sign-in',
      { method: 'POST', body: JSON.stringify({ email: email.trim(), password }) },
      { skipUnauthorizedHook: true },
    )
  },

  signOut(): Promise<void> {
    return request<void>('/api/v1/auth/sign-out', { method: 'POST' }, { skipUnauthorizedHook: true })
  },

  me(): Promise<User> {
    return request<User>('/api/v1/me', { method: 'GET' }, { skipUnauthorizedHook: true })
  },

  // Profile & Facts
  getProfile(): Promise<CandidateProfile> {
    return request<CandidateProfile>('/api/v1/profile')
  },

  updateProfile(input: ProfileUpdateInput): Promise<CandidateProfile> {
    const urlError = input.linkedin_url ? validateLinkedinUrl(input.linkedin_url) : null
    if (urlError) return Promise.reject(new ApiError(422, urlError))
    return request<CandidateProfile>('/api/v1/profile', {
      method: 'PUT',
      body: JSON.stringify({
        full_name: input.full_name?.trim() || null,
        headline: input.headline?.trim() || null,
        linkedin_url: input.linkedin_url?.trim() || null,
      }),
    })
  },

  listFacts(): Promise<CandidateFact[]> {
    return request<CandidateFact[]>('/api/v1/profile/facts')
  },

  createFact(input: FactCreateInput): Promise<CandidateFact> {
    if (!input.value.trim()) {
      return Promise.reject(new ApiError(422, 'Fact text is required.'))
    }
    return request<CandidateFact>('/api/v1/profile/facts', {
      method: 'POST',
      body: JSON.stringify({
        category: input.category.trim() || 'manual',
        value: input.value.trim(),
        approved: Boolean(input.approved),
      }),
    })
  },

  patchFact(factId: string, input: FactPatchInput): Promise<CandidateFact> {
    return request<CandidateFact>(`/api/v1/profile/facts/${encodeURIComponent(factId)}`, {
      method: 'PATCH',
      body: JSON.stringify(input),
    })
  },

  deleteFact(factId: string): Promise<void> {
    return request<void>(`/api/v1/profile/facts/${encodeURIComponent(factId)}`, {
      method: 'DELETE',
    })
  },

  // Resume upload & parsing
  listResumes(): Promise<ResumeUploadRecord[]> {
    return request<ResumeUploadRecord[]>('/api/v1/profile/resumes')
  },

  requestResumeUpload(filename: string, sizeBytes: number): Promise<ResumeUploadUrlResponse> {
    return request<ResumeUploadUrlResponse>('/api/v1/profile/resume', {
      method: 'POST',
      body: JSON.stringify({ filename, size_bytes: sizeBytes }),
    })
  },

  async uploadResumeToSignedUrl(uploadUrl: string, file: File): Promise<void> {
    const response = await fetch(uploadUrl, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/pdf' },
      body: file,
    })
    if (!response.ok) {
      throw new ApiError(
        response.status,
        'Direct upload to private storage failed. Verify storage CORS and configuration.',
      )
    }
  },

  completeResumeUpload(resumeId: string): Promise<ResumeCompleteResponse> {
    return request<ResumeCompleteResponse>(
      `/api/v1/profile/resume/${encodeURIComponent(resumeId)}/complete`,
      { method: 'POST' },
    )
  },

  getResumeDownloadUrl(resumeId: string): Promise<ResumeDownloadResponse> {
    return request<ResumeDownloadResponse>(
      `/api/v1/profile/resume/${encodeURIComponent(resumeId)}/download`,
    )
  },

  // Jobs & Discovery
  async listJobs(query: JobsQuery = {}): Promise<JobsPage> {
    const params = new URLSearchParams()
    if (query.q?.trim()) params.set('q', query.q.trim())
    if (query.provider?.trim()) params.set('provider', query.provider.trim())
    if (query.freshness) params.set('freshness', query.freshness)
    if (query.work_mode?.trim()) params.set('work_mode', query.work_mode.trim())
    if (query.employment_type?.trim()) params.set('employment_type', query.employment_type.trim())
    if (query.location?.trim()) params.set('location', query.location.trim())
    if (query.company?.trim()) params.set('company', query.company.trim())
    if (typeof query.experience_max === 'number') params.set('experience_max', String(query.experience_max))
    if (typeof query.salary_min === 'number') params.set('salary_min', String(query.salary_min))
    if (typeof query.min_score === 'number') params.set('min_score', String(query.min_score))
    if (query.sort) params.set('sort', query.sort)
    if (query.saved_only) params.set('saved_only', 'true')
    if (typeof query.limit === 'number') params.set('limit', String(query.limit))
    if (typeof query.offset === 'number') params.set('offset', String(query.offset))
    const qs = params.toString()
    const { data, headers } = await requestWithHeaders<JobListing[]>(
      `/api/v1/jobs${qs ? `?${qs}` : ''}`,
    )
    const totalHeader = headers.get('X-Total-Count')
    const total = totalHeader ? Number.parseInt(totalHeader, 10) : data.length
    return { items: data, total: Number.isNaN(total) ? data.length : total }
  },

  getJob(jobId: string): Promise<JobListing> {
    return request<JobListing>(`/api/v1/jobs/${encodeURIComponent(jobId)}`)
  },

  discoverJobs(provider: AtsProvider, board = ''): Promise<DiscoverResult> {
    const cleanBoard = board.trim()
    const requiresBoard = provider === 'greenhouse' || provider === 'lever' || provider === 'ashby'
    if (requiresBoard && !cleanBoard) {
      return Promise.reject(new ApiError(422, 'Board slug is required for this ATS provider.'))
    }
    if (cleanBoard && !/^[A-Za-z0-9_.-]+$/.test(cleanBoard)) {
      return Promise.reject(
        new ApiError(422, 'Board slug may only contain letters, numbers, dots, underscores, and hyphens.'),
      )
    }
    return request<DiscoverResult>('/api/v1/jobs/discover', {
      method: 'POST',
      body: JSON.stringify({ provider, board: cleanBoard }),
    })
  },

  saveJob(jobId: string): Promise<{ saved: boolean }> {
    return request<{ saved: boolean }>(`/api/v1/jobs/${encodeURIComponent(jobId)}/save`, {
      method: 'POST',
    })
  },

  unsaveJob(jobId: string): Promise<{ saved: boolean }> {
    return request<{ saved: boolean }>(`/api/v1/jobs/${encodeURIComponent(jobId)}/save`, {
      method: 'DELETE',
    })
  },

  // Matching
  runMatch(jobId: string): Promise<JobMatchResult> {
    return request<JobMatchResult>(`/api/v1/jobs/${encodeURIComponent(jobId)}/match`, {
      method: 'POST',
    })
  },

  getMatch(jobId: string): Promise<JobMatchResult> {
    return request<JobMatchResult>(`/api/v1/jobs/${encodeURIComponent(jobId)}/match`)
  },

  listMatches(): Promise<JobMatchResult[]> {
    return request<JobMatchResult[]>('/api/v1/matches')
  },

  // Applications
  listApplications(): Promise<ApplicationRecord[]> {
    return request<ApplicationRecord[]>('/api/v1/applications')
  },

  createApplication(jobId: string, notes?: string): Promise<ApplicationRecord> {
    return request<ApplicationRecord>('/api/v1/applications', {
      method: 'POST',
      body: JSON.stringify({ job_id: jobId, notes: notes?.trim() || null }),
    })
  },

  updateApplication(
    applicationId: string,
    patch: {
      status?: ApplicationStatus
      notes?: string | null
      next_action?: string | null
      follow_up_at?: string | null
    },
  ): Promise<ApplicationRecord> {
    return request<ApplicationRecord>(`/api/v1/applications/${encodeURIComponent(applicationId)}`, {
      method: 'PATCH',
      body: JSON.stringify(patch),
    })
  },

  listApplicationEvents(applicationId: string): Promise<ApplicationEventRecord[]> {
    return request<ApplicationEventRecord[]>(
      `/api/v1/applications/${encodeURIComponent(applicationId)}/events`,
    )
  },

  // Agent activity
  listAgentRuns(): Promise<AgentRunRecord[]> {
    return request<AgentRunRecord[]>('/api/v1/agent-runs')
  },

  retryAgentRun(runId: string): Promise<{ retried: boolean; run_type: string; result: unknown }> {
    return request<{ retried: boolean; run_type: string; result: unknown }>(
      `/api/v1/agent-runs/${encodeURIComponent(runId)}/retry`,
      { method: 'POST' },
    )
  },

  // Resume Studio
  listResumeArtifacts(): Promise<ResumeArtifactRecord[]> {
    return request<ResumeArtifactRecord[]>('/api/v1/resume-artifacts')
  },

  createResumeArtifact(jobId: string, contentMarkdown?: string): Promise<ResumeArtifactRecord> {
    return request<ResumeArtifactRecord>(
      `/api/v1/jobs/${encodeURIComponent(jobId)}/resume-artifacts`,
      {
        method: 'POST',
        body: JSON.stringify(contentMarkdown ? { content_markdown: contentMarkdown } : {}),
      },
    )
  },

  getResumeArtifactDownloadUrl(artifactId: string): string {
    return `${getApiBaseUrl()}/api/v1/resume-artifacts/${encodeURIComponent(artifactId)}/download`
  },

  // Outreach Studio
  listOutreachContacts(): Promise<OutreachContactRecord[]> {
    return request<OutreachContactRecord[]>('/api/v1/outreach/contacts')
  },

  createOutreachContact(input: {
    name: string
    role: string
    company: string
    profile_url?: string
    email?: string
    provenance?: string
  }): Promise<OutreachContactRecord> {
    return request<OutreachContactRecord>('/api/v1/outreach/contacts', {
      method: 'POST',
      body: JSON.stringify({
        name: input.name.trim(),
        role: input.role.trim(),
        company: input.company.trim(),
        profile_url: input.profile_url?.trim() || null,
        email: input.email?.trim() || null,
        provenance: input.provenance?.trim() || 'user_provided',
      }),
    })
  },

  listOutreachDrafts(): Promise<OutreachDraftRecord[]> {
    return request<OutreachDraftRecord[]>('/api/v1/outreach/drafts')
  },

  createOutreachDraft(input: {
    contact_id: string
    job_id?: string | null
    template_type: OutreachTemplateType
  }): Promise<OutreachDraftRecord> {
    return request<OutreachDraftRecord>('/api/v1/outreach/drafts', {
      method: 'POST',
      body: JSON.stringify({
        contact_id: input.contact_id,
        job_id: input.job_id || null,
        template_type: input.template_type,
      }),
    })
  },

  updateOutreachDraft(
    draftId: string,
    patch: { subject?: string; body?: string },
  ): Promise<OutreachDraftRecord> {
    return request<OutreachDraftRecord>(`/api/v1/outreach/drafts/${encodeURIComponent(draftId)}`, {
      method: 'PATCH',
      body: JSON.stringify(patch),
    })
  },

  approveOutreachDraft(draftId: string): Promise<OutreachDraftRecord> {
    return request<OutreachDraftRecord>(
      `/api/v1/outreach/drafts/${encodeURIComponent(draftId)}/approve`,
      { method: 'POST' },
    )
  },

  // Target Companies
  listTargetCompanies(): Promise<TargetCompanyRecord[]> {
    return request<TargetCompanyRecord[]>('/api/v1/companies')
  },

  createTargetCompany(input: {
    name: string
    website?: string
    careers_url?: string
    ats_provider?: string
    ats_board?: string
    priority?: number
    notes?: string
  }): Promise<TargetCompanyRecord> {
    return request<TargetCompanyRecord>('/api/v1/companies', {
      method: 'POST',
      body: JSON.stringify({
        name: input.name.trim(),
        website: input.website?.trim() || null,
        careers_url: input.careers_url?.trim() || null,
        ats_provider: input.ats_provider?.trim() || null,
        ats_board: input.ats_board?.trim() || null,
        priority: input.priority ?? 2,
        notes: input.notes?.trim() || null,
      }),
    })
  },

  starCompany(companyId: string): Promise<TargetCompanyRecord> {
    return request<TargetCompanyRecord>(`/api/v1/companies/${encodeURIComponent(companyId)}/star`, {
      method: 'POST',
    })
  },

  unstarCompany(companyId: string): Promise<TargetCompanyRecord> {
    return request<TargetCompanyRecord>(`/api/v1/companies/${encodeURIComponent(companyId)}/star`, {
      method: 'DELETE',
    })
  },

  deleteTargetCompany(companyId: string): Promise<void> {
    return request<void>(`/api/v1/companies/${encodeURIComponent(companyId)}`, {
      method: 'DELETE',
    })
  },

  researchTargetCompany(companyId: string): Promise<TargetCompanyRecord> {
    return request<TargetCompanyRecord>(
      `/api/v1/companies/${encodeURIComponent(companyId)}/research`,
      { method: 'POST' },
    )
  },

  discoverForTargetCompany(companyId: string): Promise<DiscoverResult> {
    return request<DiscoverResult>(
      `/api/v1/companies/${encodeURIComponent(companyId)}/discover`,
      { method: 'POST' },
    )
  },

  // Orchestrated Workflows & Approvals
  listWorkflows(): Promise<WorkflowRunRecord[]> {
    return request<WorkflowRunRecord[]>('/api/v1/workflows')
  },

  startJobPipeline(jobId: string, idempotencyKey?: string): Promise<WorkflowRunRecord> {
    return request<WorkflowRunRecord>('/api/v1/workflows/job-pipeline', {
      method: 'POST',
      body: JSON.stringify({ job_id: jobId, idempotency_key: idempotencyKey || null }),
    })
  },

  cancelWorkflow(workflowId: string): Promise<WorkflowRunRecord> {
    return request<WorkflowRunRecord>(
      `/api/v1/workflows/${encodeURIComponent(workflowId)}/cancel`,
      { method: 'POST' },
    )
  },

  retryWorkflow(workflowId: string): Promise<WorkflowRunRecord> {
    return request<WorkflowRunRecord>(
      `/api/v1/workflows/${encodeURIComponent(workflowId)}/retry`,
      { method: 'POST' },
    )
  },

  listApprovals(): Promise<ApprovalRequestRecord[]> {
    return request<ApprovalRequestRecord[]>('/api/v1/approvals')
  },

  decideApproval(
    approvalId: string,
    decision: 'approved' | 'rejected',
    note?: string,
  ): Promise<ApprovalRequestRecord> {
    return request<ApprovalRequestRecord>(
      `/api/v1/approvals/${encodeURIComponent(approvalId)}/decision`,
      {
        method: 'POST',
        body: JSON.stringify({ decision, note: note?.trim() || null }),
      },
    )
  },

  listAuditEvents(): Promise<AuditEventRecord[]> {
    return request<AuditEventRecord[]>('/api/v1/audit-events')
  },

  listSources(): Promise<SourceStatusRecord[]> {
    return request<SourceStatusRecord[]>('/api/v1/sources')
  },

  getLlmStatus(): Promise<LlmStatusRecord> {
    return request<LlmStatusRecord>('/api/v1/llm/status')
  },

  runScheduledDiscovery(): Promise<WorkflowRunRecord> {
    return request<WorkflowRunRecord>('/api/v1/workflows/scheduled-discovery', {
      method: 'POST',
    })
  },

  askCopilot(question: string, jobId?: string): Promise<CopilotResponse> {
    return request<CopilotResponse>('/api/v1/copilot/ask', {
      method: 'POST',
      body: JSON.stringify({ question: question.trim(), job_id: jobId || null }),
    })
  },

  // Phase 12: Curation, Saved Searches, Cover Letters, Overview Analytics
  dismissJob(jobId: string): Promise<{ dismissed: boolean }> {
    return request<{ dismissed: boolean }>(`/api/v1/jobs/${encodeURIComponent(jobId)}/dismiss`, {
      method: 'POST',
    })
  },

  undismissJob(jobId: string): Promise<{ dismissed: boolean }> {
    return request<{ dismissed: boolean }>(`/api/v1/jobs/${encodeURIComponent(jobId)}/dismiss`, {
      method: 'DELETE',
    })
  },

  listCuratedJobs(limit = 15): Promise<CuratedJobRecord[]> {
    return request<CuratedJobRecord[]>(`/api/v1/curated?limit=${encodeURIComponent(String(limit))}`)
  },

  listSavedSearches(): Promise<SavedSearchRecord[]> {
    return request<SavedSearchRecord[]>('/api/v1/saved-searches')
  },

  createSavedSearch(payload: {
    name: string
    query: JobsQuery & Record<string, unknown>
    alert_enabled?: boolean
  }): Promise<SavedSearchRecord> {
    return request<SavedSearchRecord>('/api/v1/saved-searches', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },

  deleteSavedSearch(searchId: string): Promise<void> {
    return request<void>(`/api/v1/saved-searches/${encodeURIComponent(searchId)}`, {
      method: 'DELETE',
    })
  },

  listCoverLetters(): Promise<CoverLetterRecord[]> {
    return request<CoverLetterRecord[]>('/api/v1/cover-letters')
  },

  createCoverLetter(jobId: string): Promise<CoverLetterRecord> {
    return request<CoverLetterRecord>(`/api/v1/jobs/${encodeURIComponent(jobId)}/cover-letter`, {
      method: 'POST',
    })
  },

  updateCoverLetter(
    coverLetterId: string,
    patch: { content_markdown?: string; approved?: boolean },
  ): Promise<CoverLetterRecord> {
    return request<CoverLetterRecord>(
      `/api/v1/cover-letters/${encodeURIComponent(coverLetterId)}`,
      {
        method: 'PATCH',
        body: JSON.stringify(patch),
      },
    )
  },

  getOverviewAnalytics(): Promise<OverviewAnalytics> {
    return request<OverviewAnalytics>('/api/v1/analytics/overview')
  },
}

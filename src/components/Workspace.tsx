import { FormEvent, useCallback, useEffect, useMemo, useState } from 'react'
import { ApiError, api, validatePdfFile } from '../api/client'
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
  CoverLetterRecord,
  CuratedJobRecord,
  FreshnessFilter,
  JobListing,
  JobMatchResult,
  JobSortOption,
  LlmStatusRecord,
  OutreachContactRecord,
  OutreachDraftRecord,
  OutreachTemplateType,
  OverviewAnalytics,
  ResumeArtifactRecord,
  ResumeUploadRecord,
  SavedSearchRecord,
  SourceStatusRecord,
  TargetCompanyRecord,
  User,
  WorkflowRunRecord,
} from '../api/types'

import { ArrowIcon, BrandMark } from './Brand'
import { CopilotChat } from './CopilotChat'

type WorkspaceView =
  | 'overview'
  | 'copilot'
  | 'profile'
  | 'jobs'
  | 'companies'
  | 'resumes'
  | 'applications'
  | 'outreach'
  | 'activity'
  | 'sources'

const APPLICATION_STATUSES: ApplicationStatus[] = [
  'Interested',
  'Preparing',
  'Awaiting Approval',
  'Ready to apply',
  'Applied',
  'Submission Unverified',
  'Submitted',
  'Assessment',
  'Interview',
  'Offer',
  'Rejected',
  'Withdrawn',
]

function stripHtml(raw: string): string {
  return raw
    .replace(/<[^>]+>/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
}

function formatDate(iso: string | null | undefined): string {
  if (!iso) return '—'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleString()
}

function statusClass(status: ApplicationStatus): string {
  switch (status) {
    case 'Interested':
    case 'Preparing':
    case 'Ready to apply':
      return 'status-pill preparing'
    case 'Awaiting Approval':
    case 'Assessment':
      return 'status-pill awaiting'
    case 'Submission Unverified':
    case 'Rejected':
    case 'Withdrawn':
      return 'status-pill unverified'
    case 'Applied':
    case 'Submitted':
    case 'Interview':
    case 'Offer':
      return 'status-pill submitted'
    default:
      return 'status-pill preparing'
  }
}

interface WorkspaceProps {
  user: User
  initialLinkedinUrl?: string
  onSignedOut: () => void
}

export function Workspace({ user, initialLinkedinUrl, onSignedOut }: WorkspaceProps) {
  const [view, setView] = useState<WorkspaceView>('overview')
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')
  const [loadingInitial, setLoadingInitial] = useState(true)

  // Profile & Facts
  const [profile, setProfile] = useState<CandidateProfile | null>(null)
  const [fullName, setFullName] = useState('')
  const [headline, setHeadline] = useState('')
  const [linkedinUrl, setLinkedinUrl] = useState(initialLinkedinUrl || '')
  const [savingProfile, setSavingProfile] = useState(false)

  const [facts, setFacts] = useState<CandidateFact[]>([])
  const [newCategory, setNewCategory] = useState('skill')
  const [newFactValue, setNewFactValue] = useState('')
  const [editingFactId, setEditingFactId] = useState<string | null>(null)
  const [editingFactValue, setEditingFactValue] = useState('')

  // Resume upload
  const [resumes, setResumes] = useState<ResumeUploadRecord[]>([])
  const [resumePhase, setResumePhase] = useState<string>('')
  const [uploadingResume, setUploadingResume] = useState(false)

  // Jobs & Discovery
  const [jobs, setJobs] = useState<JobListing[]>([])
  const [jobsTotal, setJobsTotal] = useState(0)
  const [jobsLoading, setJobsLoading] = useState(false)
  const [searchQuery, setSearchQuery] = useState('')
  const [providerFilter, setProviderFilter] = useState('')
  const [freshnessFilter, setFreshnessFilter] = useState<FreshnessFilter>('7d')
  const [workModeFilter, setWorkModeFilter] = useState('')
  const [locationFilter, setLocationFilter] = useState('')
  const [sortBy, setSortBy] = useState<JobSortOption>('newest')
  const [savedOnly, setSavedOnly] = useState(false)
  const [pageOffset, setPageOffset] = useState(0)
  const pageSize = 20

  const [discoverProvider, setDiscoverProvider] = useState<AtsProvider>('greenhouse')
  const [discoverBoard, setDiscoverBoard] = useState('')
  const [discovering, setDiscovering] = useState(false)

  const [selectedJob, setSelectedJob] = useState<JobListing | null>(null)
  const [matchesByJob, setMatchesByJob] = useState<Record<string, JobMatchResult>>({})
  const [matchingJobId, setMatchingJobId] = useState<string | null>(null)

  // Applications
  const [applications, setApplications] = useState<ApplicationRecord[]>([])
  const [expandedAppId, setExpandedAppId] = useState<string | null>(null)
  const [eventsByApp, setEventsByApp] = useState<Record<string, ApplicationEventRecord[]>>({})

  // Agent runs
  const [agentRuns, setAgentRuns] = useState<AgentRunRecord[]>([])
  const [retryingRunId, setRetryingRunId] = useState<string | null>(null)

  // Resume Studio
  const [artifacts, setArtifacts] = useState<ResumeArtifactRecord[]>([])
  const [artifactJobId, setArtifactJobId] = useState('')
  const [artifactDraftMd, setArtifactDraftMd] = useState('')
  const [generatingArtifact, setGeneratingArtifact] = useState(false)

  // Outreach Studio
  const [contacts, setContacts] = useState<OutreachContactRecord[]>([])
  const [drafts, setDrafts] = useState<OutreachDraftRecord[]>([])
  const [contactName, setContactName] = useState('')
  const [contactRole, setContactRole] = useState('')
  const [contactCompany, setContactCompany] = useState('')
  const [contactUrl, setContactUrl] = useState('')
  const [contactProvenance, setContactProvenance] = useState('user_provided')
  const [draftContactId, setDraftContactId] = useState('')
  const [draftJobId, setDraftJobId] = useState('')
  const [draftTemplate, setDraftTemplate] = useState<OutreachTemplateType>('recruiter')
  const [editingDraftId, setEditingDraftId] = useState<string | null>(null)
  const [editingSubject, setEditingSubject] = useState('')
  const [editingBody, setEditingBody] = useState('')

  // Target Companies & Orchestration
  const [companies, setCompanies] = useState<TargetCompanyRecord[]>([])
  const [tcName, setTcName] = useState('')
  const [tcWebsite, setTcWebsite] = useState('')
  const [tcCareersUrl, setTcCareersUrl] = useState('')
  const [tcProvider, setTcProvider] = useState('')
  const [tcBoard, setTcBoard] = useState('')
  const [tcPriority, setTcPriority] = useState(2)

  const [workflows, setWorkflows] = useState<WorkflowRunRecord[]>([])
  const [approvals, setApprovals] = useState<ApprovalRequestRecord[]>([])
  const [auditEvents, setAuditEvents] = useState<AuditEventRecord[]>([])
  const [runningPipelineJobId, setRunningPipelineJobId] = useState<string | null>(null)
  const [sources, setSources] = useState<SourceStatusRecord[]>([])
  const [llmStatus, setLlmStatus] = useState<LlmStatusRecord | null>(null)

  // Phase 12: Analytics, Curated, Saved Searches, Cover Letters, Follow-ups
  const [overviewAnalytics, setOverviewAnalytics] = useState<OverviewAnalytics | null>(null)
  const [curatedJobs, setCuratedJobs] = useState<CuratedJobRecord[]>([])
  const [savedSearches, setSavedSearches] = useState<SavedSearchRecord[]>([])
  const [savedSearchName, setSavedSearchName] = useState('')
  const [coverLetters, setCoverLetters] = useState<CoverLetterRecord[]>([])
  const [editingCoverLetterId, setEditingCoverLetterId] = useState<string | null>(null)
  const [editingCoverLetterMd, setEditingCoverLetterMd] = useState('')
  const [generatingCoverLetter, setGeneratingCoverLetter] = useState(false)
  const [appNextActionDraft, setAppNextActionDraft] = useState<Record<string, string>>({})
  const [appFollowUpDraft, setAppFollowUpDraft] = useState<Record<string, string>>({})

  const handleApiError = useCallback((err: unknown, fallback: string) => {
    if (err instanceof ApiError) {
      setError(err.message)
    } else {
      setError(fallback)
    }
  }, [])

  const loadJobs = useCallback(
    async (opts?: {
      q?: string
      provider?: string
      freshness?: FreshnessFilter
      work_mode?: string
      location?: string
      sort?: JobSortOption
      saved_only?: boolean
      offset?: number
    }) => {
      setJobsLoading(true)
      try {
        const res = await api.listJobs({
          q: opts?.q ?? searchQuery,
          provider: opts?.provider ?? providerFilter,
          freshness: opts?.freshness ?? freshnessFilter,
          work_mode: opts?.work_mode ?? workModeFilter,
          location: opts?.location ?? locationFilter,
          sort: opts?.sort ?? sortBy,
          saved_only: opts?.saved_only ?? savedOnly,
          limit: pageSize,
          offset: opts?.offset ?? pageOffset,
        })
        setJobs(res.items)
        setJobsTotal(res.total)
      } catch (err) {
        handleApiError(err, 'Failed to load jobs.')
      } finally {
        setJobsLoading(false)
      }
    },
    [
      freshnessFilter,
      handleApiError,
      locationFilter,
      pageOffset,
      providerFilter,
      savedOnly,
      searchQuery,
      sortBy,
      workModeFilter,
    ],
  )

  useEffect(() => {
    let active = true
    Promise.all([
      api.getProfile(),
      api.listFacts(),
      api.listResumes(),
      api.listJobs({ freshness: '7d', sort: 'newest', limit: pageSize, offset: 0 }),
      api.listMatches(),
      api.listApplications(),
      api.listAgentRuns(),
      api.listResumeArtifacts(),
      api.listOutreachContacts(),
      api.listOutreachDrafts(),
      api.listTargetCompanies(),
      api.listWorkflows(),
      api.listApprovals(),
      api.listAuditEvents(),
      api.listSources(),
      api.getLlmStatus(),
      api.getOverviewAnalytics(),
      api.listCuratedJobs(12),
      api.listSavedSearches(),
      api.listCoverLetters(),
    ])
      .then(
        ([
          prof,
          factList,
          resumeList,
          jobPage,
          matchList,
          appList,
          runList,
          artList,
          contactList,
          draftList,
          companyList,
          wfList,
          approvalList,
          auditList,
          sourceList,
          llmInfo,
          analyticsInfo,
          curatedList,
          savedSearchList,
          coverLetterList,
        ]) => {
          if (!active) return
          setProfile(prof)
          setFullName(prof.full_name || '')
          setHeadline(prof.headline || '')
          setLinkedinUrl(prof.linkedin_url || initialLinkedinUrl || '')
          setFacts(factList)
          setResumes(resumeList)
          setJobs(jobPage.items)
          setJobsTotal(jobPage.total)
          const map: Record<string, JobMatchResult> = {}
          for (const m of matchList) {
            map[m.job_id] = m
          }
          setMatchesByJob(map)
          setApplications(appList)
          setAgentRuns(runList)
          setArtifacts(artList)
          setContacts(contactList)
          setDrafts(draftList)
          setCompanies(companyList)
          setWorkflows(wfList)
          setApprovals(approvalList)
          setAuditEvents(auditList)
          setSources(sourceList)
          setLlmStatus(llmInfo)
          setOverviewAnalytics(analyticsInfo)
          setCuratedJobs(curatedList)
          setSavedSearches(savedSearchList)
          setCoverLetters(coverLetterList)
        },
      )
      .catch((err) => {
        if (active) handleApiError(err, 'Failed to load workspace data.')
      })
      .finally(() => {
        if (active) setLoadingInitial(false)
      })
    return () => {
      active = false
    }
  }, [handleApiError, initialLinkedinUrl])

  const approvedCount = useMemo(() => facts.filter((f) => f.approved).length, [facts])
  const savedCount = useMemo(() => jobs.filter((j) => j.saved).length, [jobs])
  const topMatch = useMemo(() => {
    const all = Object.values(matchesByJob)
    if (all.length === 0) return null
    return [...all].sort((a, b) => b.score - a.score)[0]
  }, [matchesByJob])

  const handleSignOut = async () => {
    try {
      await api.signOut()
    } finally {
      onSignedOut()
    }
  }

  const handleSaveProfile = async (e: FormEvent) => {
    e.preventDefault()
    setError('')
    setNotice('')
    setSavingProfile(true)
    try {
      const updated = await api.updateProfile({
        full_name: fullName || null,
        headline: headline || null,
        linkedin_url: linkedinUrl || null,
      })
      setProfile(updated)
      setNotice(`Profile saved (version ${updated.version}).`)
    } catch (err) {
      handleApiError(err, 'Failed to save profile.')
    } finally {
      setSavingProfile(false)
    }
  }

  const handleCreateFact = async (e: FormEvent) => {
    e.preventDefault()
    if (!newFactValue.trim()) return
    setError('')
    setNotice('')
    try {
      const created = await api.createFact({
        category: newCategory,
        value: newFactValue,
        approved: false,
      })
      setFacts((prev) => [...prev, created])
      setNewFactValue('')
      setNotice('Draft fact added. Approve it before it participates in matching.')
    } catch (err) {
      handleApiError(err, 'Failed to add fact.')
    }
  }

  const handleToggleFact = async (fact: CandidateFact) => {
    setError('')
    try {
      const updated = await api.patchFact(fact.id, { approved: !fact.approved })
      setFacts((prev) => prev.map((f) => (f.id === fact.id ? updated : f)))
    } catch (err) {
      handleApiError(err, 'Failed to update fact approval.')
    }
  }

  const handleSaveFactEdit = async (factId: string) => {
    if (!editingFactValue.trim()) return
    setError('')
    try {
      const updated = await api.patchFact(factId, { value: editingFactValue.trim() })
      setFacts((prev) => prev.map((f) => (f.id === factId ? updated : f)))
      setEditingFactId(null)
      setEditingFactValue('')
      setNotice('Fact updated.')
    } catch (err) {
      handleApiError(err, 'Failed to update fact.')
    }
  }

  const handleDeleteFact = async (factId: string) => {
    setError('')
    try {
      await api.deleteFact(factId)
      setFacts((prev) => prev.filter((f) => f.id !== factId))
      setNotice('Fact rejected and removed.')
    } catch (err) {
      handleApiError(err, 'Failed to remove fact.')
    }
  }

  const handleResumeUpload = async (file: File | undefined) => {
    if (!file) return
    setError('')
    setNotice('')
    const validationErr = validatePdfFile(file)
    if (validationErr) {
      setError(validationErr)
      return
    }
    setUploadingResume(true)
    try {
      setResumePhase('Requesting signed upload URL…')
      const signed = await api.requestResumeUpload(file.name, file.size)

      setResumePhase('Uploading PDF to private storage…')
      await api.uploadResumeToSignedUrl(signed.upload_url, file)

      setResumePhase('Parsing PDF into draft candidate facts…')
      const completion = await api.completeResumeUpload(signed.resume_id)

      const [freshFacts, freshResumes] = await Promise.all([api.listFacts(), api.listResumes()])
      setFacts(freshFacts)
      setResumes(freshResumes)
      setResumePhase(`Status: ${completion.status} (${completion.characters_extracted} chars extracted)`)
      setNotice(
        completion.draft_fact_created
          ? 'Resume parsed into an unapproved draft fact. Review and approve it below.'
          : 'Resume uploaded and parsed, but no readable text was found.',
      )
    } catch (err) {
      setResumePhase('Upload or parsing failed.')
      handleApiError(err, 'Resume upload failed.')
    } finally {
      setUploadingResume(false)
    }
  }

  const handleDownloadResume = async (resumeId: string) => {
    setError('')
    try {
      const { download_url } = await api.getResumeDownloadUrl(resumeId)
      window.open(download_url, '_blank', 'noopener,noreferrer')
    } catch (err) {
      handleApiError(err, 'Unable to generate private download link.')
    }
  }

  const handleDiscover = async (e: FormEvent) => {
    e.preventDefault()
    setError('')
    setNotice('')
    setDiscovering(true)
    try {
      const result = await api.discoverJobs(discoverProvider, discoverBoard)
      setNotice(`Discovery complete: ${result.found} listing(s) fetched, ${result.created} new.`)
      setPageOffset(0)
      await Promise.all([
        loadJobs({ offset: 0 }),
        api.listAgentRuns().then(setAgentRuns),
        api.listSources().then(setSources),
      ])
    } catch (err) {
      await Promise.all([
        api.listAgentRuns().then(setAgentRuns).catch(() => {}),
        api.listSources().then(setSources).catch(() => {}),
      ])
      handleApiError(err, 'Job discovery failed.')
    } finally {
      setDiscovering(false)
    }
  }

  const handleScheduledDiscovery = async () => {
    setError('')
    setNotice('')
    setDiscovering(true)
    try {
      const wf = await api.runScheduledDiscovery()
      await Promise.all([
        loadJobs({ offset: 0 }),
        refreshOrchestrationState(),
        api.listSources().then(setSources),
      ])
      setNotice(`Scheduled discovery ${wf.status}.`)
    } catch (err) {
      handleApiError(err, 'Scheduled discovery failed.')
    } finally {
      setDiscovering(false)
    }
  }

  const handleToggleSave = async (job: JobListing) => {
    setError('')
    try {
      const res = job.saved ? await api.unsaveJob(job.id) : await api.saveJob(job.id)
      setJobs((prev) => prev.map((j) => (j.id === job.id ? { ...j, saved: res.saved } : j)))
      if (selectedJob?.id === job.id) {
        setSelectedJob({ ...selectedJob, saved: res.saved })
      }
    } catch (err) {
      handleApiError(err, 'Failed to update saved state.')
    }
  }

  const handleInspectJob = async (jobId: string) => {
    setError('')
    try {
      const detail = await api.getJob(jobId)
      setSelectedJob(detail)
      try {
        const persisted = await api.getMatch(jobId)
        setMatchesByJob((prev) => ({ ...prev, [jobId]: persisted }))
      } catch (err) {
        if (!(err instanceof ApiError && err.status === 404)) {
          throw err
        }
      }
    } catch (err) {
      handleApiError(err, 'Failed to load job details.')
    }
  }

  const handleRunMatch = async (jobId: string) => {
    setError('')
    setMatchingJobId(jobId)
    try {
      const result = await api.runMatch(jobId)
      setMatchesByJob((prev) => ({ ...prev, [jobId]: result }))
      const runs = await api.listAgentRuns()
      setAgentRuns(runs)
      setNotice('Deterministic match updated using approved candidate facts only.')
    } catch (err) {
      handleApiError(err, 'Failed to run matching.')
    } finally {
      setMatchingJobId(null)
    }
  }

  const handlePrepareApplication = async (jobId: string) => {
    setError('')
    setNotice('')
    try {
      const created = await api.createApplication(jobId)
      setApplications((prev) => [created, ...prev])
      setNotice('Preparation record created. External submission remains disabled.')
      setView('applications')
    } catch (err) {
      handleApiError(err, 'Failed to create preparation record.')
    }
  }

  const handleStatusChange = async (appId: string, nextStatus: ApplicationStatus) => {
    setError('')
    try {
      const updated = await api.updateApplication(appId, { status: nextStatus })
      setApplications((prev) => prev.map((a) => (a.id === appId ? updated : a)))
      if (expandedAppId === appId) {
        const events = await api.listApplicationEvents(appId)
        setEventsByApp((prev) => ({ ...prev, [appId]: events }))
      }
      setNotice(`Application status updated to ${nextStatus}.`)
      void api.getOverviewAnalytics().then(setOverviewAnalytics).catch(() => {})
    } catch (err) {
      handleApiError(err, 'Failed to update application status.')
    }
  }

  const handleDismissJob = async (jobId: string) => {
    setError('')
    try {
      await api.dismissJob(jobId)
      setJobs((prev) => prev.filter((j) => j.id !== jobId))
      setCuratedJobs((prev) => prev.filter((c) => c.job_id !== jobId))
      setJobsTotal((prev) => Math.max(0, prev - 1))
      if (selectedJob?.id === jobId) {
        setSelectedJob(null)
      }
      setNotice('Job dismissed from your discovery feed.')
      void api.getOverviewAnalytics().then(setOverviewAnalytics).catch(() => {})
    } catch (err) {
      handleApiError(err, 'Failed to dismiss job.')
    }
  }

  const handleCreateSavedSearch = async () => {
    const name = savedSearchName.trim() || `${searchQuery.trim() || 'All jobs'} (${freshnessFilter})`
    setError('')
    try {
      const created = await api.createSavedSearch({
        name,
        query: {
          q: searchQuery,
          provider: providerFilter,
          freshness: freshnessFilter,
          work_mode: workModeFilter,
          location: locationFilter,
          sort: sortBy,
          saved_only: savedOnly,
        },
        alert_enabled: true,
      })
      setSavedSearches((prev) => [created, ...prev])
      setSavedSearchName('')
      setNotice(`Saved search "${created.name}".`)
    } catch (err) {
      handleApiError(err, 'Failed to save search.')
    }
  }

  const handleApplySavedSearch = (saved: SavedSearchRecord) => {
    const q = saved.query || {}
    const nextQ = typeof q.q === 'string' ? q.q : ''
    const nextProv = typeof q.provider === 'string' ? q.provider : ''
    const nextFresh = (typeof q.freshness === 'string' ? q.freshness : '7d') as FreshnessFilter
    const nextMode = typeof q.work_mode === 'string' ? q.work_mode : ''
    const nextLoc = typeof q.location === 'string' ? q.location : ''
    const nextSort = (typeof q.sort === 'string' ? q.sort : 'newest') as JobSortOption
    const nextSavedOnly = Boolean(q.saved_only)
    setSearchQuery(nextQ)
    setProviderFilter(nextProv)
    setFreshnessFilter(nextFresh)
    setWorkModeFilter(nextMode)
    setLocationFilter(nextLoc)
    setSortBy(nextSort)
    setSavedOnly(nextSavedOnly)
    setPageOffset(0)
    void loadJobs({
      q: nextQ,
      provider: nextProv,
      freshness: nextFresh,
      work_mode: nextMode,
      location: nextLoc,
      sort: nextSort,
      saved_only: nextSavedOnly,
      offset: 0,
    })
  }

  const handleDeleteSavedSearch = async (searchId: string) => {
    setError('')
    try {
      await api.deleteSavedSearch(searchId)
      setSavedSearches((prev) => prev.filter((s) => s.id !== searchId))
    } catch (err) {
      handleApiError(err, 'Failed to delete saved search.')
    }
  }

  const handleGenerateCoverLetter = async (jobId: string) => {
    setError('')
    setGeneratingCoverLetter(true)
    try {
      const created = await api.createCoverLetter(jobId)
      setCoverLetters((prev) => [created, ...prev])
      setEditingCoverLetterId(created.id)
      setEditingCoverLetterMd(created.content_markdown)
      setNotice('Cover letter drafted from your approved profile facts.')
    } catch (err) {
      handleApiError(err, 'Failed to generate cover letter.')
    } finally {
      setGeneratingCoverLetter(false)
    }
  }

  const handleUpdateCoverLetter = async (
    coverLetterId: string,
    patch: { content_markdown?: string; approved?: boolean },
  ) => {
    setError('')
    try {
      const updated = await api.updateCoverLetter(coverLetterId, patch)
      setCoverLetters((prev) => prev.map((c) => (c.id === coverLetterId ? updated : c)))
      if (patch.content_markdown !== undefined) {
        setEditingCoverLetterId(null)
      }
      setNotice(patch.approved ? 'Cover letter approved.' : 'Cover letter updated.')
    } catch (err) {
      handleApiError(err, 'Failed to update cover letter.')
    }
  }

  const handleSaveAppFollowUp = async (appItem: ApplicationRecord) => {
    setError('')
    const nextActionVal = appNextActionDraft[appItem.id] ?? appItem.next_action ?? ''
    const followUpVal = appFollowUpDraft[appItem.id] ?? (appItem.follow_up_at ? appItem.follow_up_at.slice(0, 10) : '')
    try {
      const updated = await api.updateApplication(appItem.id, {
        next_action: nextActionVal.trim() || null,
        follow_up_at: followUpVal ? new Date(`${followUpVal}T09:00:00Z`).toISOString() : null,
      })
      setApplications((prev) => prev.map((a) => (a.id === appItem.id ? updated : a)))
      setNotice('Application follow-up saved.')
      void api.getOverviewAnalytics().then(setOverviewAnalytics).catch(() => {})
    } catch (err) {
      handleApiError(err, 'Failed to save follow-up.')
    }
  }

  const handleToggleAppEvents = async (appId: string) => {
    if (expandedAppId === appId) {
      setExpandedAppId(null)
      return
    }
    setExpandedAppId(appId)
    try {
      const events = await api.listApplicationEvents(appId)
      setEventsByApp((prev) => ({ ...prev, [appId]: events }))
    } catch (err) {
      handleApiError(err, 'Failed to load application history.')
    }
  }

  const handleRetryRun = async (runId: string) => {
    setError('')
    setRetryingRunId(runId)
    try {
      await api.retryAgentRun(runId)
      const [freshRuns, jobPage, matchList] = await Promise.all([
        api.listAgentRuns(),
        api.listJobs({ limit: pageSize, offset: pageOffset }),
        api.listMatches(),
      ])
      setAgentRuns(freshRuns)
      setJobs(jobPage.items)
      setJobsTotal(jobPage.total)
      const map: Record<string, JobMatchResult> = {}
      for (const m of matchList) map[m.job_id] = m
      setMatchesByJob(map)
      setNotice('Agent run retried.')
    } catch (err) {
      handleApiError(err, 'Failed to retry agent run.')
    } finally {
      setRetryingRunId(null)
    }
  }

  const handleGenerateArtifact = async (e: FormEvent) => {
    e.preventDefault()
    if (!artifactJobId) return
    setError('')
    setNotice('')
    setGeneratingArtifact(true)
    try {
      const created = await api.createResumeArtifact(
        artifactJobId,
        artifactDraftMd.trim() || undefined,
      )
      setArtifacts((prev) => [created, ...prev])
      setArtifactDraftMd(created.content_markdown)
      const runs = await api.listAgentRuns()
      setAgentRuns(runs)
      setNotice(`Generated immutable ${created.title}.`)
    } catch (err) {
      handleApiError(err, 'Failed to generate resume artifact.')
    } finally {
      setGeneratingArtifact(false)
    }
  }

  const handleCreateContact = async (e: FormEvent) => {
    e.preventDefault()
    setError('')
    try {
      const created = await api.createOutreachContact({
        name: contactName,
        role: contactRole,
        company: contactCompany,
        profile_url: contactUrl,
        provenance: contactProvenance,
      })
      setContacts((prev) => [created, ...prev])
      setDraftContactId(created.id)
      setContactName('')
      setContactRole('')
      setContactCompany('')
      setContactUrl('')
      setNotice(`Added contact ${created.name} (${created.provenance}).`)
    } catch (err) {
      handleApiError(err, 'Failed to add contact.')
    }
  }

  const handleGenerateDraft = async (e: FormEvent) => {
    e.preventDefault()
    if (!draftContactId) return
    setError('')
    try {
      const created = await api.createOutreachDraft({
        contact_id: draftContactId,
        job_id: draftJobId || null,
        template_type: draftTemplate,
      })
      setDrafts((prev) => [created, ...prev])
      const runs = await api.listAgentRuns()
      setAgentRuns(runs)
      setNotice('Outreach draft created. Review and approve before any external use.')
    } catch (err) {
      handleApiError(err, 'Failed to create outreach draft.')
    }
  }

  const handleSaveDraftEdit = async (draftId: string) => {
    setError('')
    try {
      const updated = await api.updateOutreachDraft(draftId, {
        subject: editingSubject,
        body: editingBody,
      })
      setDrafts((prev) => prev.map((d) => (d.id === draftId ? updated : d)))
      setEditingDraftId(null)
      setNotice('Draft updated (requires re-approval).')
    } catch (err) {
      handleApiError(err, 'Failed to update outreach draft.')
    }
  }

  const handleApproveDraft = async (draftId: string) => {
    setError('')
    try {
      const updated = await api.approveOutreachDraft(draftId)
      setDrafts((prev) => prev.map((d) => (d.id === draftId ? updated : d)))
      setNotice('Draft approved for Gmail preparation. Automatic sending remains disabled.')
    } catch (err) {
      handleApiError(err, 'Failed to approve draft.')
    }
  }

  const refreshOrchestrationState = async () => {
    const [wfList, approvalList, auditList, appList, artList, runList] = await Promise.all([
      api.listWorkflows(),
      api.listApprovals(),
      api.listAuditEvents(),
      api.listApplications(),
      api.listResumeArtifacts(),
      api.listAgentRuns(),
    ])
    setWorkflows(wfList)
    setApprovals(approvalList)
    setAuditEvents(auditList)
    setApplications(appList)
    setArtifacts(artList)
    setAgentRuns(runList)
  }

  const handleRunPipeline = async (jobId: string) => {
    setError('')
    setNotice('')
    setRunningPipelineJobId(jobId)
    try {
      const wf = await api.startJobPipeline(jobId)
      await refreshOrchestrationState()
      setNotice(`Workflow ${wf.workflow_type} is now ${wf.status} (stage: ${wf.current_stage}).`)
      setView('activity')
    } catch (err) {
      handleApiError(err, 'Failed to start orchestrated pipeline.')
    } finally {
      setRunningPipelineJobId(null)
    }
  }

  const handleApprovalDecision = async (approvalId: string, decision: 'approved' | 'rejected') => {
    setError('')
    try {
      await api.decideApproval(approvalId, decision)
      await refreshOrchestrationState()
      setNotice(`Approval request ${decision}.`)
    } catch (err) {
      handleApiError(err, 'Failed to record approval decision.')
    }
  }

  const handleCancelWorkflow = async (workflowId: string) => {
    setError('')
    try {
      await api.cancelWorkflow(workflowId)
      await refreshOrchestrationState()
      setNotice('Workflow cancelled.')
    } catch (err) {
      handleApiError(err, 'Failed to cancel workflow.')
    }
  }

  const handleRetryWorkflow = async (workflowId: string) => {
    setError('')
    try {
      await api.retryWorkflow(workflowId)
      await refreshOrchestrationState()
      setNotice('Workflow retried.')
    } catch (err) {
      handleApiError(err, 'Failed to retry workflow.')
    }
  }

  const handleCreateTargetCompany = async (e: FormEvent) => {
    e.preventDefault()
    setError('')
    try {
      const created = await api.createTargetCompany({
        name: tcName,
        website: tcWebsite,
        careers_url: tcCareersUrl,
        ats_provider: tcProvider,
        ats_board: tcBoard,
        priority: tcPriority,
      })
      setCompanies((prev) => [created, ...prev])
      setTcName('')
      setTcWebsite('')
      setTcCareersUrl('')
      setTcProvider('')
      setTcBoard('')
      setNotice(`Added target company ${created.name}.`)
    } catch (err) {
      handleApiError(err, 'Failed to add target company.')
    }
  }

  const handleToggleStar = async (c: TargetCompanyRecord) => {
    setError('')
    try {
      const updated = c.starred ? await api.unstarCompany(c.id) : await api.starCompany(c.id)
      setCompanies((prev) => prev.map((x) => (x.id === c.id ? updated : x)))
    } catch (err) {
      handleApiError(err, 'Failed to update star.')
    }
  }

  const handleResearchCompany = async (companyId: string) => {
    setError('')
    try {
      const updated = await api.researchTargetCompany(companyId)
      setCompanies((prev) => prev.map((x) => (x.id === companyId ? updated : x)))
      await refreshOrchestrationState()
      setNotice(`Company research recorded for ${updated.name}.`)
    } catch (err) {
      handleApiError(err, 'Failed to research company.')
    }
  }

  const handleDiscoverCompany = async (companyId: string) => {
    setError('')
    try {
      const res = await api.discoverForTargetCompany(companyId)
      await loadJobs({ offset: 0 })
      await refreshOrchestrationState()
      setNotice(`Targeted discovery fetched ${res.found} listing(s) (${res.created} new).`)
    } catch (err) {
      handleApiError(err, 'Targeted discovery failed.')
    }
  }

  const handleDeleteCompany = async (companyId: string) => {
    setError('')
    try {
      await api.deleteTargetCompany(companyId)
      setCompanies((prev) => prev.filter((x) => x.id !== companyId))
    } catch (err) {
      handleApiError(err, 'Failed to remove target company.')
    }
  }

  if (loadingInitial) {
    return (
      <main className="workspace">
        <aside>
        <span className="brand-lockup">
          <BrandMark size={20} />
          <span>Apply-Maxx</span>
        </span>
      </aside>
        <div className="main-canvas">
          <div className="panel">
            <p className="eyebrow">Restoring session</p>
            <h1>Loading your workspace…</h1>
          </div>
        </div>
      </main>
    )
  }

  const selectedMatch = selectedJob ? matchesByJob[selectedJob.id] : undefined
  const topMatchedJob = topMatch ? jobs.find((j) => j.id === topMatch.job_id) : undefined

  return (
    <main className="workspace">
      <aside>
        <a
          className="brand-lockup"
          href="#top"
          onClick={(e) => {
            e.preventDefault()
            setView('overview')
          }}
        >
          <BrandMark size={20} />
          <span>Apply-Maxx</span>
        </a>
        <p className="local">{user.email}</p>
        {(
          [
            ['overview', 'Overview'],
            ['copilot', 'Ask Apply-Maxx'],
            ['profile', 'Profile'],
            ['jobs', 'Discover'],
            ['companies', 'Companies'],
            ['resumes', 'Resume Studio'],
            ['applications', 'Applications'],
            ['outreach', 'Outreach'],
            ['activity', 'Agent Activity'],
            ['sources', 'Sources & LLM'],
          ] as const
        ).map(([id, label]) => (
          <button
            key={id}
            type="button"
            className={view === id ? 'side-link selected' : 'side-link'}
            onClick={() => setView(id)}
          >
            {label}
          </button>
        ))}
        <div className="side-bottom">
          <div>External actions disabled</div>
          <button type="button" className="signout-btn" onClick={handleSignOut}>
            Sign out
          </button>
        </div>
      </aside>

      <div className="main-canvas">
        <header>
          <span className="crumb">Workspace / {view}</span>
          <button type="button" className="profile-chip" onClick={() => setView('profile')}>
            {profile?.full_name || 'Candidate profile'} <ArrowIcon />
          </button>
        </header>

        {notice && (
          <p className="notice" role="status">
            {notice}
          </p>
        )}
        {error && (
          <p className="notice error-banner" role="alert">
            {error}
          </p>
        )}

        {view === 'overview' && (
          <section className="dashboard">
            <div className="welcome">
              <p className="eyebrow">Authenticated workspace</p>
              <h1>
                Good morning.
                <br />
                <span className="heading-accent">Make a considered move.</span>
              </h1>
              <p>
                Every profile fact, match estimate, and application record below is persisted to your
                account. External submissions remain disabled.
              </p>
            </div>

            <div className="metric-row">
              <article>
                <small>Profile readiness</small>
                <strong>
                  {approvedCount}/{facts.length}
                </strong>
                <p>facts approved</p>
              </article>
              <article>
                <small>Jobs discovered</small>
                <strong>{overviewAnalytics?.total_jobs_discovered ?? jobsTotal}</strong>
                <p>{overviewAnalytics ? `${overviewAnalytics.new_jobs_7d} new in 7d` : 'active roles'}</p>
              </article>
              <article>
                <small>Saved roles</small>
                <strong>{overviewAnalytics?.saved_jobs_count ?? savedCount}</strong>
                <p>in your shortlist</p>
              </article>
              <article>
                <small>Applications</small>
                <strong>{overviewAnalytics?.applications_prepared ?? applications.length}</strong>
                <p>
                  {overviewAnalytics
                    ? `${overviewAnalytics.applications_submitted} submitted · ${overviewAnalytics.interviews_count} interviews · ${overviewAnalytics.offers_count} offers`
                    : 'tracked in workspace'}
                </p>
              </article>
            </div>

            {overviewAnalytics && overviewAnalytics.upcoming_follow_ups.length > 0 && (
              <div className="detail-card" style={{ marginBottom: 24 }}>
                <p className="eyebrow">Upcoming follow-ups</p>
                <ul className="event-history">
                  {overviewAnalytics.upcoming_follow_ups.map((fu) => (
                    <li key={fu.application_id}>
                      <strong>
                        {fu.job_title} · {fu.company}
                      </strong>{' '}
                      ({fu.status}) — {fu.next_action || 'Follow up'} · Due{' '}
                      {formatDate(fu.follow_up_at)}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {topMatch ? (
              <article className="match-card">
                <div>
                  <p className="eyebrow">Latest match estimate · {topMatch.policy_version}</p>
                  <h2>
                    {topMatchedJob?.title || 'Matched role'}
                    <br />
                    <span className="heading-accent">
                      {topMatchedJob ? `at ${topMatchedJob.company}` : ''}
                    </span>
                  </h2>
                  <p>{topMatch.explanation}</p>
                  <p className="meta-line">
                    Required coverage: {topMatch.required_coverage}% · Preferred coverage:{' '}
                    {topMatch.preferred_coverage}%
                  </p>
                  {topMatch.missing_terms.length > 0 && (
                    <p className="meta-line">
                      Unknown / not in approved facts: {topMatch.missing_terms.join(', ')}
                    </p>
                  )}
                </div>
                <div className="score">
                  <strong>{topMatch.score}</strong>
                  <span>/100</span>
                  <small>Fit estimate</small>
                  <button type="button" onClick={() => handlePrepareApplication(topMatch.job_id)}>
                    Prepare application <ArrowIcon />
                  </button>
                </div>
              </article>
            ) : (
              <div className="empty">
                <h2>No persisted matches yet</h2>
                <p>
                  Approve facts in your Profile, discover jobs from Greenhouse, Lever, or Ashby, and
                  run deterministic matching.
                </p>
                <button type="button" className="secondary" onClick={() => setView('jobs')}>
                  Go to Discover
                </button>
              </div>
            )}

            <div style={{ marginTop: 28 }}>
              <CopilotChat jobs={jobs} llmStatus={llmStatus} />
            </div>
          </section>
        )}

        {view === 'copilot' && (
          <section className="panel">
            <div className="panel-heading">
              <div>
                <p className="eyebrow">Career copilot</p>
                <h1>Ask Apply-Maxx</h1>
                <p>
                  Ask questions about your approved profile facts, discovered roles, resume gaps, or
                  interview preparation.
                </p>
              </div>
            </div>
            <CopilotChat jobs={jobs} llmStatus={llmStatus} />
          </section>
        )}

        {view === 'profile' && (
          <section className="panel">
            <div className="panel-heading">
              <div>
                <p className="eyebrow">Profile &amp; evidence · v{profile?.version ?? 1}</p>
                <h1>
                  Your evidence, <span className="heading-accent">in your hands.</span>
                </h1>
                <p>
                  Only approved facts participate in matching. Draft facts from your resume stay
                  inactive until you approve them.
                </p>
              </div>
              <span>{approvedCount} approved</span>
            </div>

            <form className="profile-edit-form" onSubmit={handleSaveProfile}>
              <div className="field-grid">
                <div>
                  <label htmlFor="prof-name">Full name</label>
                  <input
                    id="prof-name"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Ada Lovelace"
                  />
                </div>
                <div>
                  <label htmlFor="prof-headline">Headline</label>
                  <input
                    id="prof-headline"
                    value={headline}
                    onChange={(e) => setHeadline(e.target.value)}
                    placeholder="Backend & ML Engineer"
                  />
                </div>
                <div>
                  <label htmlFor="prof-linkedin">LinkedIn URL</label>
                  <input
                    id="prof-linkedin"
                    value={linkedinUrl}
                    onChange={(e) => setLinkedinUrl(e.target.value)}
                    placeholder="https://www.linkedin.com/in/..."
                  />
                </div>
              </div>
              <button type="submit" className="secondary" disabled={savingProfile}>
                {savingProfile ? 'Saving…' : 'Save profile'}
              </button>
            </form>

            <div className="resume-box">
              <div>
                <p className="eyebrow">Private resume storage</p>
                <h2>Upload PDF resume (max 5 MB)</h2>
                <p className="muted-copy">
                  Uploaded directly to private object storage via short-lived signed URLs. Never
                  exposed publicly.
                </p>
              </div>
              <label className="secondary upload-label">
                {uploadingResume ? 'Processing…' : 'Select PDF'}
                <input
                  type="file"
                  accept="application/pdf,.pdf"
                  disabled={uploadingResume}
                  onChange={(e) => {
                    const f = e.target.files?.[0]
                    void handleResumeUpload(f)
                    e.currentTarget.value = ''
                  }}
                />
              </label>
              {resumePhase && <p className="meta-line">{resumePhase}</p>}
              {resumes.length > 0 && (
                <ul className="resume-list">
                  {resumes.map((r) => (
                    <li key={r.id}>
                      <span>
                        <strong>{r.filename}</strong> · {r.status} ·{' '}
                        {(r.size_bytes / 1024).toFixed(1)} KB
                      </span>
                      <button
                        type="button"
                        className="text-btn"
                        onClick={() => handleDownloadResume(r.id)}
                      >
                        Signed download
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className="facts">
              {facts.length === 0 ? (
                <div className="empty">
                  <h2>No candidate facts yet</h2>
                  <p>Upload a PDF resume or add a manual fact below.</p>
                </div>
              ) : (
                facts.map((f) => (
                  <article className="fact" key={f.id}>
                    <div className="fact-body">
                      <div className="fact-meta">
                        <span className="pill">{f.category}</span>
                        <span className="pill muted">Source: {f.source}</span>
                        <span className={f.approved ? 'pill verified' : 'pill draft'}>
                          {f.approved ? 'Approved' : 'Draft · unapproved'}
                        </span>
                      </div>
                      {editingFactId === f.id ? (
                        <div className="inline-edit">
                          <input
                            value={editingFactValue}
                            onChange={(e) => setEditingFactValue(e.target.value)}
                          />
                          <button
                            type="button"
                            className="secondary"
                            onClick={() => handleSaveFactEdit(f.id)}
                          >
                            Save
                          </button>
                          <button
                            type="button"
                            className="text-btn"
                            onClick={() => setEditingFactId(null)}
                          >
                            Cancel
                          </button>
                        </div>
                      ) : (
                        <strong>{f.value}</strong>
                      )}
                    </div>
                    <div className="fact-actions">
                      <button
                        type="button"
                        className={f.approved ? 'approve active' : 'approve'}
                        onClick={() => handleToggleFact(f)}
                      >
                        {f.approved ? 'Approved' : 'Approve'}
                      </button>
                      <button
                        type="button"
                        className="secondary"
                        onClick={() => {
                          setEditingFactId(f.id)
                          setEditingFactValue(f.value)
                        }}
                      >
                        Edit
                      </button>
                      <button
                        type="button"
                        className="text-btn danger"
                        onClick={() => handleDeleteFact(f.id)}
                      >
                        Reject
                      </button>
                    </div>
                  </article>
                ))
              )}
            </div>

            <form className="fact-form" onSubmit={handleCreateFact}>
              <label htmlFor="fact">Add a fact for review</label>
              <div className="fact-inputs">
                <select
                  aria-label="Fact category"
                  value={newCategory}
                  onChange={(e) => setNewCategory(e.target.value)}
                >
                  <option value="skill">skill</option>
                  <option value="experience">experience</option>
                  <option value="education">education</option>
                  <option value="project">project</option>
                  <option value="preference">preference</option>
                </select>
                <input
                  id="fact"
                  name="fact"
                  value={newFactValue}
                  onChange={(e) => setNewFactValue(e.target.value)}
                  placeholder="e.g. Python, FastAPI, PostgreSQL (3 years)"
                />
                <button type="submit">Add draft</button>
              </div>
            </form>
          </section>
        )}

        {view === 'jobs' && (
          <section className="panel">
            <div className="panel-heading">
              <div>
                <p className="eyebrow">Live ATS discovery</p>
                <h1>
                  Jobs with <span className="heading-accent">context.</span>
                </h1>
                <p>
                  Fetch public postings from Greenhouse, Lever, or Ashby boards with full source
                  attribution.
                </p>
              </div>
            </div>

            <form className="discover-bar" onSubmit={handleDiscover}>
              <select
                aria-label="ATS provider"
                value={discoverProvider}
                onChange={(e) => setDiscoverProvider(e.target.value as AtsProvider)}
              >
                <option value="greenhouse">Greenhouse</option>
                <option value="lever">Lever</option>
                <option value="ashby">Ashby</option>
                <option value="remotive">Remotive (Public)</option>
                <option value="remoteok">RemoteOK (Public)</option>
                <option value="arbeitnow">Arbeitnow (Public)</option>
                <option value="adzuna">Adzuna (API)</option>
                <option value="jooble">Jooble (API)</option>
                <option value="usajobs">USAJOBS (API)</option>
              </select>
              <input
                value={discoverBoard}
                onChange={(e) => setDiscoverBoard(e.target.value)}
                placeholder="Board slug or keyword (optional for public feeds)"
                required={
                  discoverProvider === 'greenhouse' ||
                  discoverProvider === 'lever' ||
                  discoverProvider === 'ashby'
                }
              />
              <button type="submit" className="button small" disabled={discovering}>
                {discovering ? 'Discovering…' : 'Run discovery'}
              </button>
              <button
                type="button"
                className="secondary"
                disabled={discovering}
                onClick={handleScheduledDiscovery}
              >
                Poll all enabled
              </button>
            </form>

            <div className="filter-bar">
              <input
                type="search"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search title, company, or description…"
              />
              <select
                aria-label="Freshness filter"
                value={freshnessFilter}
                onChange={(e) => {
                  const val = e.target.value as FreshnessFilter
                  setFreshnessFilter(val)
                  setPageOffset(0)
                  void loadJobs({ freshness: val, offset: 0 })
                }}
              >
                <option value="24h">Last 24 hours</option>
                <option value="3d">Last 3 days</option>
                <option value="7d">Last 7 days</option>
                <option value="14d">Last 14 days</option>
                <option value="30d">Last 30 days</option>
                <option value="all">All available</option>
                <option value="unknown">Unknown posting date</option>
              </select>
              <select
                aria-label="Filter by provider"
                value={providerFilter}
                onChange={(e) => {
                  const val = e.target.value
                  setProviderFilter(val)
                  setPageOffset(0)
                  void loadJobs({ provider: val, offset: 0 })
                }}
              >
                <option value="">All providers</option>
                <option value="greenhouse">Greenhouse</option>
                <option value="lever">Lever</option>
                <option value="ashby">Ashby</option>
                <option value="remotive">Remotive</option>
                <option value="remoteok">RemoteOK</option>
                <option value="arbeitnow">Arbeitnow</option>
                <option value="adzuna">Adzuna</option>
                <option value="jooble">Jooble</option>
                <option value="usajobs">USAJOBS</option>
              </select>
              <select
                aria-label="Work mode filter"
                value={workModeFilter}
                onChange={(e) => {
                  const val = e.target.value
                  setWorkModeFilter(val)
                  setPageOffset(0)
                  void loadJobs({ work_mode: val, offset: 0 })
                }}
              >
                <option value="">All work modes</option>
                <option value="remote">Remote</option>
                <option value="hybrid">Hybrid</option>
                <option value="onsite">On-site</option>
              </select>
              <input
                type="text"
                value={locationFilter}
                onChange={(e) => setLocationFilter(e.target.value)}
                placeholder="Location…"
              />
              <select
                aria-label="Sort jobs"
                value={sortBy}
                onChange={(e) => {
                  const val = e.target.value as JobSortOption
                  setSortBy(val)
                  setPageOffset(0)
                  void loadJobs({ sort: val, offset: 0 })
                }}
              >
                <option value="newest">Sort: Newest</option>
                <option value="best_match">Sort: Best match</option>
                <option value="oldest">Sort: Oldest</option>
                <option value="company">Sort: Company</option>
                <option value="source">Sort: Source</option>
              </select>
              <label className="checkbox-inline">
                <input
                  type="checkbox"
                  checked={savedOnly}
                  onChange={(e) => {
                    const checked = e.target.checked
                    setSavedOnly(checked)
                    setPageOffset(0)
                    void loadJobs({ saved_only: checked, offset: 0 })
                  }}
                />
                Saved only
              </label>
              <button
                type="button"
                className="secondary"
                onClick={() => {
                  setPageOffset(0)
                  void loadJobs({ offset: 0 })
                }}
              >
                Search
              </button>
              <input
                type="text"
                value={savedSearchName}
                onChange={(e) => setSavedSearchName(e.target.value)}
                placeholder="Save search as…"
              />
              <button type="button" className="secondary" onClick={handleCreateSavedSearch}>
                Save search
              </button>
            </div>

            {savedSearches.length > 0 && (
              <div className="tag-row" style={{ marginBottom: 16, flexWrap: 'wrap' }}>
                <span className="muted-copy">Saved searches:</span>
                {savedSearches.map((ss) => (
                  <span key={ss.id} className="tag-chip">
                    <button
                      type="button"
                      className="text-btn"
                      onClick={() => handleApplySavedSearch(ss)}
                    >
                      {ss.name}
                    </button>
                    <button
                      type="button"
                      className="text-btn danger"
                      aria-label={`Delete saved search ${ss.name}`}
                      onClick={() => handleDeleteSavedSearch(ss.id)}
                    >
                      ×
                    </button>
                  </span>
                ))}
              </div>
            )}

            {curatedJobs.length > 0 && (
              <div className="detail-card" style={{ marginBottom: 20 }}>
                <div className="panel-heading">
                  <div>
                    <p className="eyebrow">For You · Daily prioritized shortlist</p>
                    <h2>Top matches from your approved profile</h2>
                  </div>
                </div>
                <div className="job-list">
                  {curatedJobs.slice(0, 5).map((cj) => (
                    <article className="job-row" key={`curated-${cj.job_id}`}>
                      <div>
                        <small>
                          {cj.provider} · {cj.company}
                          {cj.location ? ` · ${cj.location}` : ''}
                        </small>
                        <h2>{cj.title}</h2>
                        <p className="meta-line">{cj.explanation}</p>
                      </div>
                      <div className="job-actions">
                        <strong>
                          {cj.score}
                          <small>/100</small>
                        </strong>
                        <div className="action-pair">
                          <button
                            type="button"
                            className="secondary"
                            onClick={() => handleInspectJob(cj.job_id)}
                          >
                            Inspect
                          </button>
                          <button
                            type="button"
                            className="text-btn danger"
                            onClick={() => handleDismissJob(cj.job_id)}
                          >
                            Dismiss
                          </button>
                        </div>
                      </div>
                    </article>
                  ))}
                </div>
              </div>
            )}

            {jobsLoading ? (
              <p className="muted-copy">Loading jobs…</p>
            ) : jobs.length === 0 ? (
              <div className="empty">
                <h2>No jobs found</h2>
                <p>Run discovery on a Greenhouse, Lever, or Ashby board above to populate listings.</p>
              </div>
            ) : (
              <div className="job-list">
                {jobs.map((j) => {
                  const m = matchesByJob[j.id]
                  return (
                    <article className="job-row" key={j.id}>
                      <div>
                        <small>
                          {j.provider} · {j.company}
                          {j.location ? ` · ${j.location}` : ''}
                          {j.posted_at
                            ? ` · Posted ${formatDate(j.posted_at)} (${j.date_confidence || 'provider_reported'})`
                            : ' · Unknown posting date'}
                        </small>
                        <h2>{j.title}</h2>
                        <div className="tag-row">
                          {j.work_mode && j.work_mode !== 'unknown' && <span>{j.work_mode}</span>}
                          {j.employment_type && <span>{j.employment_type}</span>}
                          {(j.salary_min || j.salary_max) && (
                            <span>
                              {j.salary_currency || 'USD'} {j.salary_min ?? '?'}–{j.salary_max ?? '?'}
                            </span>
                          )}
                          <a
                            href={j.apply_url || j.source_url}
                            target="_blank"
                            rel="noopener noreferrer"
                          >
                            Apply / Original posting ↗
                          </a>
                        </div>
                      </div>
                      <div className="job-actions">
                        {m && (
                          <strong>
                            {m.score}
                            <small>/100</small>
                          </strong>
                        )}
                        <div className="action-pair">
                          <button
                            type="button"
                            className="secondary"
                            onClick={() => handleInspectJob(j.id)}
                          >
                            Inspect
                          </button>
                          <button
                            type="button"
                            className="secondary"
                            onClick={() => handleToggleSave(j)}
                          >
                            {j.saved ? 'Saved' : 'Save job'}
                          </button>
                          <button
                            type="button"
                            className="text-btn danger"
                            onClick={() => handleDismissJob(j.id)}
                          >
                            Dismiss
                          </button>
                        </div>
                      </div>
                    </article>
                  )
                })}
              </div>
            )}

            {jobsTotal > pageSize && (
              <div className="pagination">
                <button
                  type="button"
                  className="secondary"
                  disabled={pageOffset === 0}
                  onClick={() => {
                    const next = Math.max(0, pageOffset - pageSize)
                    setPageOffset(next)
                    void loadJobs({ offset: next })
                  }}
                >
                  Previous
                </button>
                <span>
                  Showing {pageOffset + 1}–{Math.min(pageOffset + jobs.length, jobsTotal)} of{' '}
                  {jobsTotal}
                </span>
                <button
                  type="button"
                  className="secondary"
                  disabled={pageOffset + pageSize >= jobsTotal}
                  onClick={() => {
                    const next = pageOffset + pageSize
                    setPageOffset(next)
                    void loadJobs({ offset: next })
                  }}
                >
                  Next
                </button>
              </div>
            )}

            {selectedJob && (
              <div className="detail-card">
                <div className="panel-heading">
                  <div>
                    <p className="eyebrow">
                      {selectedJob.provider} · {selectedJob.company}
                    </p>
                    <h2>{selectedJob.title}</h2>
                    <p className="meta-line">
                      {selectedJob.location || 'Location not specified'} ·{' '}
                      <a href={selectedJob.source_url} target="_blank" rel="noopener noreferrer">
                        View original listing ↗
                      </a>
                    </p>
                  </div>
                  <button
                    type="button"
                    className="text-btn"
                    onClick={() => setSelectedJob(null)}
                  >
                    Close
                  </button>
                </div>

                <div className="detail-actions">
                  <button
                    type="button"
                    className="button small"
                    disabled={matchingJobId === selectedJob.id}
                    onClick={() => handleRunMatch(selectedJob.id)}
                  >
                    {matchingJobId === selectedJob.id ? 'Scoring…' : 'Run deterministic match'}
                  </button>
                  <button
                    type="button"
                    className="secondary"
                    onClick={() => handlePrepareApplication(selectedJob.id)}
                  >
                    Prepare application
                  </button>
                  <button
                    type="button"
                    className="secondary"
                    disabled={generatingCoverLetter}
                    onClick={() => handleGenerateCoverLetter(selectedJob.id)}
                  >
                    {generatingCoverLetter ? 'Drafting cover letter…' : 'Generate cover letter'}
                  </button>
                  <a
                    className="secondary"
                    href={selectedJob.apply_url || selectedJob.source_url}
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    Apply on original site ↗
                  </a>
                  <button
                    type="button"
                    className="secondary"
                    disabled={runningPipelineJobId === selectedJob.id}
                    onClick={() => handleRunPipeline(selectedJob.id)}
                  >
                    {runningPipelineJobId === selectedJob.id
                      ? 'Running pipeline…'
                      : 'Run orchestrated pipeline'}
                  </button>
                </div>

                {selectedMatch && (
                  <div className="match-breakdown">
                    <h3>
                      Match estimate: {selectedMatch.score}/100 ({selectedMatch.policy_version})
                    </h3>
                    <p>{selectedMatch.explanation}</p>
                    <p className="meta-line">
                      Required coverage: {selectedMatch.required_coverage}% · Preferred coverage:{' '}
                      {selectedMatch.preferred_coverage}%
                    </p>
                    {selectedMatch.evidence_facts.length > 0 && (
                      <div>
                        <strong>Supporting approved facts:</strong>
                        <ul>
                          {selectedMatch.evidence_facts.map((ef) => (
                            <li key={ef.id}>
                              [{ef.category}] {ef.value}
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}
                    {selectedMatch.missing_terms.length > 0 && (
                      <p className="meta-line">
                        Missing information (unknown, not disqualifiers):{' '}
                        {selectedMatch.missing_terms.join(', ')}
                      </p>
                    )}
                  </div>
                )}

                <p className="job-description">{stripHtml(selectedJob.description)}</p>
              </div>
            )}
          </section>
        )}

        {view === 'applications' && (
          <section className="panel">
            <div className="panel-heading">
              <div>
                <p className="eyebrow">Application tracker</p>
                <h1>
                  Every next step, <span className="heading-accent">visible.</span>
                </h1>
                <p>
                  Track preparation and manual submission states. Automated external submission is
                  disabled.
                </p>
              </div>
            </div>

            {applications.length === 0 ? (
              <div className="empty">
                <h2>No applications yet</h2>
                <p>Inspect a discovered job and create a preparation record when ready.</p>
              </div>
            ) : (
              <div className="timeline">
                {applications.map((appItem) => (
                  <article key={appItem.id} className="app-row">
                    <span className="dot" />
                    <div className="app-content">
                      <div className="app-top">
                        <div>
                          <strong>
                            {appItem.job_title} · {appItem.company}
                          </strong>
                          <p>
                            Created {formatDate(appItem.created_at)}
                            {appItem.provider ? ` · Source: ${appItem.provider}` : ''}
                            {appItem.submitted_at ? ` · Submitted: ${formatDate(appItem.submitted_at)}` : ''}
                            {(appItem.apply_url || appItem.source_url) && (
                              <>
                                {' · '}
                                <a
                                  href={appItem.apply_url || appItem.source_url || '#'}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                >
                                  Apply on original site ↗
                                </a>
                              </>
                            )}
                          </p>
                          <div className="action-pair" style={{ marginTop: 8 }}>
                            <input
                              type="text"
                              aria-label={`Next action for ${appItem.job_title}`}
                              placeholder="Next action (e.g. Follow up with recruiter)"
                              value={appNextActionDraft[appItem.id] ?? appItem.next_action ?? ''}
                              onChange={(e) =>
                                setAppNextActionDraft((prev) => ({
                                  ...prev,
                                  [appItem.id]: e.target.value,
                                }))
                              }
                            />
                            <input
                              type="date"
                              aria-label={`Follow up date for ${appItem.job_title}`}
                              value={
                                appFollowUpDraft[appItem.id] ??
                                (appItem.follow_up_at ? appItem.follow_up_at.slice(0, 10) : '')
                              }
                              onChange={(e) =>
                                setAppFollowUpDraft((prev) => ({
                                  ...prev,
                                  [appItem.id]: e.target.value,
                                }))
                              }
                            />
                            <button
                              type="button"
                              className="secondary"
                              onClick={() => handleSaveAppFollowUp(appItem)}
                            >
                              Save next step
                            </button>
                          </div>
                        </div>
                        <div className="app-controls">
                          <span className={statusClass(appItem.status)}>{appItem.status}</span>
                          <select
                            aria-label={`Status for ${appItem.job_title}`}
                            value={appItem.status}
                            onChange={(e) =>
                              handleStatusChange(appItem.id, e.target.value as ApplicationStatus)
                            }
                          >
                            {APPLICATION_STATUSES.map((st) => (
                              <option key={st} value={st}>
                                {st}
                              </option>
                            ))}
                          </select>
                          <button
                            type="button"
                            className="text-btn"
                            onClick={() => handleToggleAppEvents(appItem.id)}
                          >
                            {expandedAppId === appItem.id ? 'Hide history' : 'Event history'}
                          </button>
                        </div>
                      </div>

                      {expandedAppId === appItem.id && (
                        <ul className="event-history">
                          {(eventsByApp[appItem.id] || []).map((ev) => (
                            <li key={ev.id}>
                              <strong>{ev.event_type}</strong>
                              {ev.from_status || ev.to_status
                                ? ` (${ev.from_status ?? 'none'} → ${ev.to_status ?? 'none'})`
                                : ''}
                              {ev.note ? ` — ${ev.note}` : ''} · {formatDate(ev.created_at)}
                            </li>
                          ))}
                        </ul>
                      )}
                    </div>
                  </article>
                ))}
              </div>
            )}
          </section>
        )}

        {view === 'companies' && (
          <section className="panel">
            <div className="panel-heading">
              <div>
                <p className="eyebrow">Target companies &amp; research</p>
                <h1>
                  Target <span className="heading-accent">companies.</span>
                </h1>
                <p>
                  Star priority companies, capture source-attributed research, and trigger targeted
                  ATS discovery.
                </p>
              </div>
            </div>

            <form className="profile-edit-form" onSubmit={handleCreateTargetCompany}>
              <div className="field-grid">
                <div>
                  <label htmlFor="tc-name">Company name</label>
                  <input
                    id="tc-name"
                    required
                    value={tcName}
                    onChange={(e) => setTcName(e.target.value)}
                    placeholder="Stripe"
                  />
                </div>
                <div>
                  <label htmlFor="tc-web">Website</label>
                  <input
                    id="tc-web"
                    value={tcWebsite}
                    onChange={(e) => setTcWebsite(e.target.value)}
                    placeholder="https://stripe.com"
                  />
                </div>
                <div>
                  <label htmlFor="tc-careers">Careers URL</label>
                  <input
                    id="tc-careers"
                    value={tcCareersUrl}
                    onChange={(e) => setTcCareersUrl(e.target.value)}
                    placeholder="https://stripe.com/jobs"
                  />
                </div>
                <div>
                  <label htmlFor="tc-prov">ATS provider</label>
                  <select
                    id="tc-prov"
                    value={tcProvider}
                    onChange={(e) => setTcProvider(e.target.value)}
                  >
                    <option value="">None</option>
                    <option value="greenhouse">Greenhouse</option>
                    <option value="lever">Lever</option>
                    <option value="ashby">Ashby</option>
                  </select>
                </div>
                <div>
                  <label htmlFor="tc-board">ATS board slug</label>
                  <input
                    id="tc-board"
                    value={tcBoard}
                    onChange={(e) => setTcBoard(e.target.value)}
                    placeholder="stripe"
                  />
                </div>
                <div>
                  <label htmlFor="tc-prio">Priority (1 = highest)</label>
                  <input
                    id="tc-prio"
                    type="number"
                    min={1}
                    max={5}
                    value={tcPriority}
                    onChange={(e) => setTcPriority(Number(e.target.value))}
                  />
                </div>
              </div>
              <button type="submit" className="button small">
                Add target company
              </button>
            </form>

            {companies.length === 0 ? (
              <div className="empty">
                <h2>No target companies yet</h2>
                <p>Add a company above to track research and run targeted job discovery.</p>
              </div>
            ) : (
              <div className="timeline">
                {companies.map((c) => (
                  <article key={c.id} className="app-row">
                    <span className="dot" />
                    <div className="app-content">
                      <div className="app-top">
                        <div>
                          <strong>
                            {c.starred ? '★ ' : ''}
                            {c.name} · Priority {c.priority}
                          </strong>
                          <p className="meta-line">
                            {c.ats_provider && c.ats_board
                              ? `ATS: ${c.ats_provider}:${c.ats_board}`
                              : 'No ATS board configured'}
                            {c.researched_at ? ` · Researched ${formatDate(c.researched_at)}` : ''}
                          </p>
                          {c.research_summary && <p>{c.research_summary}</p>}
                        </div>
                        <div className="action-pair">
                          <button
                            type="button"
                            className="secondary"
                            onClick={() => handleToggleStar(c)}
                          >
                            {c.starred ? 'Unstar' : 'Star'}
                          </button>
                          <button
                            type="button"
                            className="secondary"
                            onClick={() => handleResearchCompany(c.id)}
                          >
                            Research
                          </button>
                          {c.ats_provider && c.ats_board && (
                            <button
                              type="button"
                              className="button small"
                              onClick={() => handleDiscoverCompany(c.id)}
                            >
                              Discover
                            </button>
                          )}
                          <button
                            type="button"
                            className="text-btn danger"
                            onClick={() => handleDeleteCompany(c.id)}
                          >
                            Remove
                          </button>
                        </div>
                      </div>
                    </div>
                  </article>
                ))}
              </div>
            )}
          </section>
        )}

        {view === 'resumes' && (
          <section className="panel">
            <div className="panel-heading">
              <div>
                <p className="eyebrow">Resume Studio · Approved facts only</p>
                <h1>
                  Tailored, <span className="heading-accent">factual resumes.</span>
                </h1>
                <p>
                  Generates immutable resume versions from your approved facts and exports clean
                  PDFs.
                </p>
              </div>
            </div>

            <form className="profile-edit-form" onSubmit={handleGenerateArtifact}>
              <div className="field-grid">
                <div>
                  <label htmlFor="art-job">Target job</label>
                  <select
                    id="art-job"
                    value={artifactJobId}
                    onChange={(e) => setArtifactJobId(e.target.value)}
                    required
                  >
                    <option value="">Select a discovered job…</option>
                    {jobs.map((j) => (
                      <option key={j.id} value={j.id}>
                        {j.title} — {j.company}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
              <label htmlFor="art-md" className="muted-copy">
                Optional custom markdown preview (leave blank to auto-generate from approved facts)
              </label>
              <textarea
                id="art-md"
                className="studio-textarea"
                rows={7}
                value={artifactDraftMd}
                onChange={(e) => setArtifactDraftMd(e.target.value)}
                placeholder="# Your Name..."
              />
              <button type="submit" className="button small" disabled={generatingArtifact}>
                {generatingArtifact ? 'Generating…' : 'Generate immutable resume version'}
              </button>
            </form>

            {artifacts.length === 0 ? (
              <div className="empty">
                <h2>No tailored resume artifacts yet</h2>
                <p>Approve facts in your Profile, select a job above, and generate v1.</p>
              </div>
            ) : (
              <div className="timeline">
                {artifacts.map((art) => (
                  <article key={art.id} className="app-row">
                    <span className="dot" />
                    <div className="app-content">
                      <div className="app-top">
                        <div>
                          <strong>{art.title}</strong>
                          <p className="meta-line">
                            Profile v{art.profile_version} · {art.source_fact_ids.length} approved
                            fact(s) · Created {formatDate(art.created_at)}
                          </p>
                        </div>
                        <div className="action-pair">
                          <button
                            type="button"
                            className="secondary"
                            onClick={() => setArtifactDraftMd(art.content_markdown)}
                          >
                            Load into editor
                          </button>
                          <a
                            className="button small"
                            href={api.getResumeArtifactDownloadUrl(art.id)}
                            target="_blank"
                            rel="noopener noreferrer"
                          >
                            Export PDF
                          </a>
                        </div>
                      </div>
                      {art.missing_warnings.length > 0 && (
                        <ul className="event-history">
                          {art.missing_warnings.map((w, idx) => (
                            <li key={idx}>Warning: {w}</li>
                          ))}
                        </ul>
                      )}
                    </div>
                  </article>
                ))}
              </div>
            )}

            <div className="detail-card" style={{ marginTop: 28 }}>
              <div className="panel-heading">
                <div>
                  <p className="eyebrow">Cover letters · Grounded in approved facts</p>
                  <h2>Cover letter drafts</h2>
                </div>
                {artifactJobId && (
                  <button
                    type="button"
                    className="button small"
                    disabled={generatingCoverLetter}
                    onClick={() => handleGenerateCoverLetter(artifactJobId)}
                  >
                    {generatingCoverLetter ? 'Drafting…' : 'Generate cover letter'}
                  </button>
                )}
              </div>
              {coverLetters.length === 0 ? (
                <p className="muted-copy">
                  Select a target job above or inspect a job in Discover to generate a tailored cover
                  letter.
                </p>
              ) : (
                <div className="timeline">
                  {coverLetters.map((cl) => (
                    <article key={cl.id} className="app-row">
                      <span className="dot" />
                      <div className="app-content">
                        <div className="app-top">
                          <div>
                            <strong>Cover letter · Job {cl.job_id.slice(0, 8)}</strong>
                            <p className="meta-line">
                              Profile v{cl.profile_version} · {cl.source_fact_ids.length} approved
                              fact(s) · {cl.approved ? 'Approved' : 'Draft'}
                            </p>
                          </div>
                          <div className="action-pair">
                            <button
                              type="button"
                              className="secondary"
                              onClick={() => {
                                setEditingCoverLetterId(cl.id)
                                setEditingCoverLetterMd(cl.content_markdown)
                              }}
                            >
                              Edit
                            </button>
                            {!cl.approved && (
                              <button
                                type="button"
                                className="button small"
                                onClick={() => handleUpdateCoverLetter(cl.id, { approved: true })}
                              >
                                Approve
                              </button>
                            )}
                          </div>
                        </div>
                        {editingCoverLetterId === cl.id ? (
                          <div style={{ marginTop: 10 }}>
                            <textarea
                              className="studio-textarea"
                              rows={8}
                              value={editingCoverLetterMd}
                              onChange={(e) => setEditingCoverLetterMd(e.target.value)}
                            />
                            <div className="action-pair">
                              <button
                                type="button"
                                className="button small"
                                onClick={() =>
                                  handleUpdateCoverLetter(cl.id, {
                                    content_markdown: editingCoverLetterMd,
                                  })
                                }
                              >
                                Save draft
                              </button>
                              <button
                                type="button"
                                className="secondary"
                                onClick={() => setEditingCoverLetterId(null)}
                              >
                                Cancel
                              </button>
                            </div>
                          </div>
                        ) : (
                          <pre className="muted-copy" style={{ whiteSpace: 'pre-wrap' }}>
                            {cl.content_markdown}
                          </pre>
                        )}
                      </div>
                    </article>
                  ))}
                </div>
              )}
            </div>
          </section>
        )}

        {view === 'outreach' && (
          <section className="panel">
            <div className="panel-heading">
              <div>
                <p className="eyebrow">Outreach Studio · Draft-only &amp; approval-gated</p>
                <h1>
                  Grounded <span className="heading-accent">outreach.</span>
                </h1>
                <p>
                  Add contacts with provenance, generate recruiter/founder/referral drafts, and
                  approve explicitly. Automatic email sending is disabled.
                </p>
              </div>
            </div>

            <form className="profile-edit-form" onSubmit={handleCreateContact}>
              <h3>Add contact</h3>
              <div className="field-grid">
                <div>
                  <label htmlFor="c-name">Name</label>
                  <input
                    id="c-name"
                    required
                    value={contactName}
                    onChange={(e) => setContactName(e.target.value)}
                    placeholder="Alex Rivera"
                  />
                </div>
                <div>
                  <label htmlFor="c-role">Role</label>
                  <input
                    id="c-role"
                    required
                    value={contactRole}
                    onChange={(e) => setContactRole(e.target.value)}
                    placeholder="Engineering Recruiter"
                  />
                </div>
                <div>
                  <label htmlFor="c-company">Company</label>
                  <input
                    id="c-company"
                    required
                    value={contactCompany}
                    onChange={(e) => setContactCompany(e.target.value)}
                    placeholder="Acme Corp"
                  />
                </div>
                <div>
                  <label htmlFor="c-url">Public profile URL</label>
                  <input
                    id="c-url"
                    value={contactUrl}
                    onChange={(e) => setContactUrl(e.target.value)}
                    placeholder="https://www.linkedin.com/in/..."
                  />
                </div>
                <div>
                  <label htmlFor="c-prov">Provenance</label>
                  <input
                    id="c-prov"
                    required
                    value={contactProvenance}
                    onChange={(e) => setContactProvenance(e.target.value)}
                  />
                </div>
              </div>
              <button type="submit" className="secondary">
                Save contact
              </button>
            </form>

            <form className="discover-bar" onSubmit={handleGenerateDraft}>
              <select
                aria-label="Outreach contact"
                value={draftContactId}
                onChange={(e) => setDraftContactId(e.target.value)}
                required
              >
                <option value="">Select contact…</option>
                {contacts.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name} ({c.company})
                  </option>
                ))}
              </select>
              <select
                aria-label="Template type"
                value={draftTemplate}
                onChange={(e) => setDraftTemplate(e.target.value as OutreachTemplateType)}
              >
                <option value="recruiter">Recruiter</option>
                <option value="founder">Founder</option>
                <option value="referral">Referral</option>
              </select>
              <select
                aria-label="Optional target job"
                value={draftJobId}
                onChange={(e) => setDraftJobId(e.target.value)}
              >
                <option value="">Optional job context…</option>
                {jobs.map((j) => (
                  <option key={j.id} value={j.id}>
                    {j.title}
                  </option>
                ))}
              </select>
              <button type="submit" className="button small">
                Generate draft
              </button>
            </form>

            {drafts.length === 0 ? (
              <div className="empty">
                <h2>No outreach drafts yet</h2>
                <p>Add a contact above and generate a draft grounded in your approved facts.</p>
              </div>
            ) : (
              <div className="timeline">
                {drafts.map((d) => (
                  <article key={d.id} className="app-row">
                    <span className="dot" />
                    <div className="app-content">
                      <div className="app-top">
                        <div>
                          <strong>{d.subject}</strong>
                          <p className="meta-line">
                            Template: {d.template_type} · Status: {d.status}
                            {d.gmail_ready ? ' · Gmail draft ready (send disabled)' : ''}
                          </p>
                        </div>
                        <div className="action-pair">
                          <button
                            type="button"
                            className="secondary"
                            onClick={() => {
                              setEditingDraftId(d.id)
                              setEditingSubject(d.subject)
                              setEditingBody(d.body)
                            }}
                          >
                            Edit
                          </button>
                          {d.status !== 'approved' && (
                            <button
                              type="button"
                              className="approve"
                              onClick={() => handleApproveDraft(d.id)}
                            >
                              Approve draft
                            </button>
                          )}
                        </div>
                      </div>
                      {editingDraftId === d.id ? (
                        <div className="draft-editor">
                          <input
                            value={editingSubject}
                            onChange={(e) => setEditingSubject(e.target.value)}
                          />
                          <textarea
                            className="studio-textarea"
                            rows={5}
                            value={editingBody}
                            onChange={(e) => setEditingBody(e.target.value)}
                          />
                          <div className="action-pair">
                            <button
                              type="button"
                              className="button small"
                              onClick={() => handleSaveDraftEdit(d.id)}
                            >
                              Save draft
                            </button>
                            <button
                              type="button"
                              className="text-btn"
                              onClick={() => setEditingDraftId(null)}
                            >
                              Cancel
                            </button>
                          </div>
                        </div>
                      ) : (
                        <p className="job-description">{d.body}</p>
                      )}
                    </div>
                  </article>
                ))}
              </div>
            )}
          </section>
        )}

        {view === 'activity' && (
          <section className="panel">
            <div className="panel-heading">
              <div>
                <p className="eyebrow">Supervisor, approvals &amp; audit log</p>
                <h1>
                  Agent <span className="heading-accent">activity.</span>
                </h1>
                <p>
                  Real orchestrated workflows, human approval waits, execution logs, and audit
                  events.
                </p>
              </div>
            </div>

            <h2>Human approval queue ({approvals.filter((a) => a.status === 'pending').length} pending)</h2>
            {approvals.length === 0 ? (
              <p className="muted-copy">No approval requests yet.</p>
            ) : (
              <div className="timeline">
                {approvals.map((a) => (
                  <article key={a.id} className="app-row">
                    <span className={a.status === 'invalidated' ? 'dot failed' : 'dot'} />
                    <div className="app-content">
                      <div className="app-top">
                        <div>
                          <strong>
                            {a.action_type} · <span className="pill">{a.status}</span>
                          </strong>
                          <p>{a.proposed_action}</p>
                          <p className="meta-line">
                            Artifact v{a.artifact_version} · Hash {a.payload_hash.slice(0, 12)}… ·{' '}
                            {formatDate(a.created_at)}
                          </p>
                        </div>
                        {a.status === 'pending' && (
                          <div className="action-pair">
                            <button
                              type="button"
                              className="approve active"
                              onClick={() => handleApprovalDecision(a.id, 'approved')}
                            >
                              Approve
                            </button>
                            <button
                              type="button"
                              className="text-btn danger"
                              onClick={() => handleApprovalDecision(a.id, 'rejected')}
                            >
                              Reject
                            </button>
                          </div>
                        )}
                      </div>
                    </div>
                  </article>
                ))}
              </div>
            )}

            <h2>Orchestrated workflows</h2>
            {workflows.length === 0 ? (
              <p className="muted-copy">
                No orchestrated workflows yet. Open any job in Discover and click &ldquo;Run
                orchestrated pipeline&rdquo;.
              </p>
            ) : (
              <div className="timeline">
                {workflows.map((wf) => (
                  <article key={wf.id} className="app-row">
                    <span className={wf.status === 'failed' ? 'dot failed' : 'dot'} />
                    <div className="app-content">
                      <div className="app-top">
                        <div>
                          <strong>
                            {wf.workflow_type} · <span className="pill">{wf.status}</span>
                          </strong>
                          <p className="meta-line">
                            Stage: {wf.current_stage} · Key: {wf.idempotency_key}
                          </p>
                          {wf.error_message && <p className="form-note error">{wf.error_message}</p>}
                        </div>
                        <div className="action-pair">
                          {(wf.status === 'running' || wf.status === 'waiting_for_approval') && (
                            <button
                              type="button"
                              className="text-btn danger"
                              onClick={() => handleCancelWorkflow(wf.id)}
                            >
                              Cancel
                            </button>
                          )}
                          {wf.status === 'failed' && (
                            <button
                              type="button"
                              className="secondary"
                              onClick={() => handleRetryWorkflow(wf.id)}
                            >
                              Retry
                            </button>
                          )}
                        </div>
                      </div>
                      {wf.steps.length > 0 && (
                        <ul className="event-history">
                          {wf.steps.map((s) => (
                            <li key={s.id}>
                              <strong>{s.agent_name}</strong> [{s.stage}] ({s.status}): {s.summary}
                            </li>
                          ))}
                        </ul>
                      )}
                    </div>
                  </article>
                ))}
              </div>
            )}

            <h2>Recent agent runs &amp; audit trail</h2>
            {agentRuns.length === 0 && auditEvents.length === 0 ? (
              <div className="empty">
                <h2>No agent runs yet</h2>
                <p>Run job discovery, matching, or a pipeline to see recorded execution history.</p>
              </div>
            ) : (
              <div className="timeline">
                {agentRuns.map((run) => (
                  <article key={run.id} className="app-row">
                    <span className={run.status === 'failed' ? 'dot failed' : 'dot'} />
                    <div className="app-content">
                      <div className="app-top">
                        <div>
                          <strong>
                            {run.type} · <span className="pill">{run.status}</span>
                          </strong>
                          <p>{run.summary}</p>
                          {run.error_message && (
                            <p className="form-note error">{run.error_message}</p>
                          )}
                          <p className="meta-line">
                            Started: {formatDate(run.created_at)} · Completed:{' '}
                            {formatDate(run.completed_at)}
                          </p>
                        </div>
                        {run.retryable && (
                          <button
                            type="button"
                            className="secondary"
                            disabled={retryingRunId === run.id}
                            onClick={() => handleRetryRun(run.id)}
                          >
                            {retryingRunId === run.id ? 'Retrying…' : 'Retry'}
                          </button>
                        )}
                      </div>
                    </div>
                  </article>
                ))}
                {auditEvents.slice(0, 10).map((ev) => (
                  <article key={ev.id} className="app-row">
                    <span className="dot" />
                    <div className="app-content">
                      <strong>
                        Audit: {ev.actor} → {ev.action}
                      </strong>
                      <p className="meta-line">
                        {ev.resource_type}:{ev.resource_id} · {formatDate(ev.created_at)}
                      </p>
                    </div>
                  </article>
                ))}
              </div>
            )}
          </section>
        )}
        {view === 'sources' && (
          <section className="panel">
            <div className="panel-heading">
              <div>
                <p className="eyebrow">Sources &amp; LLM configuration</p>
                <h1>
                  Integrations <span className="heading-accent">&amp; health.</span>
                </h1>
                <p>
                  Only permitted APIs and public feeds are enabled. Sources requiring partner
                  authorization remain explicitly disabled.
                </p>
              </div>
            </div>

            {llmStatus && (
              <div className="profile-edit-form">
                <h3>LLM provider status</h3>
                <p className="meta-line">
                  Configured: <strong>{llmStatus.configured ? 'Yes' : 'No (using deterministic fallback)'}</strong> ·
                  Provider: <strong>{llmStatus.provider || 'none'}</strong> · Model:{' '}
                  <strong>{llmStatus.model || llmStatus.fallback_mode}</strong> · Timeout:{' '}
                  {llmStatus.timeout_seconds}s · Max retries: {llmStatus.max_retries}
                </p>
              </div>
            )}

            <div className="timeline">
              {sources.map((s) => (
                <article key={s.provider} className="app-row">
                  <span className={s.health === 'degraded' ? 'dot failed' : 'dot'} />
                  <div className="app-content">
                    <div className="app-top">
                      <div>
                        <strong>
                          {s.display_name} · <span className="pill">{s.auth_status}</span>
                        </strong>
                        <p className="meta-line">
                          Category: {s.category} · Method: {s.integration_method} · Health:{' '}
                          {s.health} · Imported: {s.jobs_imported}
                        </p>
                        {s.last_sync_at && (
                          <p className="meta-line">Last sync: {formatDate(s.last_sync_at)}</p>
                        )}
                        {s.last_error && <p className="form-note error">{s.last_error}</p>}
                      </div>
                      {s.docs && (
                        <a href={s.docs} target="_blank" rel="noopener noreferrer" className="text-btn">
                          Docs ↗
                        </a>
                      )}
                    </div>
                  </div>
                </article>
              ))}
            </div>
          </section>
        )}
      </div>
    </main>
  )
}

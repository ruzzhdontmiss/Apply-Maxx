import { FormEvent, useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { api, setUnauthorizedHandler, validateLinkedinUrl } from './api/client'
import type { User } from './api/types'
import { AuthGate } from './components/AuthGate'
import { ArrowIcon, BrandMark, OfferLetterHero } from './components/Brand'
import { Workspace } from './components/Workspace'
import './styles.css'
import './workspace.css'
import './overrides.css'

const JOURNEY_STEPS = [
  {
    num: '01',
    title: 'Discover opportunities',
    body: 'Aggregate live roles from Greenhouse, Lever, Ashby, Remotive, RemoteOK, Arbeitnow, Adzuna, and Jooble with honest posting-date freshness.',
  },
  {
    num: '02',
    title: 'Understand your job match',
    body: 'Deterministic scoring compares job requirements against your approved profile facts—never fabricated claims.',
  },
  {
    num: '03',
    title: 'Build tailored resumes',
    body: 'Generate immutable, job-specific resume versions grounded strictly in verified facts and export clean PDFs.',
  },
  {
    num: '04',
    title: 'Prepare applications and outreach',
    body: 'Draft recruiter, founder, and referral outreach grounded in your evidence—with explicit human approval before anything leaves.',
  },
  {
    num: '05',
    title: 'Track your progress',
    body: 'Follow every application through Preparing, Awaiting Approval, Submission Unverified, and Submitted with append-only history.',
  },
  {
    num: '06',
    title: 'Move towards your next offer',
    body: 'Coordinate research, matching, and preparation in one calm workspace while you stay in control of every decision.',
  },
]

export function App() {
  const [user, setUser] = useState<User | null>(null)
  const [checkingSession, setCheckingSession] = useState(true)
  const [authMode, setAuthMode] = useState<'sign-in' | 'sign-up' | null>(null)
  const [url, setUrl] = useState('')
  const [prefillLinkedinUrl, setPrefillLinkedinUrl] = useState<string | undefined>(undefined)
  const [error, setError] = useState('')

  useEffect(() => {
    setUnauthorizedHandler(() => {
      setUser(null)
      setAuthMode('sign-in')
    })
    let active = true
    api
      .me()
      .then((me) => {
        if (active) setUser(me)
      })
      .catch(() => {
        if (active) setUser(null)
      })
      .finally(() => {
        if (active) setCheckingSession(false)
      })
    return () => {
      active = false
      setUnauthorizedHandler(null)
    }
  }, [])

  if (checkingSession) {
    return (
      <main className="auth-shell">
        <div className="auth-card">
          <div className="brand-lockup">
            <BrandMark size={20} />
            <span>Apply-Maxx</span>
          </div>
          <p className="auth-sub" style={{ marginTop: 16 }}>
            Checking session…
          </p>
        </div>
      </main>
    )
  }

  if (user) {
    return (
      <Workspace
        user={user}
        initialLinkedinUrl={prefillLinkedinUrl}
        onSignedOut={() => {
          setUser(null)
          setAuthMode(null)
          setPrefillLinkedinUrl(undefined)
        }}
      />
    )
  }

  if (authMode) {
    return (
      <AuthGate
        initialMode={authMode}
        prefillLinkedinUrl={prefillLinkedinUrl}
        onAuthenticated={(authenticatedUser, notedUrl) => {
          setUser(authenticatedUser)
          setPrefillLinkedinUrl(notedUrl)
          setAuthMode(null)
        }}
        onBack={() => setAuthMode(null)}
      />
    )
  }

  const handleHeroSubmit = (e: FormEvent) => {
    e.preventDefault()
    const validation = validateLinkedinUrl(url)
    if (validation) {
      setError(validation)
      return
    }
    try {
      const parsed = new URL(url.trim())
      if (!parsed.hostname.endsWith('linkedin.com')) {
        setError('Enter a public LinkedIn profile URL.')
        return
      }
      setPrefillLinkedinUrl(parsed.toString())
      setAuthMode('sign-up')
    } catch {
      setError('Enter a public LinkedIn profile URL.')
    }
  }

  return (
    <main>
      <header className="site-nav wrap">
        <a className="brand-lockup" href="#top">
          <BrandMark size={22} />
          <span>Apply-Maxx</span>
        </a>
        <nav className="nav-center" aria-label="Primary">
          <a href="#how">How it works</a>
          <a href="#preview">Platform</a>
          <a href="#trust">Evidence-first</a>
        </nav>
        <div className="nav-right">
          <button type="button" className="btn-ghost" onClick={() => setAuthMode('sign-in')}>
            Login
          </button>
          <button type="button" className="btn-primary sm" onClick={() => setAuthMode('sign-up')}>
            Get started <ArrowIcon />
          </button>
        </div>
      </header>

      <section className="landing-hero wrap" id="top">
        <div className="hero-kicker">
          <span className="hero-kicker-dot" />
          Evidence-first career workspace
        </div>
        <h1>Your next offer letter starts here.</h1>
        <p className="landing-lede">
          Discover opportunities, build stronger applications and turn your career ambitions into your
          next big move.
        </p>

        <div className="hero-ctas">
          <button type="button" className="btn-primary" onClick={() => setAuthMode('sign-up')}>
            Find my next opportunity <ArrowIcon />
          </button>
          <a className="btn-secondary" href="#how">
            See how it works
          </a>
        </div>

        <form className="hero-linkedin-bar" onSubmit={handleHeroSubmit}>
          <input
            value={url}
            onChange={(e) => {
              setUrl(e.target.value)
              setError('')
            }}
            placeholder="Paste your LinkedIn profile URL (optional)"
            aria-label="LinkedIn profile URL"
          />
          <button type="submit" className="btn-primary sm">
            Build profile
          </button>
        </form>
        <p className={error ? 'hero-note error' : 'hero-note'}>
          {error || 'Private PDF resume parsing, deterministic match scoring, and human-approved actions.'}
        </p>

        <OfferLetterHero />
      </section>

      <section className="editorial-section wrap" id="how">
        <div className="section-header">
          <div>
            <div className="section-kicker">The workflow</div>
            <h2>From discovery to offer letter.</h2>
          </div>
          <p>
            Every stage is transparent, auditable, and grounded in candidate facts you have
            explicitly reviewed and approved.
          </p>
        </div>

        <div className="journey-grid">
          {JOURNEY_STEPS.map((step) => (
            <article className="journey-item" key={step.num}>
              <span className="journey-num">{step.num}</span>
              <h3>{step.title}</h3>
              <p>{step.body}</p>
            </article>
          ))}
        </div>
      </section>

      <section className="preview-band" id="preview">
        <div className="wrap preview-grid">
          <div id="trust">
            <div className="section-kicker">Evidence before persuasion</div>
            <h2>Clarity without false certainty.</h2>
            <p>
              Apply-Maxx separates verified skills from missing information, keeps external
              submissions disabled by default, and lets you inspect every source URL and approval
              record before taking action.
            </p>
            <button type="button" className="btn-secondary" onClick={() => setAuthMode('sign-in')}>
              Open workspace <ArrowIcon />
            </button>
          </div>

          <div className="preview-surface">
            <div className="preview-row">
              <div>
                <strong>1. Approved candidate evidence</strong>
                <div className="hero-note">Python, FastAPI, PostgreSQL · Verified by candidate</div>
              </div>
              <span className="preview-score">Approved</span>
            </div>
            <div className="preview-row">
              <div>
                <strong>2. Deterministic match estimate</strong>
                <div className="hero-note">Required &amp; preferred coverage · Missing terms flagged</div>
              </div>
              <span className="preview-score">84/100</span>
            </div>
            <div className="preview-row">
              <div>
                <strong>3. Tailored resume &amp; approval gate</strong>
                <div className="hero-note">Immutable PDF v1 · External actions require sign-off</div>
              </div>
              <span className="preview-score">Ready</span>
            </div>
          </div>
        </div>
      </section>

      <section className="final-cta wrap">
        <h2>Make your next move with confidence.</h2>
        <p>
          Create your private workspace, review your extracted facts, and start discovering live
          roles.
        </p>
        <button type="button" className="btn-primary" onClick={() => setAuthMode('sign-up')}>
          Get started <ArrowIcon />
        </button>
      </section>

      <footer className="site-footer wrap">
        <a className="brand-lockup" href="#top">
          <BrandMark size={18} />
          <span>Apply-Maxx</span>
        </a>
        <span>Evidence-first career workspace · Human-controlled applications</span>
      </footer>
    </main>
  )
}

const rootEl = document.getElementById('root')
if (rootEl) {
  createRoot(rootEl).render(<App />)
}

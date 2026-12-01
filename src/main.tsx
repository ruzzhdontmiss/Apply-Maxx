import { FormEvent, useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { api, setUnauthorizedHandler, validateLinkedinUrl } from './api/client'
import type { User } from './api/types'
import { AuthGate } from './components/AuthGate'
import { Workspace } from './components/Workspace'
import './styles.css'
import './workspace.css'
import './overrides.css'

function Mark() {
  return (
    <span className="mark">
      <i />
      <i />
      <i />
    </span>
  )
}

function Arrow() {
  return (
    <svg viewBox="0 0 20 20" aria-hidden="true">
      <path d="M3 10h13M11 4l6 6-6 6" />
    </svg>
  )
}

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
          <p className="eyebrow">Apply-Maxx</p>
          <h1>Checking session…</h1>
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
      <nav className="nav wrap">
        <a className="brand" href="#top">
          <Mark />
          Apply-Maxx
        </a>
        <div className="nav-links">
          <a href="#how">How it works</a>
          <a href="#features">Features</a>
        </div>
        <div className="nav-actions">
          <button type="button" className="text-btn" onClick={() => setAuthMode('sign-in')}>
            Sign in
          </button>
          <button type="button" className="button small" onClick={() => setAuthMode('sign-up')}>
            Get started <Arrow />
          </button>
        </div>
      </nav>

      <section className="hero wrap" id="top">
        <div className="orb orb-one" />
        <div className="orb orb-two" />
        <div className="plane plane-one" />
        <div className="eyebrow">
          <span className="pulse" />
          Your AI-powered career workspace
        </div>
        <h1>
          Find the jobs
          <br />
          that would <em>hire you.</em>
        </h1>
        <p className="lede">
          Discover relevant opportunities, understand your fit, and prepare better applications —
          with an AI agent working alongside you.
        </p>
        <form className="profile-form" onSubmit={handleHeroSubmit}>
          <input
            value={url}
            onChange={(e) => {
              setUrl(e.target.value)
              setError('')
            }}
            placeholder="Paste your LinkedIn profile URL"
          />
          <button type="submit">
            Build my profile <Arrow />
          </button>
        </form>
        <button type="button" className="upload" onClick={() => setAuthMode('sign-up')}>
          Or create an account and upload your PDF resume
        </button>
        <p className={error ? 'form-note error' : 'form-note'}>
          {error || 'Evidence-first onboarding — private storage and HTTP-only session cookies.'}
        </p>
        <div className="trustline">
          <span>Evidence-first AI</span>
          <span>Human-controlled applications</span>
          <span>Your profile, your decisions</span>
        </div>
      </section>

      <section className="process wrap" id="how">
        <div className="section-kicker">A clearer way forward</div>
        <div className="section-head">
          <h2>
            Less searching.
            <br />
            <em>More direction.</em>
          </h2>
          <p>
            Apply-Maxx turns a job search into a considered, visible workflow — while you stay in
            control.
          </p>
        </div>
      </section>

      <section className="feature-band" id="features">
        <div className="wrap feature-layout">
          <div>
            <div className="section-kicker light">What work looks like</div>
            <h2>
              Your search,
              <br />
              <em>with context.</em>
            </h2>
            <p>
              Every suggestion connects back to approved evidence. You can see what matches and
              what remains unknown.
            </p>
            <button type="button" className="text-link" onClick={() => setAuthMode('sign-in')}>
              Sign in to workspace <Arrow />
            </button>
          </div>
          <div className="work-card">
            <p className="eyebrow">Match explanation</p>
            <h3>Product Designer</h3>
            <strong>
              82<small>/100</small>
            </strong>
            <p>Evidence you approved · Missing information stays unknown.</p>
          </div>
        </div>
      </section>

      <footer className="footer wrap">
        <a className="brand" href="#top">
          <Mark />
          Apply-Maxx
        </a>
        <p>Career clarity, built on your evidence.</p>
      </footer>
    </main>
  )
}

const rootEl = document.getElementById('root')
if (rootEl) {
  createRoot(rootEl).render(<App />)
}

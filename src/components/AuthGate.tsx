import { FormEvent, useState } from 'react'
import { ApiError, api } from '../api/client'
import type { User } from '../api/types'

interface AuthGateProps {
  initialMode?: 'sign-in' | 'sign-up'
  prefillLinkedinUrl?: string
  onAuthenticated: (user: User, prefillLinkedinUrl?: string) => void
  onBack: () => void
}

export function AuthGate({
  initialMode = 'sign-in',
  prefillLinkedinUrl,
  onAuthenticated,
  onBack,
}: AuthGateProps) {
  const [mode, setMode] = useState<'sign-in' | 'sign-up'>(initialMode)
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault()
    setError('')
    setSubmitting(true)
    try {
      const user =
        mode === 'sign-up'
          ? await api.signUp(email, password)
          : await api.signIn(email, password)
      onAuthenticated(user, prefillLinkedinUrl)
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message)
      } else {
        setError('Unable to reach the authentication service.')
      }
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <main className="auth-shell">
      <div className="auth-card">
        <div className="auth-top">
          <button type="button" className="text-btn" onClick={onBack}>
            ← Back to overview
          </button>
          <span className="eyebrow">HTTP-only cookie session</span>
        </div>

        <h1>
          {mode === 'sign-up' ? (
            <>
              Create your <em>workspace.</em>
            </>
          ) : (
            <>
              Welcome <em>back.</em>
            </>
          )}
        </h1>
        <p className="auth-sub">
          {mode === 'sign-up'
            ? 'Your profile, private resume, and applications are isolated to your account.'
            : 'Sign in to restore your verified profile facts, saved jobs, and applications.'}
        </p>

        {prefillLinkedinUrl && (
          <p className="notice">
            LinkedIn URL noted ({prefillLinkedinUrl}). It will be saved to your profile after sign-in.
          </p>
        )}

        <form className="auth-form" onSubmit={handleSubmit}>
          <label htmlFor="auth-email">Email</label>
          <input
            id="auth-email"
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@example.com"
          />

          <label htmlFor="auth-password">Password (minimum 12 characters)</label>
          <input
            id="auth-password"
            type="password"
            autoComplete={mode === 'sign-up' ? 'new-password' : 'current-password'}
            minLength={12}
            maxLength={128}
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="At least 12 characters"
          />

          {error && (
            <p className="form-note error" role="alert">
              {error}
            </p>
          )}

          <button type="submit" className="button" disabled={submitting}>
            {submitting
              ? 'Authenticating…'
              : mode === 'sign-up'
                ? 'Create account'
                : 'Sign in'}
          </button>
        </form>

        <div className="auth-switch">
          {mode === 'sign-in' ? (
            <button
              type="button"
              className="text-btn"
              onClick={() => {
                setMode('sign-up')
                setError('')
              }}
            >
              Need an account? Sign up
            </button>
          ) : (
            <button
              type="button"
              className="text-btn"
              onClick={() => {
                setMode('sign-in')
                setError('')
              }}
            >
              Already have an account? Sign in
            </button>
          )}
        </div>
      </div>
    </main>
  )
}

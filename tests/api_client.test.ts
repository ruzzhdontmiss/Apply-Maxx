import assert from 'node:assert/strict'
import { afterEach, describe, it } from 'node:test'
import {
  ApiError,
  api,
  setUnauthorizedHandler,
  validateCredentials,
  validateLinkedinUrl,
  validatePdfFile,
} from '../src/api/client.ts'

const originalFetch = globalThis.fetch

afterEach(() => {
  globalThis.fetch = originalFetch
  setUnauthorizedHandler(null)
})

describe('API client validation & error handling', () => {
  it('validates credentials, LinkedIn URLs, and PDF files', () => {
    assert.ok(validateCredentials('bad-email', 'short') !== null)
    assert.equal(validateCredentials('ada@example.com', 'correct-horse-battery-staple'), null)

    assert.equal(validateLinkedinUrl(''), null)
    assert.equal(validateLinkedinUrl('https://www.linkedin.com/in/ada'), null)
    assert.ok(validateLinkedinUrl('ftp://example.com') !== null)

    const badFile = new File([new Uint8Array(10)], 'notes.txt', { type: 'text/plain' })
    assert.ok(validatePdfFile(badFile) !== null)

    const goodPdf = new File([new Uint8Array(128)], 'resume.pdf', { type: 'application/pdf' })
    assert.equal(validatePdfFile(goodPdf), null)
  })

  it('sends credentials: include and parses X-Total-Count on listJobs', async () => {
    let capturedInit: RequestInit | undefined
    globalThis.fetch = (async (_input: RequestInfo | URL, init?: RequestInit) => {
      capturedInit = init
      return new Response(JSON.stringify([{ id: 'j1', title: 'Engineer', saved: false }]), {
        status: 200,
        headers: {
          'Content-Type': 'application/json',
          'X-Total-Count': '42',
        },
      })
    }) as typeof fetch

    const page = await api.listJobs({ q: 'Engineer', limit: 20, offset: 0 })
    assert.equal(capturedInit?.credentials, 'include')
    assert.equal(page.total, 42)
    assert.equal(page.items.length, 1)
  })

  it('handles 401, 403, 404, 422, and 500 responses and triggers unauthorized hook', async () => {
    let unauthorizedCalled = false
    setUnauthorizedHandler(() => {
      unauthorizedCalled = true
    })

    for (const status of [401, 403, 404, 422, 500]) {
      globalThis.fetch = (async () =>
        new Response(JSON.stringify({ detail: `Error ${status}` }), {
          status,
          headers: { 'Content-Type': 'application/json' },
        })) as typeof fetch

      await assert.rejects(
        () => api.getProfile(),
        (err: unknown) => err instanceof ApiError && err.status === status && err.message === `Error ${status}`,
      )
    }
    assert.equal(unauthorizedCalled, true)
  })
})

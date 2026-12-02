import { FormEvent, KeyboardEvent, useState } from 'react'
import { ApiError, api } from '../api/client'
import type { JobListing, LlmStatusRecord } from '../api/types'
import { ArrowIcon } from './Brand'

interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  text: string
  meta?: string
}

const SUGGESTED_PROMPTS = [
  'Which jobs best match my profile?',
  'Find AI/ML or Python roles posted this week.',
  'How can I improve my resume for my top match?',
  'Prepare me for an engineering interview.',
  'Draft an outreach strategy for my target companies.',
]

interface CopilotChatProps {
  jobs: JobListing[]
  llmStatus: LlmStatusRecord | null
}

export function CopilotChat({ jobs, llmStatus }: CopilotChatProps) {
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [input, setInput] = useState('')
  const [attachedJobId, setAttachedJobId] = useState('')
  const [sending, setSending] = useState(false)
  const [error, setError] = useState('')

  const sendQuestion = async (questionText: string) => {
    const trimmed = questionText.trim()
    if (!trimmed || sending) return
    setError('')
    setSending(true)
    const userMsg: ChatMessage = {
      id: crypto.randomUUID(),
      role: 'user',
      text: trimmed,
    }
    setMessages((prev) => [...prev, userMsg])
    setInput('')

    try {
      const res = await api.askCopilot(trimmed, attachedJobId || undefined)
      const meta = res.fallback_used
        ? `Grounded summary (${res.model}) · No live LLM response used`
        : `${res.provider} · ${res.model} · ${res.latency_ms}ms`
      setMessages((prev) => [
        ...prev,
        {
          id: crypto.randomUUID(),
          role: 'assistant',
          text: res.answer_markdown,
          meta,
        },
      ])
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to reach Apply-Maxx Copilot.')
    } finally {
      setSending(false)
    }
  }

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault()
    void sendQuestion(input)
  }

  const handleKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      void sendQuestion(input)
    }
  }

  return (
    <section className="copilot-shell" aria-label="Ask Apply-Maxx Copilot">
      <div>
        <p className="eyebrow">Ask Apply-Maxx</p>
        <h2>Grounded career copilot</h2>
        <p className="muted-copy">
          {llmStatus?.configured
            ? `Connected to ${llmStatus.provider} (${llmStatus.model}). Answers cite only your approved facts and discovered roles.`
            : 'No live LLM key is configured on the server; responses use your deterministic grounded workspace summary.'}
        </p>
      </div>

      {messages.length === 0 && (
        <div className="copilot-prompts">
          {SUGGESTED_PROMPTS.map((prompt) => (
            <button
              key={prompt}
              type="button"
              className="copilot-prompt-btn"
              onClick={() => void sendQuestion(prompt)}
              disabled={sending}
            >
              {prompt}
            </button>
          ))}
        </div>
      )}

      {messages.length > 0 && (
        <div className="copilot-thread">
          {messages.map((m) => (
            <article key={m.id} className={`copilot-msg ${m.role}`}>
              {m.meta && <div className="copilot-msg-meta">{m.meta}</div>}
              <div style={{ whiteSpace: 'pre-wrap' }}>{m.text}</div>
            </article>
          ))}
        </div>
      )}

      {error && (
        <p className="hero-note error" role="alert">
          {error}
        </p>
      )}

      <form className="copilot-composer" onSubmit={handleSubmit}>
        <textarea
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Ask Apply-Maxx about matching roles, resume gaps, interview prep, or outreach…"
          aria-label="Ask Apply-Maxx"
          disabled={sending}
        />
        <div className="copilot-controls">
          <select
            aria-label="Attach job context"
            value={attachedJobId}
            onChange={(e) => setAttachedJobId(e.target.value)}
          >
            <option value="">Attach a job for context (optional)</option>
            {jobs.slice(0, 25).map((j) => (
              <option key={j.id} value={j.id}>
                {j.title} — {j.company}
              </option>
            ))}
          </select>
          <button type="submit" className="btn-primary sm" disabled={sending || !input.trim()}>
            {sending ? 'Thinking…' : 'Ask Apply-Maxx'} <ArrowIcon />
          </button>
        </div>
      </form>
    </section>
  )
}

import { useEffect, useState } from 'react'
import { Sparkles } from 'lucide-react'
import { askAssistant, errorMessage, getAssistantStatus } from '../services/api'

const TOPICS = [
  ['why_held', 'Why was this held?'],
  ['check_next', 'What should I check?'],
  ['meaning', 'What do the signs mean?'],
  ['evidence', 'Evidence for and against'],
]
const BUTTON = 'rounded-full bg-white px-4 py-1.5 text-sm hover:bg-accent hover:text-white disabled:opacity-50'
const noteFor = (a) =>
  a.source === 'ai'
    ? `${a.provider || 'AI'} draft. Check the facts before deciding.`
    : a.source === 'template'
      ? 'Template answer, built from the system’s own facts. Not AI.'
      : null

/** Advice for one flagged payment. It explains; the analyst decides. */
export default function CaseAssistant({ id }) {
  const [answer, setAnswer] = useState(null)
  const [question, setQuestion] = useState('')
  const [busy, setBusy] = useState(false)
  const [status, setStatus] = useState(null)

  useEffect(() => {
    getAssistantStatus().then(setStatus).catch(() => setStatus(null))
  }, [])

  async function ask(label, body) {
    setBusy(true)
    try {
      const result = await askAssistant(id, body)
      setAnswer({ label, ...result })
    } catch (e) {
      setAnswer({ label, source: 'unavailable', text: errorMessage(e) })
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="mt-3 rounded-2xl bg-white/50 p-4">
      <div className="flex flex-wrap items-center gap-2">
        <Sparkles className="h-4 w-4" aria-hidden="true" />
        <p className="text-sm font-semibold">Case assistant</p>
        <p className="text-xs text-muted">Advice only. You make the decision.</p>
        {status && (
          <span className={`ml-auto rounded-full px-3 py-0.5 text-xs font-medium ${
            status.configured ? 'bg-green-100 text-green-800' : 'bg-white text-muted'}`}>
            {status.configured ? `${status.provider} connected` : 'Gemini not set up: templates only'}
          </span>
        )}
      </div>
      <div className="mt-3 flex flex-wrap gap-2">
        <button type="button" disabled={busy} onClick={() => ask('Summary', {})}
          className="rounded-full bg-accent px-4 py-1.5 text-sm font-medium text-white disabled:opacity-50">
          Summarise this case
        </button>
        {TOPICS.map(([topic, label]) => (
          <button key={topic} type="button" className={BUTTON} disabled={busy}
            onClick={() => ask(label, { topic })}>
            {label}
          </button>
        ))}
      </div>
      <details className="mt-3">
        <summary className="cursor-pointer text-sm text-muted">Ask your own question</summary>
        <form
          className="mt-2 flex flex-wrap gap-2"
          onSubmit={(e) => {
            e.preventDefault()
            if (question.trim()) ask(question.trim(), { question: question.trim() })
          }}
        >
          <input
            className="min-w-48 flex-1 rounded-full border border-line bg-white px-4 py-1.5 text-sm"
            aria-label="Your question"
            placeholder="For example: how many payments went to this account?"
            maxLength={200}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
          />
          <button type="submit" className={BUTTON} disabled={busy || !question.trim()}>Ask</button>
        </form>
      </details>
      <div aria-live="polite" className="mt-3">
        {busy && <p className="text-sm text-muted">Thinking…</p>}
        {!busy && answer && (
          <div key={answer.label + answer.text} className="animate-rise rounded-xl bg-white p-3 text-sm">
            <p className="text-xs font-semibold text-muted">{answer.label}</p>
            <p className="mt-1 whitespace-pre-line">{answer.text}</p>
            {noteFor(answer) && <p className="mt-2 text-xs text-muted">{noteFor(answer)}</p>}
            {answer.reason && answer.source === 'template' && (
              <p className="mt-1 text-xs text-warn">Gemini was not used: {answer.reason}</p>
            )}
          </div>
        )}
      </div>
    </div>
  )
}

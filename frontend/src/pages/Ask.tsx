import { useState } from 'react'
import { apiStream, type Source } from '../api'
import { Card, Evidence, Report, Status } from '../components/ui'

type Event =
  | { type: 'sources'; sources: Source[] }
  | { type: 'text'; text: string }
  | { type: 'done' }
  | { type: 'error' }

type Item = { id: number; query: string; answer: string; sources: Source[]; seconds?: number }

// Worded so that they suit a bank, an IT company or a consumer goods company.
const SUGGESTIONS = [
  'What was the net profit in the latest year and the previous year?',
  'What was the total revenue or total income in the latest year?',
  'What was the basic earnings per share?',
  'What is the total dividend per share?',
  'What are the consolidated total assets?',
  'What are the major business risks?',
]

export default function Ask() {
  const [query, setQuery] = useState('')
  const [history, setHistory] = useState<Item[]>([])
  const [loading, setLoading] = useState(false)
  const [searching, setSearching] = useState(false)
  const [error, setError] = useState('')

  async function ask(q: string) {
    if (!q.trim() || loading) return
    setQuery(''); setError(''); setLoading(true); setSearching(true)
    const id = Date.now()
    const start = performance.now()
    const update = (change: Partial<Item>) =>
      setHistory((h) => h.map((item) => (item.id === id ? { ...item, ...change } : item)))
    setHistory((h) => [{ id, query: q, answer: '', sources: [] }, ...h])

    let received = ''
    let shown = 0
    let sources: Source[] = []
    let finished = false
    let failed = false

    // Text can arrive in bursts, so it is revealed a word at a time.
    const typing = new Promise<void>((resolve) => {
      const timer = setInterval(() => {
        if (shown < received.length) {
          shown += received.slice(shown).match(/^\s*\S*\s*/)![0].length
          update({ answer: received.slice(0, shown) })
        } else if (finished) {
          clearInterval(timer)
          resolve()
        }
      }, 35)
    })

    try {
      await apiStream<Event>('/chat/stream', { query: q }, (event) => {
        if (event.type === 'sources') sources = event.sources
        if (event.type === 'text') { received += event.text; setSearching(false) }
        if (event.type === 'done') finished = true
        if (event.type === 'error') failed = true
      })
      if (failed || !finished) throw new Error('Jawab beech mein ruk gaya. Backend terminal check karo aur dobara poochho.')
      await typing
      update({ sources, seconds: (performance.now() - start) / 1000 })
    } catch (e) {
      finished = true
      setError(e instanceof Error ? e.message : String(e))
      setHistory((h) => h.filter((item) => item.id !== id))
      setQuery(q)
    } finally {
      setSearching(false)
      setLoading(false)
    }
  }

  const unasked = SUGGESTIONS.filter((s) => !history.some((item) => item.query === s))

  return (
    <>
      <Card title="Ask the report">
        <form className="askbar" onSubmit={(e) => { e.preventDefault(); ask(query) }}>
          <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Ask about profit, revenue, dividend, risks…" aria-label="Question" />
          <button disabled={loading || !query.trim()}>Ask</button>
        </form>
        {unasked.length > 0 && (
          <>
            <p className="meta">Suggested questions</p>
            <div className="chips">{unasked.map((s) => <button key={s} className="chip" disabled={loading} onClick={() => ask(s)}>{s}</button>)}</div>
          </>
        )}
        <Status loading={searching} error={error} text="Searching the report…" />
      </Card>
      {history.map((item) => (
        <Card key={item.id}>
          <p className="question">{item.query}</p>
          <div aria-live="polite"><Report text={item.answer} /></div>
          {item.seconds !== undefined && <p className="meta">{item.seconds.toFixed(1)} s · hybrid search with reranking</p>}
          <Evidence sources={item.sources} />
        </Card>
      ))}
    </>
  )
}

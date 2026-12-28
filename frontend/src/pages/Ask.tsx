import { useState } from 'react'
import { api, useRequest, type Source } from '../api'
import { Card, Evidence, Report, Status } from '../components/ui'

type Answer = { query: string; answer: string; sources: Source[] }

const SAMPLES = [
  'What was the net profit in FY 2024-25?',
  'What was the Net Interest Margin in FY 2024-25?',
  'What was the Capital Adequacy Ratio as on March 31, 2025?',
  'What are the major business risks?',
]

export default function Ask() {
  const [query, setQuery] = useState('')
  const [history, setHistory] = useState<(Answer & { seconds: number })[]>([])
  const req = useRequest<Answer>()

  async function ask(q: string) {
    if (!q.trim() || req.loading) return
    setQuery(q)
    const start = performance.now()
    const result = await req.run(() => api<Answer>('/chat/query', { query: q }))
    if (result) {
      setHistory((h) => [{ ...result, seconds: (performance.now() - start) / 1000 }, ...h])
      setQuery('')
    }
  }

  return (
    <>
      <Card title="Ask the report">
        <form className="askbar" onSubmit={(e) => { e.preventDefault(); ask(query) }}>
          <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Ask about profit, NPA, capital, risks…" aria-label="Question" />
          <button disabled={req.loading || !query.trim()}>Ask</button>
        </form>
        <div className="chips">{SAMPLES.map((s) => <button key={s} className="chip" onClick={() => ask(s)}>{s}</button>)}</div>
        <Status loading={req.loading} error={req.error} text="Searching the report and writing the answer…" />
      </Card>
      {history.map((item, i) => (
        <Card key={history.length - i}>
          <p className="question">{item.query}</p>
          <Report text={item.answer} />
          <p className="meta">{item.seconds.toFixed(1)} s · hybrid search with reranking</p>
          <Evidence sources={item.sources} />
        </Card>
      ))}
    </>
  )
}

import { useState } from 'react'
import { api, useRequest, type Source } from '../api'
import { Card, Evidence, Report, Stat, Status } from '../components/ui'

type Scores = Record<string, number | string | null>
type Result = { answer: string; metrics?: Scores; judge_result?: Scores; scores?: Scores; sources?: Source[] }

const METHODS = [
  { name: 'Custom metrics', path: '/evaluation/rag', keys: ['context_relevance', 'citation_score', 'answer_completeness', 'overall_rag_score', 'latency_seconds'] },
  { name: 'LLM as judge', path: '/evaluation/judge', keys: ['faithfulness', 'relevance', 'citation_quality', 'completeness', 'overall_score', 'verdict'] },
  { name: 'RAGAS', path: '/ragas/evaluate', keys: ['faithfulness', 'answer_relevancy'] },
]

export default function Evaluation() {
  const [query, setQuery] = useState('What are the major business risks?')
  const [keys, setKeys] = useState<string[]>([])
  const req = useRequest<Result>()
  const scores = req.data?.metrics ?? req.data?.judge_result ?? req.data?.scores

  return (
    <>
      <Card title="Evaluate one question">
        <input value={query} onChange={(e) => setQuery(e.target.value)} aria-label="Evaluation question" />
        <div className="row">
          {METHODS.map((m) => (
            <button key={m.name} disabled={req.loading || !query.trim()} onClick={() => { setKeys(m.keys); req.run(() => api<Result>(m.path, { query })) }}>{m.name}</button>
          ))}
        </div>
        <Status loading={req.loading} error={req.error} text="Running evaluation…" />
      </Card>
      {req.data && (
        <Card title="Result">
          <div className="stats">{keys.map((key) => <Stat key={key} label={key.replace(/_/g, ' ')} value={scores?.[key]} />)}</div>
          {scores?.reason && <p>{scores.reason}</p>}
          <Report text={req.data.answer} />
          <Evidence sources={req.data.sources} />
        </Card>
      )}
      <p className="disclaimer">One question is not a benchmark. RAGAS context precision and recall are left out because the backend sends no reference answer.</p>
    </>
  )
}

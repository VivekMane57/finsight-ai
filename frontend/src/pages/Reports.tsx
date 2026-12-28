import { useState } from 'react'
import { api, useRequest, type Source } from '../api'
import { Card, Evidence, Report, Status } from '../components/ui'

type Result = { summary?: string; credit_report?: string; final_answer?: string; investment_report?: string; sources: Source[] }

const TYPES = [
  { id: 'summary', name: 'Financial summary', path: '/analysis/financial-summary' },
  { id: 'credit', name: 'Credit risk', path: '/analysis/credit-risk' },
  { id: 'agents', name: 'Multi-agent report', path: '/agents/financial-intelligence', body: { query: 'Give a full financial and credit risk assessment.' } },
  { id: 'invest', name: 'Investment analysis', path: '/investment/investment-analysis' },
]

function ReportPanel({ type }: { type: (typeof TYPES)[number] }) {
  const req = useRequest<Result>()
  const d = req.data
  const text = d && (d.summary ?? d.credit_report ?? d.final_answer ?? d.investment_report)
  return (
    <Card title={type.name}>
      <button disabled={req.loading} onClick={() => req.run(() => api<Result>(type.path, type.body))}>Generate report</button>
      <Status loading={req.loading} error={req.error} text="Analysing the report…" />
      {text && <Report text={text} />}
      <Evidence sources={d?.sources} />
    </Card>
  )
}

export default function Reports() {
  const [active, setActive] = useState(TYPES[0].id)
  return (
    <>
      <div className="tabs" role="tablist">
        {TYPES.map((t) => <button key={t.id} role="tab" aria-selected={active === t.id} onClick={() => setActive(t.id)}>{t.name}</button>)}
      </div>
      {TYPES.map((t) => <div key={t.id} hidden={active !== t.id}><ReportPanel type={t} /></div>)}
      <p className="disclaimer">AI-generated analysis for education only. Not lending or investment advice.</p>
    </>
  )
}

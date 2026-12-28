import { useRef, useState } from 'react'
import Documents, { type Indexed } from './pages/Documents'
import Ask from './pages/Ask'
import Reports from './pages/Reports'
import KpisPage from './pages/Kpis'
import CreditRisk from './pages/CreditRisk'
import Evaluation from './pages/Evaluation'

const PAGES = [
  { id: 'docs', name: 'Documents', title: 'Document register' },
  { id: 'reports', name: 'Reports', title: 'Analyst reports' },
  { id: 'kpis', name: 'Financials', title: 'Key financial indicators' },
  { id: 'credit', name: 'Credit Assessment', title: 'Retail credit assessment' },
  { id: 'eval', name: 'Quality Check', title: 'Answer quality check' },
] as const

export default function App() {
  const [page, setPage] = useState<(typeof PAGES)[number]['id']>('docs')
  const [doc, setDoc] = useState<Indexed | null>(null)
  const current = PAGES.find((p) => p.id === page)!
  const enquiry = useRef<HTMLDivElement>(null)
  // The enquiry box appears under Documents after an upload.
  const showEnquiry = page === 'docs' && doc !== null

  function indexed(d: Indexed) {
    setDoc(d)
    setTimeout(() => enquiry.current?.scrollIntoView({ behavior: 'smooth' }), 100)
  }

  // Pages stay mounted so results survive switching sections.
  const views = {
    docs: <Documents doc={doc} onIndexed={indexed} />,
    reports: <Reports />,
    kpis: <KpisPage />,
    credit: <CreditRisk />,
    eval: <Evaluation />,
  }

  return (
    <>
      <header className="masthead">
        <div className="wrap">
          <div><b>FinSight</b><span>Credit &amp; Financial Analysis System</span></div>
          <time>{new Date().toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' })}</time>
        </div>
      </header>
      <nav className="menu">
        <div className="wrap">{PAGES.map((p) => <button key={p.id} aria-current={page === p.id ? 'page' : undefined} onClick={() => setPage(p.id)}>{p.name}</button>)}</div>
      </nav>
      <div className="context">
        <div className="wrap">
          <span>Home / {current.name}</span>
          <span title={doc?.filename}>Document: <b>{doc ? doc.filename : 'not uploaded in this session'}</b></span>
        </div>
      </div>
      <main className="wrap">
        <h1>{current.title}</h1>
        {PAGES.map((p) => <div key={p.id} hidden={page !== p.id}>{views[p.id]}</div>)}
        <div ref={enquiry} hidden={!showEnquiry}><Ask key={doc?.filename ?? ''} /></div>
      </main>
      <footer className="wrap">For analysis and education only. Verify every figure against the source document.</footer>
    </>
  )
}
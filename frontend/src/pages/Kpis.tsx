import { api, useRequest, type Source } from '../api'
import { Card, Evidence, Stat, Status } from '../components/ui'

type Kpis = Record<string, string | number | null>
type Result = { kpis: Kpis; sources: Source[] }
type Metric = {
  key: string; label: string; current: number | null; previous: number | null
  change: number | null; reason: string | null; change_unit: '%' | 'pp'; unit: string | null; page: number | null
}

const MONEY = ['revenue', 'net_profit', 'gross_profit', 'operating_profit', 'total_assets', 'total_liabilities', 'operating_cash_flow', 'free_cash_flow']
const PERCENT = ['revenue_growth', 'operating_margin', 'net_margin']
const LABELS: Record<string, string> = {
  revenue: 'Revenue', net_profit: 'Net profit', gross_profit: 'Gross profit', operating_profit: 'Operating profit',
  total_assets: 'Total assets', total_liabilities: 'Total liabilities', operating_cash_flow: 'Operating cash flow',
  free_cash_flow: 'Free cash flow', revenue_growth: 'Revenue growth', operating_margin: 'Operating margin',
  net_margin: 'Net margin', eps_basic: 'Basic EPS',
}

const format = (n: number) => n.toLocaleString('en-IN')

function hint(m: Metric) {
  if (m.current === null) return `Not found: ${m.reason ?? 'no reason'}`
  const parts = [m.unit ?? '']
  if (m.previous !== null) parts.push(`previous ${format(m.previous)}`)
  if (m.change !== null) parts.push(`${m.change > 0 ? '+' : ''}${m.change}${m.change_unit === 'pp' ? ' pp' : '%'} YoY`)
  if (m.page !== null) parts.push(`PDF page ${m.page}`)
  return parts.filter(Boolean).join(' · ')
}

const CHARTS = [
  { title: 'Ratios: this year and previous year', keys: ['nim', 'gnpa', 'nnpa', 'car', 'casa'] },
  { title: 'Income and balance sheet: this year and previous year', keys: ['nii', 'total_assets', 'deposits', 'advances'] },
]

// Each metric has its own scale, so bars are compared only within one metric.
function Comparison({ metric }: { metric: Metric }) {
  const rows = [
    { name: 'This year', value: metric.current, colour: '#003366' },
    { name: 'Previous year', value: metric.previous, colour: '#9aa9bd' },
  ]
  const max = Math.max(...rows.map((r) => Math.abs(r.value ?? 0))) || 1
  return (
    <div style={{ marginBottom: 16 }}>
      <strong>{metric.label}</strong>
      {rows.map((r) => r.value !== null && (
        <div key={r.name} style={{ display: 'flex', alignItems: 'center', gap: 8, marginTop: 4 }}>
          <span style={{ width: 100, flexShrink: 0 }}>{r.name}</span>
          <div style={{ flex: 1 }}>
            <div style={{ width: `${(Math.abs(r.value) / max) * 100}%`, height: 14, background: r.colour }} />
          </div>
          <span style={{ width: 130, flexShrink: 0, textAlign: 'right' }}>{format(r.value)}</span>
        </div>
      ))}
    </div>
  )
}

function Charts({ metrics }: { metrics: Metric[] }) {
  return (
    <>
      {CHARTS.map((chart) => {
        const found = metrics.filter((m) => chart.keys.includes(m.key) && m.current !== null)
        return found.length > 0 && (
          <div key={chart.title}>
            <h4>{chart.title}</h4>
            {found.map((m) => <Comparison key={m.key} metric={m} />)}
          </div>
        )
      })}
    </>
  )
}

function BankKpis() {
  const req = useRequest<{ metrics: Metric[] }>()
  return (
    <Card title="Bank indicators (standalone)">
      <button disabled={req.loading} onClick={() => req.run(() => api<{ metrics: Metric[] }>('/kpi/bank-kpis', undefined, 'GET'))}>Extract bank KPIs</button>
      <Status loading={req.loading} error={req.error} text="Extracting bank figures…" />
      {req.data && (
        <>
          <div className="stats">
            {req.data.metrics.map((m) => <Stat key={m.key} label={m.label} value={m.current === null ? '—' : format(m.current)} hint={hint(m)} />)}
          </div>
          <Charts metrics={req.data.metrics} />
          <p className="meta">For banks only. Check each figure on the cited page before use.</p>
        </>
      )}
    </Card>
  )
}

export default function KpisPage() {
  const req = useRequest<Result>()
  const k = req.data?.kpis

  // Shows the currency the report states. No currency is assumed.
  function show(key: string) {
    const v = k?.[key]
    if (v === null || v === undefined) return '—'
    if (PERCENT.includes(key)) return `${v}%`
    return typeof v === 'number' ? v.toLocaleString('en-IN') : v
  }

  return (
    <>
      <BankKpis />
      <Card title="Key financial indicators">
        <button disabled={req.loading} onClick={() => req.run(() => api<Result>('/kpi/financial-kpis', undefined, 'GET'))}>Extract KPIs</button>
        <Status loading={req.loading} error={req.error} text="Extracting figures…" />
      </Card>
      {k && (
        <Card title={`${k.company ?? 'Company'} · FY ${k.fiscal_year ?? '—'}`}>
          <p className="meta">Amounts in: {k.currency ?? 'currency not detected'}. Check each figure against the source before use.</p>
          <div className="scroll">
            <table>
              <thead><tr><th>Particulars</th><th className="num">Value</th></tr></thead>
              <tbody>{[...MONEY, ...PERCENT, 'eps_basic'].map((key) => <tr key={key}><td>{LABELS[key]}</td><td className="num">{show(key)}</td></tr>)}</tbody>
            </table>
          </div>
          <Evidence sources={req.data?.sources} />
        </Card>
      )}
    </>
  )
}
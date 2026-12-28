import { useState } from 'react'
import { api, useRequest } from '../api'
import { Card, Stat, Status } from '../components/ui'

type Prediction = { credit_score: number; default_probability: number; risk_level: string }
type Result = { prediction: Prediction; explanation: { top_risk_factors: { feature: string; impact: number }[] } }

const SELECTS = {
  Sex: ['male', 'female'],
  Housing: ['own', 'rent', 'free'],
  Saving_accounts: ['little', 'moderate', 'quite rich', 'rich'],
  Checking_account: ['little', 'moderate', 'rich'],
  Purpose: ['car', 'furniture/equipment', 'radio/TV', 'domestic appliances', 'repairs', 'education', 'business', 'vacation/others'],
}
const NUMBERS = { Age: [18, 100], Job: [0, 3], Credit_amount: [100, 50000], Duration: [1, 120] }
const START = { Age: 35, Sex: 'male', Job: 2, Housing: 'own', Saving_accounts: 'little', Checking_account: 'little', Credit_amount: 5000, Duration: 24, Purpose: 'car' }

export default function CreditRisk() {
  const [form, setForm] = useState<Record<string, string | number>>(START)
  const req = useRequest<Result>()
  const p = req.data?.prediction
  const factors = req.data?.explanation.top_risk_factors ?? []
  const max = Math.max(...factors.map((f) => Math.abs(f.impact)), 0.0001)
  const label = (k: string) => k.replace(/_/g, ' ')

  return (
    <>
      <Card title="Applicant details">
        <form onSubmit={(e) => { e.preventDefault(); req.run(() => api<Result>('/credit/explain', form)) }}>
          <div className="fields">
            {Object.entries(NUMBERS).map(([k, [min, hi]]) => (
              <label key={k}>{label(k)}
                <input type="number" required min={min} max={hi} value={form[k]} onChange={(e) => setForm({ ...form, [k]: e.target.value === '' ? '' : Number(e.target.value) })} />
              </label>
            ))}
            {Object.entries(SELECTS).map(([k, options]) => (
              <label key={k}>{label(k)}
                <select value={form[k]} onChange={(e) => setForm({ ...form, [k]: e.target.value })}>
                  {options.map((o) => <option key={o}>{o}</option>)}
                </select>
              </label>
            ))}
          </div>
          <button disabled={req.loading}>Assess risk</button>
        </form>
        <Status loading={req.loading} error={req.error} text="Scoring the application…" />
      </Card>
      {p && (
        <Card title="Assessment">
          <div className="stats">
            <Stat label="Credit score" value={p.credit_score} hint="out of 100" />
            <Stat label="Default probability" value={`${(p.default_probability * 100).toFixed(1)}%`} />
            <Stat label="Risk level" value={<span className={`badge ${p.risk_level.toLowerCase()}`}>{p.risk_level}</span>} />
          </div>
          <h4>What moved this score (SHAP)</h4>
          <p className="meta">Red raises default risk, green lowers it.</p>
          {factors.map((f) => (
            <div className="factor" key={f.feature}>
              <span>{f.feature}</span>
              <div className="track"><i className={f.impact > 0 ? 'up' : 'down'} style={{ width: `${(Math.abs(f.impact) / max) * 50}%` }} /></div>
              <code>{f.impact > 0 ? '+' : ''}{f.impact.toFixed(2)}</code>
            </div>
          ))}
        </Card>
      )}
      <p className="disclaimer">Demo model on a public dataset. Never use it for real lending decisions; protected attributes such as sex must not be model inputs in production.</p>
    </>
  )
}

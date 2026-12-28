import type { ReactNode } from 'react'
import Markdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import type { Source } from '../api'

export const Card = ({ title, children }: { title?: string; children: ReactNode }) => (
  <section className="card">{title && <h3>{title}</h3>}{children}</section>
)

export const Stat = ({ label, value, hint }: { label: string; value: ReactNode; hint?: string }) => (
  <div className="stat">
    <span>{label}</span>
    <strong>{value ?? '—'}</strong>
    {hint && <small>{hint}</small>}
  </div>
)

export const Status = ({ loading, error, text = 'Processing…' }: { loading: boolean; error: string; text?: string }) => (
  <>
    {loading && <div className="notice"><i className="spinner" />{text}</div>}
    {error && <div className="notice bad" role="alert">{error}</div>}
  </>
)

// Shows citations such as [Source 1] or [Sources 5, 8] in bold.
const boldCitations = (text: string) => text.replace(/(?<!\*\*)\[Sources?\s[^\]\n]*\]/g, '**$&**')

export const Report = ({ text }: { text: string }) => (
  <div className="report"><Markdown remarkPlugins={[remarkGfm]}>{boldCitations(text)}</Markdown></div>
)

export function Evidence({ sources }: { sources?: Source[] }) {
  if (!sources?.length) return null
  return (
    <details className="evidence">
      <summary>Source evidence ({sources.length})</summary>
      {sources.map((s) => (
        <article key={s.source_id}>
          <header>
            <b>Source {s.source_id}</b>
            {typeof s.rerank_score === 'number' && <span>Relevance {s.rerank_score.toFixed(2)}</span>}
          </header>
          {/* The PDF's rupee glyph is extracted as a backtick */}
          <p>{s.chunk.replace(/`/g, '₹')}</p>
        </article>
      ))}
    </details>
  )
}

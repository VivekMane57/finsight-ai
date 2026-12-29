import { useState } from 'react'
import { api, useRequest } from '../api'
import { Card, Status } from '../components/ui'

export type Indexed = { document_id: string; filename: string; characters: number; chunks: number; embedding_dimension: number }

// Links to each company's own website, so no PDF is stored in this project.
const SAMPLES = [
  { company: 'HDFC Bank', sector: 'Banking', year: '2024-25', link: 'Annual reports page',
    url: 'https://www.hdfc.bank.in/about-us/investor-relations/annual-reports' },
  { company: 'Infosys', sector: 'IT services', year: '2025-26', link: 'Download PDF',
    url: 'https://www.infosys.com/investors/reports-filings/annual-report/annual/documents/infosys-ar-26.pdf' },
  { company: 'Hindustan Unilever', sector: 'FMCG', year: '2025-26', link: 'Download PDF',
    url: 'https://www.hul.co.in/files/annual-report-2025-26.pdf' },
]

export default function Documents({ doc, onIndexed }: { doc: Indexed | null; onIndexed: (d: Indexed) => void }) {
  const [file, setFile] = useState<File | null>(null)
  const req = useRequest<Indexed>()

  async function upload() {
    if (!file) return
    const form = new FormData()
    form.append('file', file)
    const result = await req.run(() => api<Indexed>('/documents/upload', form))
    if (result) onIndexed(result)
  }

  return (
    <>
      <Card title="Upload annual report">
        <div className="formrow">
          <label htmlFor="pdf">Report file (PDF)</label>
          <input id="pdf" type="file" accept="application/pdf" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
          <button onClick={upload} disabled={!file || req.loading}>Submit</button>
        </div>
        <Status loading={req.loading} error={req.error} text="Indexing the document. Large reports can take a few minutes." />
      </Card>
      <Card title="Sample reports">
        <p>No report at hand? Download one of these from the company's website, then upload it above.</p>
        <div className="scroll">
          <table>
            <thead><tr><th>Company</th><th>Sector</th><th>Year</th><th>Report</th></tr></thead>
            <tbody>
              {SAMPLES.map((s) => (
                <tr key={s.company}>
                  <td>{s.company}</td>
                  <td>{s.sector}</td>
                  <td>{s.year}</td>
                  <td><a href={s.url} target="_blank" rel="noopener noreferrer">{s.link}</a></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
      <Card title="Indexed in this session">
        <div className="scroll">
          <table>
            <thead><tr><th>File name</th><th className="num">Characters</th><th className="num">Passages</th><th>Status</th></tr></thead>
            <tbody>
              {doc ? (
                <tr>
                  <td>{doc.filename}</td>
                  <td className="num">{doc.characters.toLocaleString('en-IN')}</td>
                  <td className="num">{doc.chunks.toLocaleString('en-IN')}</td>
                  <td><span className="badge low">Indexed</span></td>
                </tr>
              ) : <tr><td colSpan={4} className="empty">No records.</td></tr>}
            </tbody>
          </table>
        </div>
      </Card>
    </>
  )
}
import { useState } from 'react'
import { api, useRequest } from '../api'
import { Card, Status } from '../components/ui'

export type Indexed = { filename: string; characters: number; chunks: number; embedding_dimension: number }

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

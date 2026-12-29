import { useState } from 'react'

export type Source = { source_id: number; chunk: string; rerank_score?: number | null }

// Tells the server which uploaded report this tab is working with.
let documentId = ''
export const setDocumentId = (id: string) => { documentId = id }

function headers(json: boolean): Record<string, string> {
  return {
    ...(json ? { 'Content-Type': 'application/json' } : {}),
    ...(documentId ? { 'X-Document-Id': documentId } : {}),
  }
}

/** Uses the server's own message for mistakes the user can fix. */
async function failure(res: Response) {
  const detail = res.status < 500 ? (await res.json().catch(() => null))?.detail : null
  return new Error(typeof detail === 'string' ? detail
    : `Request fail hui (${res.status}). Backend terminal check karo: chal raha hai aur koi error to nahi?`)
}

export async function api<T>(path: string, body?: unknown, method = 'POST'): Promise<T> {
  let res: Response
  try {
    res = await fetch('/api' + path, {
      method,
      headers: headers(Boolean(body) && !(body instanceof FormData)),
      body: body instanceof FormData ? body : body ? JSON.stringify(body) : undefined,
    })
  } catch {
    throw new Error('Server se connection nahi hua. Frontend aur backend dono chal rahe hain?')
  }
  if (!res.ok) {
    throw await failure(res)
  }
  return res.json() as Promise<T>
}

/** Reads a reply that arrives one JSON object per line, as the server writes it. */
export async function apiStream<T>(path: string, body: unknown, onEvent: (event: T) => void) {
  let res: Response
  try {
    res = await fetch('/api' + path, {
      method: 'POST',
      headers: headers(true),
      body: JSON.stringify(body),
    })
  } catch {
    throw new Error('Server se connection nahi hua. Frontend aur backend dono chal rahe hain?')
  }
  if (!res.ok || !res.body) {
    throw await failure(res)
  }
  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  for (;;) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const lines = buffer.split('\n')
    buffer = lines.pop()!
    for (const line of lines) if (line.trim()) onEvent(JSON.parse(line) as T)
  }
}

/** Runs one request at a time and tracks data, error, loading and time taken. */
export function useRequest<T>() {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const [seconds, setSeconds] = useState(0)

  async function run(job: () => Promise<T>) {
    setLoading(true); setError(''); setData(null)
    const start = performance.now()
    try {
      const result = await job()
      setData(result)
      return result
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
      return null
    } finally {
      setSeconds((performance.now() - start) / 1000)
      setLoading(false)
    }
  }
  return { data, error, loading, seconds, run }
}

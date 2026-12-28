import { useState } from 'react'

export type Source = { source_id: number; chunk: string; rerank_score?: number | null }

export async function api<T>(path: string, body?: unknown, method = 'POST'): Promise<T> {
  let res: Response
  try {
    res = await fetch('/api' + path, {
      method,
      headers: body && !(body instanceof FormData) ? { 'Content-Type': 'application/json' } : undefined,
      body: body instanceof FormData ? body : body ? JSON.stringify(body) : undefined,
    })
  } catch {
    throw new Error('Server se connection nahi hua. Frontend aur backend dono chal rahe hain?')
  }
  if (!res.ok) {
    throw new Error(`Request fail hui (${res.status}). Backend terminal check karo: chal raha hai aur koi error to nahi?`)
  }
  return res.json() as Promise<T>
}

/** Reads a reply that arrives one JSON object per line, as the server writes it. */
export async function apiStream<T>(path: string, body: unknown, onEvent: (event: T) => void) {
  let res: Response
  try {
    res = await fetch('/api' + path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    })
  } catch {
    throw new Error('Server se connection nahi hua. Frontend aur backend dono chal rahe hain?')
  }
  if (!res.ok || !res.body) {
    throw new Error(`Request fail hui (${res.status}). Backend terminal check karo: chal raha hai aur koi error to nahi?`)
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

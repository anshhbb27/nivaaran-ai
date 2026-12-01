import { useEffect, useState } from 'react'

export async function api<T>(path: string, options?: { method: string; body: object }, signal?: AbortSignal): Promise<T> {
  const response = await fetch('/api' + path, {
    signal,
    ...(options && {
      method: options.method,
      body: JSON.stringify(options.body),
      headers: { 'Content-Type': 'application/json', 'X-Nivaaran-Request': '1' },
    }),
  })
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    const fields = body?.fields as { field: string; message: string }[] | undefined
    throw new Error(fields?.length ? fields.map(field => field.message).join('. ') : body?.error || 'Request failed. Try again.')
  }
  return response.json() as Promise<T>
}

export function useResource<T>(path: string) {
  const [state, setState] = useState<{ key: string; data?: T; error?: string }>({ key: '' })
  const [version, setVersion] = useState(0)
  const key = path + ':' + version
  useEffect(() => {
    const controller = new AbortController()
    api<T>(path, undefined, controller.signal).then(
      data => setState({ key, data }),
      error => { if (!controller.signal.aborted) setState({ key, error: error.message }) },
    )
    return () => controller.abort()
  }, [key, path])
  return { ...(state.key === key ? state : {}), refresh: () => setVersion(value => value + 1) }
}

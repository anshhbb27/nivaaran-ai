import { afterEach, describe, expect, it, vi } from 'vitest'
import { api } from './api'

afterEach(() => vi.unstubAllGlobals())

describe('workspace API client', () => {
  it('propagates cancellation and uses a same-origin API path', async () => {
    const fetch = vi.fn().mockResolvedValue(Response.json({ total: 4 }))
    vi.stubGlobal('fetch', fetch)
    const signal = new AbortController().signal
    await expect(api('/grievances?q=%E0%A4%AA', undefined, signal)).resolves.toEqual({ total: 4 })
    expect(fetch).toHaveBeenCalledWith('/api/grievances?q=%E0%A4%AA', { signal })
  })

  it('sends guarded JSON when creating an intervention', async () => {
    const fetch = vi.fn().mockResolvedValue(Response.json({ id: 3 }, { status: 201 }))
    vi.stubGlobal('fetch', fetch)
    const form = { cluster: 'water', title: 'Log pressure', owner: 'Water team', deadline: '2026-11-22' }
    await expect(api('/interventions', { method: 'POST', body: form })).resolves.toEqual({ id: 3 })
    expect(fetch).toHaveBeenCalledWith('/api/interventions', expect.objectContaining({
      method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Nivaaran-Request': '1' }, body: JSON.stringify(form),
    }))
  })

  it('surfaces a structured server validation error', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json({
      error: 'Invalid', fields: [{ field: 'body.deadline', message: 'Use a calendar date' }],
    }, { status: 422 })))
    await expect(api('/interventions')).rejects.toThrow('Use a calendar date')
  })

  it('provides a recovery message when a proxy returns HTML', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('Gateway unavailable', { status: 502 })))
    await expect(api('/analytics')).rejects.toThrow('Request failed. Try again.')
  })
})

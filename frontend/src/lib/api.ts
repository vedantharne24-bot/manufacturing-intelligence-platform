import { useCallback, useEffect, useRef, useState } from 'react'

export type Dict<T = any> = Record<string, T>
export class ApiError extends Error {
  constructor(public status: number, message: string, public fields: Dict<string> = {}) { super(message) }
}

const KEY = 'mip-token'
let token: string | null = (() => { try { return localStorage.getItem(KEY) } catch { return null } })()
export const getToken = () => token
export function setToken(t: string | null) {
  token = t
  try { t ? localStorage.setItem(KEY, t) : localStorage.removeItem(KEY) } catch { /* private mode: stay signed in for this tab only */ }
}

export function toError(status: number, body: any): ApiError {
  const d = body?.detail
  if (d?.errors) return new ApiError(status, Object.values(d.errors).join(' '), d.errors)
  if (Array.isArray(d)) {
    const f: Dict<string> = {}
    d.forEach((e: any) => { f[e.loc?.[e.loc.length - 1]] = e.msg })
    return new ApiError(status, d.map((e: any) => `${String(e.loc?.[e.loc.length - 1]).replace(/_/g, ' ')}: ${e.msg}`).join('. '), f)
  }
  return new ApiError(status, typeof d === 'string' ? d : 'The request failed.')
}

async function raw(method: string, path: string, body?: any): Promise<Response> {
  const form = body instanceof FormData || body instanceof URLSearchParams
  let r: Response
  try {
    r = await fetch('/api' + path, { method, body: body === undefined ? undefined : form ? body : JSON.stringify(body),
      headers: { ...(token ? { Authorization: `Bearer ${token}` } : {}), ...(body !== undefined && !form ? { 'Content-Type': 'application/json' } : {}) } })
  } catch { throw new ApiError(0, 'The server cannot be reached. Check that the API is running.') }
  if (!r.ok) {
    const e = toError(r.status, await r.json().catch(() => null))
    if (r.status === 401 && token) { setToken(null); window.dispatchEvent(new Event('mip-signed-out')) }
    throw e
  }
  return r
}
async function json<T>(m: string, p: string, b?: any): Promise<T> { const r = await raw(m, p, b); return r.status === 204 ? (undefined as T) : r.json() }
export const api = {
  get: <T = any>(p: string) => json<T>('GET', p), post: <T = any>(p: string, b?: any) => json<T>('POST', p, b ?? {}), put: <T = any>(p: string, b: any) => json<T>('PUT', p, b),
  patch: <T = any>(p: string, b: any) => json<T>('PATCH', p, b), del: (p: string) => json<void>('DELETE', p),
  blob: async (p: string) => (await raw('GET', p)).blob(),
}
export async function download(path: string, name: string) {
  const u = URL.createObjectURL(await api.blob(path))
  const a = document.createElement('a'); a.href = u; a.download = name; a.click()
  setTimeout(() => URL.revokeObjectURL(u), 2000)
}

export function useFetch<T = any>(path: string | null) {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(!!path)
  const seq = useRef(0)
  const reload = useCallback(async () => {
    if (!path) return
    const n = ++seq.current
    setLoading(true); setError(null)
    try { const d = await api.get<T>(path); if (n === seq.current) setData(d) }
    catch (e: any) { if (n === seq.current) setError(e.message) }
    finally { if (n === seq.current) setLoading(false) }
  }, [path])
  useEffect(() => { reload() }, [reload])
  return { data, error, loading, reload, setData }
}

// ---------- formatting
export const n = (v: number | null | undefined, d = 2) => v === null || v === undefined || !Number.isFinite(v) ? '–' : v.toLocaleString('en-IN', { maximumFractionDigits: d, minimumFractionDigits: Math.abs(v) >= 1000 ? 0 : 0 })
export const sig = (v: number | null | undefined, d = 4) => v === null || v === undefined || !Number.isFinite(v) ? '–' : v === 0 ? '0' : Math.abs(v) >= 1e5 || Math.abs(v) < 1e-3 ? v.toExponential(2) : String(Number(v.toPrecision(d)))
export const money = (v: number | null | undefined, c = 'INR') => v === null || v === undefined ? '–' : `${c} ${v.toLocaleString('en-IN', { maximumFractionDigits: 2, minimumFractionDigits: 2 })}`
export function dur(s: number | null | undefined) {
  if (s === null || s === undefined || !Number.isFinite(s)) return '–'
  if (s < 90) return `${n(s, 1)} s`
  if (s < 3600) { const t = Math.round(s * 10) / 10, m = Math.floor(t / 60), r = +(t - m * 60).toFixed(1); return m === 60 ? '1 h' : r ? `${m} min ${r} s` : `${m} min` }
  const t = Math.round(s / 60), h = Math.floor(t / 60), m = t % 60
  return m ? `${n(h, 0)} h ${m} min` : `${n(h, 0)} h`
}
export const pct = (v: number | null | undefined, d = 1) => v === null || v === undefined ? '–' : `${v > 0 ? '+' : ''}${n(v, d)} %`
export const when = (s: string) => new Date(s.endsWith('Z') || s.includes('+') ? s : s + 'Z').toLocaleDateString(undefined, { day: '2-digit', month: 'short', year: 'numeric' })

// ---------- domain types
export interface FieldDef { key: string; label: string; unit: string; default: any; min: number | null; max: number | null; type: 'number' | 'integer' | 'select' | 'boolean'; options: { value: string; label: string }[]; group: string; help: string; optional: boolean; optimizable: boolean; exclusive_min: boolean; soft_range?: [number, number] | null }
export interface ProcessInfo { id: string; name: string; family: string; summary: string; fields: FieldDef[]; material_classes: string[]; references: string[]; optimize_note: string; model_status: string; search_note: string | null; data_driven?: boolean; models: { id: string; target: string; status: string; test_r2: number; planning: boolean; algorithm: string }[] }
export const defaultsOf = (p: ProcessInfo): Dict => Object.fromEntries(p.fields.map(f => [f.key, f.default ?? (f.optional ? null : '')]))

/** Client-side mirror of the server's field rules, for instant feedback. The server stays the authority. */
export function checkField(f: FieldDef, v: any): string | null {
  if (v === null || v === undefined || v === '') return f.optional ? null : 'Required.'
  if (f.type === 'select') return f.options.some(o => o.value === v) ? null : 'Choose an option.'
  if (f.type === 'boolean') return null
  const x = Number(v)
  if (!Number.isFinite(x)) return 'Must be a number.'
  if (f.min !== null && (x < f.min || (f.exclusive_min && x <= f.min))) return `Must be ${f.exclusive_min ? 'greater than' : 'at least'} ${f.min} ${f.unit}`.trim() + '.'
  if (f.max !== null && x > f.max) return `Must be at most ${f.max} ${f.unit}`.trim() + '.'
  if (f.type === 'integer' && !Number.isInteger(x)) return 'Must be a whole number.'
  return null
}
export const STATUS: Dict<{ label: string; tone: 'ok' | 'amber' | 'bad' | 'cyan'; text: string }> = {
  validated_holdout: { label: 'Validated on holdout', tone: 'ok', text: 'Good score on an unseen test set of at least 30 records, kept apart by group where the data has groups. This is not industrial validation.' },
  moderate: { label: 'Moderate', tone: 'amber', text: 'Useful signal with clear errors. Use as a secondary indication only.' },
  small_sample: { label: 'Small test set', tone: 'amber', text: 'Scores well, but on fewer than 30 test records, so the score is uncertain.' },
  weak: { label: 'Weak', tone: 'bad', text: 'Little or no predictive skill on unseen data. Do not use for decisions.' },
  near_deterministic: { label: 'Near-deterministic', tone: 'cyan', text: 'The target is almost a formula of its inputs, so a high score shows little skill.' },
  proxy_domain: { label: 'Proxy domain', tone: 'amber', text: 'Trained on a related rig, not on this production process.' },
  leakage_risk: { label: 'Leakage risk', tone: 'amber', text: 'The published data appears resampled, so the score is likely optimistic.' },
}

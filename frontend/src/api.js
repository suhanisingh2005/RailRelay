const BASE = (import.meta.env.VITE_API_URL || '').replace(/\/$/, '')

export async function api(path, body) {
    const options = body
      ? { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) }
      : {}
    const res = await fetch(BASE + path, options)
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      const err = new Error(data.error || `Request failed (${res.status})`)
      err.data = data
      throw err
    }
    return data
  }

export const IRCTC_URL = 'https://www.irctc.co.in/'

export const hhmm = (iso) => (iso ? iso.slice(11, 16) : '--:--')
export const ymd = (iso) => (iso ? iso.slice(0, 10) : '')
export const dmy = (iso) => (iso ? ymd(iso).split('-').reverse().join('-') : '')
export const today = () => new Date().toLocaleDateString('en-CA')

export function duration(min) {
  const h = Math.floor(min / 60)
  const m = min % 60
  return h ? `${h}h ${String(m).padStart(2, '0')}m` : `${m}m`
}

export const dayShift = (iso, baseIso) =>
  Math.round((new Date(ymd(iso)) - new Date(ymd(baseIso))) / 86400000)

export function maskEmail(e) {
  const [name, domain] = e.split('@')
  return domain ? `${name.slice(0, 1)}***@${domain}` : e
}

export const when = (iso) => (iso ? `${iso.slice(8, 10)}-${iso.slice(5, 7)} ${hhmm(iso)}` : '—')

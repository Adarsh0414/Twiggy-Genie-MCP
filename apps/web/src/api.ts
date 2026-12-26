export const BASE = import.meta.env.VITE_API_BASE ?? ''
export const token = () => sessionStorage.getItem('t') ?? ''
const headers = () => ({ 'Content-Type': 'application/json', ...(token() && { Authorization: `Bearer ${token()}` }) })
const OFFLINE = 'Can’t reach Twiggy Genie. Check your connection and try again.'

export class ApiError extends Error {
  constructor(message: string, public code?: string, public status?: number) { super(message) }
}

const FIELDS: Record<string, string> = { email: 'Email', display_name: 'Name', nickname: 'Nickname', password: 'Password', address_line: 'Delivery address', city: 'City', default_budget: 'Preferred meal budget', order_limit_amount: 'Order spending limit' }
function describe(data: any, status: number) {
  if (data?.message) return data.message as string
  if (Array.isArray(data?.detail)) return data.detail.map((d: any) => {
    const field = String(d.field).split('.').pop()!
    return field === 'email' ? 'Enter a valid email address' : `${FIELDS[field] ?? field}: ${d.message}`
  }).join('. ')
  if (typeof data?.detail === 'string') return data.detail
  return `Something went wrong (${status}). Try again.`
}

export async function api<T = any>(path: string, body?: unknown, method = body ? 'POST' : 'GET'): Promise<T> {
  let r: Response
  try { r = await fetch(BASE + path, { method, headers: headers(), body: body ? JSON.stringify(body) : undefined }) }
  catch { throw new ApiError(OFFLINE) }
  if (r.status === 401 && token()) { sessionStorage.clear(); location.reload() }
  const data: any = r.status === 204 ? {} : await r.json().catch(() => null)
  if (!r.ok || data === null) throw new ApiError(describe(data, r.status), data?.code, r.status)
  return data
}

export async function chat(body: unknown, on: (e: any) => void) {
  let r: Response
  try { r = await fetch(BASE + '/api/chat/stream', { method: 'POST', headers: headers(), body: JSON.stringify(body) }) }
  catch { throw new ApiError(OFFLINE) }
  if (r.status === 401 && token()) { sessionStorage.clear(); location.reload() }
  if (!r.ok || !r.body) throw new ApiError(describe(await r.json().catch(() => null), r.status), undefined, r.status)
  const reader = r.body.getReader(), decode = new TextDecoder()
  let buffer = ''
  for (;;) {
    const { done, value } = await reader.read()
    if (done) return
    buffer += decode.decode(value, { stream: true })
    const parts = buffer.split('\n\n')
    buffer = parts.pop()!
    parts.forEach(p => p.startsWith('data: ') && on(JSON.parse(p.slice(6))))
  }
}

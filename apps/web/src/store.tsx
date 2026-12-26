/** One source of truth: the cart is always what the server last returned. */
import { ReactNode, createContext, useCallback, useContext, useEffect, useRef, useState } from 'react'
import { api, chat } from './api'
import { Profile, getGreetingName, rupees } from './lib/domain'

export type Line = { dish_id: string; name: string; quantity: number; unit_price: number; line_total: number }
export type Cart = {
  restaurant: string | null; restaurant_id: string | null; items: Line[]; subtotal: number
  max_total: number | null; order_limit: number | null; chat_budget: number | null; assistant_budget: number | null
  warnings: string[]; default_budget: number; delivery: { address: string; city: string; eta: number | null }
}
export type Preview = {
  restaurant: string; items: Line[]; total: number; address: string; city?: string; eta: number
  confirmation_id?: string; expires_at?: string; fromChat?: boolean
}
export type Tool = { name: string; status: 'running' | 'done' | 'failed'; ms?: number; note?: string }
export type Dish = {
  dish_id: string; name: string; price: number; rating: number; spice_level: number; veg_type: string; jain_friendly: boolean
  allergens: string[]; prep_minutes: number; estimated_eta_minutes: number
  restaurant?: string; restaurant_id?: string; restaurant_rating?: number
}
export type Entry = { who: 'you' | 'genie'; text: string; tools?: Tool[]; dishes?: Dish[]; error?: string; orderId?: string }

const CHAT = 'chat'
const restore = (): { log: Entry[]; conv?: string } => {
  try { return JSON.parse(sessionStorage.getItem(CHAT) ?? '') } catch { return { log: [] } }
}

function useStoreValue(me: Profile, setMe: (p: Profile) => void, logout: () => void) {
  const [cart, setCart] = useState<Cart>(), [cartError, setCartError] = useState('')
  const [preview, setPreview] = useState<Preview>(), [highValue, setHighValue] = useState(0)
  const [conflict, setConflict] = useState<{ dish_id: string; message: string }>()
  const [toast, setToast] = useState<{ text: string; bad?: boolean; n: number }>()
  const [pending, setPending] = useState(0)
  const [saved] = useState(restore)
  const [log, setLog] = useState<Entry[]>(saved.log), [busy, setBusy] = useState(false)
  const conv = useRef(saved.conv), sending = useRef(false), queue = useRef(Promise.resolve())

  const say = useCallback((text: string, bad = false) => setToast({ text, bad, n: Date.now() }), [])
  useEffect(() => { if (!toast) return; const t = setTimeout(() => setToast(undefined), 3500); return () => clearTimeout(t) }, [toast])
  useEffect(() => { try { sessionStorage.setItem(CHAT, JSON.stringify({ log: log.slice(-40), conv: conv.current })) } catch { /* storage full */ } }, [log])

  // Cart requests run one at a time, so a slow earlier reply can't overwrite a newer cart.
  const serial = useCallback(<T,>(work: () => Promise<T>): Promise<T> => {
    const next = queue.current.then(work)
    queue.current = next.then(() => { }, () => { })
    return next
  }, [])
  const refresh = useCallback(() => serial(async () => {
    try { setCart(await api<Cart>('/api/cart')); setCartError('') } catch (e: any) { setCartError(e.message) }
  }), [serial])
  useEffect(() => {
    // A reload keeps the same chat, so attach the cart to it again before reading the cart.
    const id = conv.current
    if (id) serial(() => api(`/api/chat/${id}/resume`, undefined, 'POST').catch(e => { if (e.status === 404) conv.current = undefined }))
    refresh()
  }, [refresh, serial])
  const closeReview = () => { setPreview(undefined); setHighValue(0) }

  async function change(dish_id: string, action: 'add' | 'set' | 'remove', quantity?: number, name?: string) {
    closeReview(); setPending(n => n + 1)
    await serial(async () => {
      try {
        setCart(await api<Cart>('/api/cart/items', { dish_id, action, quantity }))
        if (name) say(`${name} added to your cart`)
      } catch (e: any) {
        if (e.code === 'CART_RESTAURANT_MISMATCH') setConflict({ dish_id, message: e.message })
        else say(e.message, true)
      }
    })
    setPending(n => n - 1)
  }
  async function replaceCart() {
    const dish = conflict!.dish_id
    setConflict(undefined)
    for (const line of cart?.items ?? []) await change(line.dish_id, 'remove')
    await change(dish, 'add', 1)
  }

  async function review() {
    setToast(undefined) // an earlier message must not sit over the review
    setPending(n => n + 1)
    try {
      await serial(async () => {
        const p = await api<any>('/api/orders/preview', undefined, 'POST')
        if (p.requires_high_value_acknowledgement) setHighValue(p.total); else setPreview(p)
      })
    } catch (e: any) { say(e.message, true); refresh() }
    setPending(n => n - 1)
  }
  async function acknowledge() {
    try { await api('/api/cart/high-value-ack', undefined, 'POST') } catch (e: any) { setHighValue(0); return say(e.message, true) }
    setHighValue(0)
    await review()
  }

  async function send(message: string) {
    if (sending.current) return
    sending.current = true
    setBusy(true); closeReview(); setToast(undefined)
    setLog(l => [...l, { who: 'you', text: message }, { who: 'genie', text: '', tools: [] }])
    const patch = (f: (e: Entry) => Partial<Entry>) => setLog(l => [...l.slice(0, -1), { ...l[l.length - 1], ...f(l[l.length - 1]) }])
    try {
      await chat({ message, conversation_id: conv.current }, e => {
        if (e.type === 'message_start') conv.current = e.conversation_id
        if (e.type === 'assistant_delta') patch(m => ({ text: m.text + e.text }))
        if (e.type === 'tool_call_start') patch(m => ({ tools: [...m.tools!, { name: e.tool_name, status: 'running' }] }))
        if (e.type === 'tool_call_result') patch(m => {
          const i = m.tools!.findIndex(t => t.name === e.tool_name && t.status === 'running')
          return { tools: m.tools!.map((t, n) => n === i ? { ...t, status: e.success ? 'done' : 'failed', ms: e.duration_ms, note: e.success ? undefined : e.summary } : t) }
        })
        if (e.type === 'recommendations') patch(() => ({ dishes: e.dishes }))
        if (e.type === 'cart_update') refresh()
        if (e.type === 'order_confirmation_required') setPreview({ ...e.preview, fromChat: true })
        if (e.type === 'high_value_ack_required') setHighValue(e.total)
        if (e.type === 'order_placed') { patch(() => ({ text: 'Your order is placed.', orderId: e.order_id })); say('Order placed') }
        if (e.type === 'error') patch(() => ({ error: e.message }))
      })
    } catch (e: any) { patch(() => ({ error: e.message })) }
    sending.current = false
    setBusy(false)
    await refresh()
  }

  async function newChat() {
    if (sending.current) return
    sending.current = true
    setBusy(true); closeReview(); setToast(undefined)
    try {
      // The server drops the old chat's budget and voids its preview. Cart items stay.
      const r = await serial(() => api('/api/chat/new', undefined, 'POST'))
      conv.current = r.conversation_id
      setLog([])
    } catch (e: any) { say(e.message, true) }
    sending.current = false
    setBusy(false)
    await refresh()
  }

  async function confirm() {
    const p = preview!
    if (p.fromChat) return send('place order') // goes through the same server-side approval as typing it
    setPending(n => n + 1)
    try {
      await api('/api/orders/place', { confirmation_id: p.confirmation_id })
      setPreview(undefined)
      const who = getGreetingName(me)
      say(`Order placed, ${rupees(p.total)}${who ? `. Enjoy, ${who}` : ''}`)
      location.hash = '#/orders'
      dispatchEvent(new Event('orders-changed'))
    } catch (e: any) { setPreview(undefined); say(e.message, true) }
    setPending(n => n - 1)
    await refresh()
  }
  const reject = () => { const fromChat = preview?.fromChat; closeReview(); if (fromChat) send('no') }

  return {
    me, setMe, logout, cart, cartError, refresh, change, pending: pending > 0, preview, review, confirm, reject,
    highValue, acknowledge, dismissHighValue: () => setHighValue(0), conflict, replaceCart, keepCart: () => setConflict(undefined),
    log, busy, send, newChat, toast, say, count: cart?.items.reduce((n, i) => n + i.quantity, 0) ?? 0,
  }
}

const Ctx = createContext<ReturnType<typeof useStoreValue>>(null!)
export const useStore = () => useContext(Ctx)
export function Store({ me, setMe, logout, children }: { me: Profile; setMe: (p: Profile) => void; logout: () => void; children: ReactNode }) {
  return <Ctx.Provider value={useStoreValue(me, setMe, logout)}>{children}</Ctx.Provider>
}

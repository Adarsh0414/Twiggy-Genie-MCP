import { CookingGenieLoader } from '../components/loaders'
import { FormEvent, useEffect, useRef, useState } from 'react'
import Markdown from 'react-markdown'
import { BASE, token } from '../api'
import { Dish, Entry, Tool, useStore } from '../store'
import { api } from '../api'
import { GenieHero } from '../components/GenieHero'
import { Genie, Mood } from '../components/Genie'
import { rupees , getGreetingName } from '../lib/domain'
import { DishCard } from '../components/DishCard'
import { Icon } from '../components/icons'

const TOOLS: Record<string, string> = {
  search_restaurants: 'Searching restaurants', get_menu: 'Reading the menu', add_to_cart: 'Updating your cart', view_cart: 'Checking your cart',
  preview_order: 'Preparing your order preview', place_order: 'Placing your order', track_order: 'Tracking your order', cancel_order: 'Cancelling your order',
}
const PROMPTS = ['Find spicy food', 'Something under ₹300', 'Vegetarian dinner', 'Explore South Indian food', 'Surprise me']

function Trace({ tools, live }: { tools: Tool[]; live: boolean }) {
  const running = tools.find(t => t.status === 'running')
  const failed = tools.filter(t => t.status === 'failed').length
  return <details className="trace">
    <summary>{running && live ? <><span className="spinner" />Genie is checking: {TOOLS[running.name] ?? 'working'}…</> : <><Icon name="check" size={14} />What Genie did: {tools.length} {tools.length === 1 ? 'step' : 'steps'}{failed > 0 && `, ${failed} not completed`}</>}</summary>
    <ul>{tools.map((t, i) => <li key={i} className={t.status}>
      <span>{TOOLS[t.name] ?? 'Working'}{t.note && <small>{t.note}</small>}</span>
      <span>{t.status === 'running' ? (live ? 'Running' : 'Interrupted') : t.status === 'done' ? 'Completed' : 'Not completed'}{t.ms != null && <small>{t.ms} ms</small>}</span></li>)}</ul>
  </details>
}

function LiveStatus({ id }: { id: string }) {
  const [status, setStatus] = useState('PLACED')
  useEffect(() => {
    const stop = new AbortController()
    ;(async () => {
      const res = await fetch(`${BASE}/api/orders/${id}/events`, { headers: { Authorization: `Bearer ${token()}` }, signal: stop.signal })
      if (!res.ok || !res.body) return
      const read = res.body.pipeThrough(new TextDecoderStream()).getReader()
      for (let buffer = ''; ;) {
        const { value, done } = await read.read()
        if (done) return
        const parts = (buffer + value).split('\n\n')
        buffer = parts.pop()!
        for (const p of parts) if (p.startsWith('data: ')) setStatus(JSON.parse(p.slice(6)).status)
      }
    })().catch(() => { })
    return () => stop.abort()
  }, [id])
  return <p role="status">Order status: <b>{status.replace(/_/g, ' ').toLowerCase()}</b></p>
}

function Reply({ m, live }: { m: Entry; live: boolean }) {
  const mood: Mood = m.orderId ? 'success' : m.error ? 'empty' : live && !m.text ? 'thinking' : m.dishes?.length ? 'explain' : 'idle'
  return <li className="genie"><span className="avatar"><Genie mood={mood} size={44} /></span><div className="reply"><span className="sr">Genie says: </span>
    {!!m.tools?.length && <Trace tools={m.tools} live={live} />}
    {m.text && <div className="md"><Markdown disallowedElements={['img']} components={{ a: ({ node, ...p }) => <a {...p} target="_blank" rel="noreferrer" /> }}>{m.text}</Markdown></div>}
    {!!m.dishes?.length && <ul className="dishes picks">{m.dishes.map(d => <DishCard key={d.dish_id} dish={d} />)}</ul>}
    {m.error && <p className="alert" role="alert">{m.error}</p>}
    {m.orderId && <LiveStatus id={m.orderId} />}
    {m.orderId && <p className="celebrate"><span aria-hidden="true" className="sparks"><i /><i /><i /><i /><i /><i /></span><a className="btn primary" href="#/orders">Track this order</a></p>}
    {live && !m.text && !m.error && <CookingGenieLoader message={(m.tools?.find(t => t.status === 'running') && TOOLS[m.tools.find(t => t.status === 'running')!.name]) || 'Understanding your request'} />}
  </div></li>
}

// Chips and the featured dish come only from this user's real city, orders and eligible search results.
function Welcome() {
  const { me, busy, send } = useStore()
  const [dish, setDish] = useState<Dish | null>(), [again, setAgain] = useState('')
  useEffect(() => {
    let live = true
    api('/api/restaurants?limit=1').then(r => { const p = r.restaurants[0]; if (live) setDish(p ? { ...p.top_dishes[0], restaurant: p.display_name, restaurant_id: p.restaurant_id } : null) }).catch(() => { })
    api('/api/orders').then(r => { const o = r.orders.find((x: any) => x.status === 'DELIVERED'); if (live && o) setAgain(o.restaurant) }).catch(() => { })
    return () => { live = false }
  }, [])
  const chips = [...PROMPTS, `Top rated restaurants in ${me.city}`, ...(again ? [`Order from ${again} again`] : [])]
  const name = getGreetingName(me)
  return <div className="welcome">
    <div className="welcome-hero">
      <GenieHero />
      <h2>{name ? `Hi ${name}! ` : ''}What are you craving today?</h2>
      <p>Tell me a craving, a cuisine, a budget, a delivery time or something to avoid. You approve every order.</p>
      {!me.display_name && <p><a href="#/profile">Personalize your Genie</a> with the name you like.</p>}
      <ul className="prompts">{chips.map(p => <li key={p}><button className="btn" disabled={busy} onClick={() => send(p)}>{p}</button></li>)}</ul>
    </div>
    <div className="discover">
      {dish !== undefined && <section aria-label="Featured dish"><h3>A dish you can have</h3>
        {dish ? <ul className="dishes picks"><DishCard dish={dish} /></ul>
          : <p>No open restaurant in {me.city} has a matching dish within your budget right now. <a href="#/browse">Browse the menus</a>.</p>}</section>}
      <section className="quest-teaser" aria-label="Food Quest">
        <img src="/images/mascot/genie-chef-celebrate.webp" alt="" width={84} height={84} />
        <div><h3>Food Quest</h3><p>Spin the craving wheel or play cuisine detective.</p><a className="btn" href="#/game-zone">Explore Food Quest</a></div>
      </section>
    </div>
  </div>
}

export function Chat() {
  const { me, log, busy, send, newChat, cart, count } = useStore()
  const [text, setText] = useState('')
  const end = useRef<HTMLDivElement>(null)
  useEffect(() => { if (log.length) end.current?.scrollIntoView({ block: 'end' }) }, [log])
  const submit = (e?: FormEvent) => { e?.preventDefault(); const m = text.trim(); if (m && !busy) { setText(''); send(m) } }
  return <div className="chat">
    <header className="chat-head"><div><h1>Genie</h1><small>Your food concierge in {me.city}</small>
        {cart?.max_total != null && <small className="limitline">Order limit now: {rupees(cart.max_total)} ({cart.max_total === cart.chat_budget ? 'this chat’s budget' : cart.max_total === cart.order_limit ? 'your Profile order limit' : 'your connected assistant’s budget'})</small>}</div>
      {log.length > 0 && <button className="btn" disabled={busy} onClick={newChat}>New chat</button>}</header>
    <div className="chat-scroll">
      {!log.length && <Welcome />}
      <ol className="messages" aria-live="polite">{log.map((m, i) => m.who === 'you'
        ? <li key={i} className="you"><span className="sr">You said: </span>{m.text}</li>
        : <Reply key={i} m={m} live={busy && i === log.length - 1} />)}</ol>
      <div ref={end} className="chat-end" />
    </div>
    <div className="composer-wrap">
      {count > 0 && !busy && <p className="cartline">In your cart now: {count} {count === 1 ? 'item' : 'items'} from {cart!.restaurant}, {rupees(cart!.subtotal)}</p>}
      <form className="composer" onSubmit={submit}>
        <textarea aria-label="Your message" rows={1} maxLength={1000} placeholder="What would you like to eat?" value={text} onChange={e => setText(e.target.value)}
          onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); submit() } }} />
        <button className="btn primary" disabled={busy || !text.trim()} aria-label="Send"><Icon name="send" /></button>
      </form>
      <p className="hint">Nothing is ordered until you confirm.</p>
    </div>
  </div>
}

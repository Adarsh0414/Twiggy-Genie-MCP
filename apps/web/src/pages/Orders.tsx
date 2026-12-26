import { DeliveryScooterLoader } from '../components/loaders'
import { useEffect, useState } from 'react'
import { api } from '../api'
import { useStore } from '../store'
import { label, rupees, time } from '../lib/domain'
import { Alert, Dialog, Empty, Loading } from '../components/ui'
import { FoodImage } from '../components/FoodImage'
import { Icon } from '../components/icons'

type Order = {
  order_id: string; status: string; restaurant: string; total: number; placed_at: string; estimated_eta_minutes: number
  address: string; city: string; history: { status: string; at: string }[]
  items: { dish_id: string; name: string; quantity: number; unit_price: number }[]
}
const STAGES = ['PLACED', 'ACCEPTED', 'PREPARING', 'OUT_FOR_DELIVERY', 'DELIVERED']
const stage = (s: string) => label(s.toLowerCase())
const date = (iso: string) => new Date(/[zZ]|[+-]\d\d:\d\d$/.test(iso) ? iso : iso + 'Z').toLocaleDateString('en-IN', { day: 'numeric', month: 'short', timeZone: 'Asia/Kolkata' })

function Tracker({ order }: { order: Order }) {
  const at = STAGES.indexOf(order.status)
  return <ol className="tracker" aria-label="Order progress">{STAGES.map((s, i) => {
    const when = order.history.find(h => h.status === s)?.at
    const state = i < at || order.status === 'DELIVERED' ? 'done' : i === at ? 'now' : 'next'
    return <li key={s} className={state} aria-current={state === 'now' ? 'step' : undefined}>
      <span className="bead">{state === 'done' && <Icon name="check" size={14} />}</span>
      <span><b>{stage(s)}</b><small>{when ? time(when) : 'Not yet'}<span className="sr">, {state === 'next' ? 'upcoming' : state === 'now' ? 'current stage' : 'completed'}</span></small></span></li>
  })}</ol>
}

function Card({ o, onCancel, onHide }: { o: Order; onCancel: () => void; onHide: () => void }) {
  const live = !['DELIVERED', 'CANCELLED'].includes(o.status)
  const [open, setOpen] = useState(false)
  const short = o.order_id.slice(0, 8).toUpperCase()
  return <article className={`paper order ${live ? 'live' : ''}`} aria-label={`Order ${short}`}>
    <header><div><h2>{o.restaurant}</h2><small>Order {short}, <span className="nowrap">{date(o.placed_at)} at {time(o.placed_at)}</span></small></div>
      <span className={`status ${o.status.toLowerCase()}`}>{stage(o.status)}</span></header>
    {live && <Tracker order={o} />}
    {!live && <button className="textbtn" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? 'Hide details' : 'Show details'}</button>}
    {(live || open) && <>
      {!live && o.status === 'DELIVERED' && <Tracker order={o} />}
      <ul className="review-lines">{o.items.map(i => <li key={i.dish_id}><FoodImage name={i.name} /><span><b>{i.name}</b><small>{i.quantity} × {rupees(i.unit_price)}</small></span><span className="amount">{rupees(i.quantity * i.unit_price)}</span></li>)}</ul>
      <dl className="facts"><div><dt>Delivering to</dt><dd>{o.address}, {o.city}</dd></div>
        <div><dt>Estimate at ordering</dt><dd>About {o.estimated_eta_minutes} minutes</dd></div></dl></>}
    <footer><span>Total <b>{rupees(o.total)}</b></span>
      {['PLACED', 'ACCEPTED'].includes(o.status) && <button className="btn danger" onClick={onCancel}>Cancel order</button>}
      {o.status === 'DELIVERED' && <button className="btn danger" onClick={onHide}>Delete from history</button>}</footer>
  </article>
}

export function Orders() {
  const { say } = useStore()
  const [orders, setOrders] = useState<Order[]>(), [error, setError] = useState(''), [cancelling, setCancelling] = useState<Order>()
  const load = () => api('/api/orders').then(r => { setOrders(r.orders); setError('') }).catch(e => setError(e.message))
  useEffect(() => { load(); const id = setInterval(load, 4000); addEventListener('orders-changed', load); return () => { clearInterval(id); removeEventListener('orders-changed', load) } }, [])
  async function cancel() {
    const id = cancelling!.order_id
    setCancelling(undefined)
    try { await api(`/api/orders/${id}/cancel`, undefined, 'POST'); say('Order cancelled') } catch (e: any) { say(e.message, true) }
    load()
  }
  // null = all delivered, an Order = that one, undefined = no dialog
  const [hiding, setHiding] = useState<Order | null>(), [busy, setBusy] = useState(false)
  async function hide() {
    setBusy(true)
    try {
      await api(hiding ? `/api/orders/history/${hiding.order_id}` : '/api/orders/history', undefined, 'DELETE')
      say('Removed from history'); setHiding(undefined); await load()
    } catch (e: any) { say(e.message, true) }
    setBusy(false)
  }
  const delivered = orders?.filter(o => o.status === 'DELIVERED') ?? []
  const active = orders?.filter(o => !['DELIVERED', 'CANCELLED'].includes(o.status)) ?? []
  const cancelled = orders?.filter(o => o.status === 'CANCELLED') ?? []
  const card = (o: Order) => <Card key={o.order_id} o={o} onCancel={() => setCancelling(o)} onHide={() => setHiding(o)} />
  return <div className="page">
    <header className="orders-hero"><h1>Orders</h1><p>Track what’s on the way and look back at what you enjoyed.</p>
      {orders && <p className="counts"><span><b>{orders.filter(o => !['DELIVERED', 'CANCELLED'].includes(o.status)).length}</b> active</span><span><b>{orders.filter(o => o.status === 'DELIVERED').length}</b> delivered</span></p>}</header>
    <Alert>{error}</Alert>
    {error && <button className="btn" onClick={() => load()}>Try again</button>}
    {!orders ? !error && <DeliveryScooterLoader /> : !orders.length ? <Empty title="No orders yet"><p>Your orders and their progress will show here.</p><a className="btn primary" href="#/chat">Ask Genie for ideas</a></Empty>
      : <div className="order-cols">
        <section aria-labelledby="active-h"><h2 id="active-h">Active orders</h2>
          {active.length ? active.map(card) : <p>No active orders.</p>}
          {cancelled.length > 0 && <><h2>Cancelled</h2>{cancelled.map(card)}</>}</section>
        <section aria-labelledby="done-h"><h2 id="done-h">Delivered orders</h2>
          {delivered.length ? <><button className="btn danger" onClick={() => setHiding(null)}>Delete all delivered history</button>{delivered.map(card)}</>
            : <p>No delivered orders in your history.</p>}</section>
      </div>}
    {hiding !== undefined && <Dialog title={hiding ? 'Delete from history?' : 'Delete all delivered history?'} onClose={() => setHiding(undefined)}>
      <p>{hiding ? `${hiding.restaurant}, ${rupees(hiding.total)}. This order will be hidden from your history.` : `${delivered.length} delivered order${delivered.length === 1 ? '' : 's'} will be hidden. Active orders stay.`}</p>
      <div className="actions"><button className="btn" onClick={() => setHiding(undefined)}>Keep</button><button className="btn danger" disabled={busy} onClick={hide}>{busy ? 'Deleting…' : <>Delete</>}</button></div></Dialog>}
    {cancelling && <Dialog title="Cancel this order?" onClose={() => setCancelling(undefined)}><p>{cancelling.restaurant}, {rupees(cancelling.total)}. This can’t be undone.</p>
      <div className="actions"><button className="btn" onClick={() => setCancelling(undefined)}>Keep order</button><button className="btn danger" onClick={cancel}>Cancel order</button></div></Dialog>}
  </div>
}

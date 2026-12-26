import { Cart, useStore } from '../store'
import { rupees } from '../lib/domain'
import { FoodImage } from './FoodImage'
import { Icon } from './icons'

export function Stepper({ name, quantity, onChange, disabled }: { name: string; quantity: number; onChange: (n: number) => void; disabled?: boolean }) {
  return <span className="stepper">
    <button type="button" aria-label={`One less ${name}`} disabled={disabled} onClick={() => onChange(quantity - 1)}>−</button>
    <output aria-label={`Quantity of ${name}`}>{quantity}</output>
    <button type="button" aria-label={`One more ${name}`} disabled={disabled || quantity >= 20} onClick={() => onChange(quantity + 1)}>+</button></span>
}

/** Each hard cap with where it came from. The preferred meal budget is not one and is never shown here. */
function Limits({ cart, onNavigate }: { cart: Cart; onNavigate?: () => void }) {
  const caps = [
    { key: 'profile', text: 'Profile order limit', value: cart.order_limit, href: '#/profile', action: 'Change in Profile' },
    { key: 'chat', text: 'This chat’s budget', value: cart.chat_budget, href: '#/chat', action: 'Adjust in chat' },
    { key: 'assistant', text: 'Connected assistant’s budget', value: cart.assistant_budget, href: '#/chat', action: 'Remove in chat' },
  ].filter(c => c.value != null)
  if (!caps.length) return null
  const over = caps.filter(c => cart.subtotal > c.value!)
  return <div className={`limits ${over.length ? 'over' : ''}`} role="group" aria-label="Order limits">
    <ul>{caps.map(c => <li key={c.key}><span>{c.text}: <b>{rupees(c.value!)}</b></span><a href={c.href} onClick={onNavigate}>{c.action}</a></li>)}</ul>
    {caps.length > 1 && <small>The lower limit, {rupees(cart.max_total!)}, is enforced.</small>}
    {over.map(c => <small key={c.key}>{rupees(cart.subtotal - c.value!)} above: {c.text.toLowerCase()}.</small>)}
    {over.some(c => c.key !== 'profile') && <small>In chat, give a new amount (“budget ₹800”) or say “remove my budget”.</small>}
  </div>
}

export function CartPanel({ onNavigate }: { onNavigate?: () => void }) {
  const { cart, cartError, refresh, change, pending, busy, review, count } = useStore()
  if (!cart) return <div className="bill">{cartError ? <><p className="alert">{cartError}</p><button className="btn" onClick={refresh}>Try again</button></> : <p>Loading your cart…</p>}</div>
  return <div className="bill">
    <header><h2>Your cart</h2>{count > 0 && <small>{count} {count === 1 ? 'item' : 'items'} from {cart.restaurant}</small>}</header>
    {!cart.items.length && <div className="bill-empty">
      <svg className="plate" viewBox="0 0 120 84" aria-hidden="true"><ellipse cx="60" cy="62" rx="54" ry="16" /><ellipse cx="60" cy="60" rx="34" ry="9" /><path d="M30 56a30 28 0 0 1 60 0Z" /><circle cx="60" cy="25" r="4" /></svg>
      <h3>Your cart is waiting for something delicious</h3><p>Ask Genie, or pick a dish from a menu.</p>
      <a className="btn primary" href="#/browse" onClick={onNavigate}>Explore restaurants</a></div>}
    <ul className="lines">{cart.items.map(i => <li key={i.dish_id}>
      <FoodImage name={i.name} />
      <div><b>{i.name}</b><small>{rupees(i.unit_price)} each</small>
        <div className="line-foot"><Stepper name={i.name} quantity={i.quantity} disabled={pending || busy} onChange={n => n < 1 ? change(i.dish_id, 'remove') : change(i.dish_id, 'set', n)} />
          <button className="textbtn" disabled={pending || busy} onClick={() => change(i.dish_id, 'remove')} aria-label={`Remove ${i.name}`}>Remove</button></div></div>
      <span className="amount">{rupees(i.line_total)}</span></li>)}</ul>
    <Limits cart={cart} onNavigate={onNavigate} />
    {cart.warnings.map(w => <p key={w} className="alert">{w}</p>)}
    {cart.items.length > 0 && <>
      <dl className="sums"><div><dt>Subtotal</dt><dd>{rupees(cart.subtotal)}</dd></div>
        <div className="grand"><dt>Total</dt><dd>{rupees(cart.subtotal)}</dd></div></dl>
      <small>Dish prices only. No fees are listed for these restaurants.</small>
      {cart.max_total != null && cart.subtotal <= cart.max_total && <p className="budget">{rupees(cart.max_total - cart.subtotal)} left within your limit of {rupees(cart.max_total)}</p>}
      <div className="deliver"><Icon name="pin" /><div><b>{cart.delivery.city}</b><small>{cart.delivery.address}</small>
        {cart.delivery.eta != null && <small>About {cart.delivery.eta} min, estimated</small>}</div><a href="#/profile" onClick={onNavigate}>Change</a></div>
      {pending && <p role="status"><small>Updating…</small></p>}
      <button className="btn primary wide" disabled={pending || busy} onClick={() => { onNavigate?.(); review() }}>Review order</button></>}
    <small className="fine">Checks use listed allergens only. Cross-contamination can’t be ruled out.</small>
  </div>
}

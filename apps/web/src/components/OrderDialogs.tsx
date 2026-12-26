import { InlineButtonLoader } from './loaders'
import { useStore } from '../store'
import { dietLabel, label, rupees, time } from '../lib/domain'
import { Dialog } from './ui'
import { FoodImage } from './FoodImage'
import { Icon } from './icons'

export function OrderDialogs() {
  const { me, preview, confirm, reject, highValue, acknowledge, dismissHighValue, conflict, replaceCart, keepCart, pending, busy } = useStore()
  return <>
    {conflict && <Dialog title="Start a new cart?" onClose={keepCart}><p>{conflict.message}</p>
      <div className="actions"><button className="btn" onClick={keepCart}>Keep my cart</button><button className="btn primary" onClick={replaceCart}>Empty it and add this dish</button></div></Dialog>}
    {highValue > 0 && <Dialog title="A large order" onClose={dismissHighValue}>
      <p>This cart comes to <b>{rupees(highValue)}</b>, which is above ₹2,000. Acknowledge the amount to continue to the review. Nothing is ordered yet.</p>
      <div className="actions"><button className="btn" onClick={dismissHighValue}>Cancel</button><button className="btn primary" disabled={busy} onClick={acknowledge}>I understand, review {rupees(highValue)}</button></div></Dialog>}
    {preview && <Dialog title="Review your order" onClose={reject}>
      <p className="review-from">From <b>{preview.restaurant}</b></p>
      <ul className="review-lines">{preview.items.map(i => <li key={i.dish_id}><FoodImage name={i.name} /><span><b>{i.name}</b><small>{i.quantity} × {rupees(i.unit_price)}</small></span><span className="amount">{rupees(i.line_total)}</span></li>)}</ul>
      <dl className="sums"><div><dt>Subtotal</dt><dd>{rupees(preview.total)}</dd></div><div className="grand"><dt>Total</dt><dd>{rupees(preview.total)}</dd></div></dl>
      <dl className="facts">
        <div><dt>Deliver to</dt><dd>{preview.address}, {preview.city ?? me.city}</dd></div>
        <div><dt>Estimated delivery</dt><dd>About {preview.eta} minutes</dd></div>
      </dl>
      <ul className="checks">
        <li><Icon name="check" />Every dish matches your {dietLabel(me.diet).toLowerCase()} diet</li>
        <li><Icon name="check" />{me.allergens.length ? `No listed ${me.allergens.map(a => label(a).toLowerCase()).join(', ')}` : 'You have no allergens saved'}</li>
      </ul>
      <small>Listed allergens only; cross-contamination can’t be ruled out.{preview.expires_at && ` This review is valid until ${time(preview.expires_at)}.`}</small>
      <div className="actions confirm"><button className="btn" onClick={reject} disabled={busy}>Cancel</button>
        <InlineButtonLoader pendingLabel="Placing order…" className="btn primary" disabled={busy || pending} onClick={confirm}>Confirm order · {rupees(preview.total)}</InlineButtonLoader></div>
    </Dialog>}
  </>
}

import { InlineButtonLoader } from './loaders'
import { Dish, useStore } from '../store'
import { label, rupees } from '../lib/domain'
import { FoodImage } from './FoodImage'
import { Stepper } from './CartPanel'
import { Icon } from './icons'

const DIET = { veg: 'Vegetarian', egg: 'Contains egg', nonveg: 'Non-vegetarian' } as Record<string, string>
export const DietMark = ({ type }: { type: string }) => <span className={`dietmark ${type}`} role="img" aria-label={DIET[type] ?? type} title={DIET[type] ?? type} />

export function DishCard({ dish: d, cuisine, closed }: { dish: Dish; cuisine?: string; closed?: boolean }) {
  const { cart, change, pending, busy } = useStore()
  const line = cart?.items.find(i => i.dish_id === d.dish_id)
  return <li className={`dish ${closed ? 'closed' : ''}`}>
    <FoodImage name={d.name} cuisine={cuisine} />
    <div className="dish-body">
      <h3><DietMark type={d.veg_type} />{d.name}</h3>
      {d.restaurant && <a className="dish-from" href={`#/browse/${d.restaurant_id}`}>{d.restaurant}</a>}
      <p className="meta"><span><Icon name="star" size={14} />{d.rating}<span className="sr"> out of 5</span></span>
        <span title={`Spice ${d.spice_level} of 5`}><span className="spice" aria-hidden="true">{[1, 2, 3, 4, 5].map(n => <i key={n} className={n <= d.spice_level ? 'on' : ''} />)}</span>Spice {d.spice_level}/5</span>
        <span><Icon name="clock" size={14} />{d.estimated_eta_minutes} min</span></p>
      <small>{d.prep_minutes} min to prepare{d.jain_friendly && ', Jain friendly'}</small>
      <small>{d.allergens.length ? `Contains ${d.allergens.map(a => label(a).toLowerCase()).join(', ')}` : 'No allergens listed'}</small>
      <div className="dish-foot"><span className="price">{rupees(d.price)}</span>
        {closed ? <span className="unavailable">Unavailable</span>
          : line ? <Stepper name={d.name} quantity={line.quantity} disabled={pending || busy} onChange={n => n < 1 ? change(d.dish_id, 'remove') : change(d.dish_id, 'set', n)} />
            : <InlineButtonLoader pendingLabel="Adding…" className="btn" disabled={pending || busy || !cart} aria-label={`Add ${d.name}`} onClick={() => change(d.dish_id, 'add', 1, d.name)}>Add</InlineButtonLoader>}</div>
    </div>
  </li>
}

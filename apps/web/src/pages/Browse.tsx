import { MenuSkeleton } from '../components/loaders'
import { RestaurantSkeleton } from '../components/loaders'
import { useEffect, useState } from 'react'
import { api } from '../api'
import { Dish, useStore } from '../store'
import { label, rupees } from '../lib/domain'
import { Alert, Dialog, Empty, Loading } from '../components/ui'
import { FoodImage } from '../components/FoodImage'
import { DishCard } from '../components/DishCard'
import { Icon } from '../components/icons'

type Place = {
  restaurant_id: string; name: string; display_name: string; cuisine: string; rating: number; is_orderable: boolean; open_hours: string; hours_note: string
  dishes: { name: string; veg_type: string; price: number; rating: number; estimated_eta_minutes: number }[]
}
const NONE = { q: '', cuisine: '', veg: false, rating: 0, eta: 0, price: '', open: false }
type Filters = typeof NONE
type Band = { key: string; label: string; min: number; max: number | null }

function matching(p: Place, f: Filters, bands: Band[]) {
  const q = f.q.trim().toLowerCase()
  const band = bands.find(b => b.key === f.price)
  return p.dishes.filter(d => (!f.veg || d.veg_type === 'veg') && (!f.eta || d.estimated_eta_minutes <= f.eta) && (!band || (d.price >= band.min && (band.max === null || d.price < band.max)))
    && (!q || p.display_name.toLowerCase().includes(q) || d.name.toLowerCase().includes(q)))
}

function match(p: Place, f: Filters, bands: Band[]) {
  const q = f.q.trim().toLowerCase(), dishes = matching(p, f, bands)
  const needsDish = f.veg || f.eta || f.price || q
  return (!needsDish || dishes.length > 0) && (!f.cuisine || p.cuisine === f.cuisine) && p.rating >= f.rating && (!f.open || p.is_orderable)
}

function PlaceCard({ p, featured, band }: { p: Place; featured?: boolean; band?: string }) {
  const eta = p.dishes.length ? Math.min(...p.dishes.map(d => d.estimated_eta_minutes)) : null
  return <li className={`place ${featured ? 'featured' : ''} ${p.is_orderable ? '' : 'closed'}`}>
    <a href={`#/browse/${p.restaurant_id}`}>
      <FoodImage name={p.cuisine} cuisine={p.cuisine} />
      <div><h3>{p.display_name}</h3>
        <p className="meta"><span>{p.cuisine}</span><span><Icon name="star" size={14} />{p.rating}<span className="sr"> out of 5</span></span>{eta != null && <span><Icon name="clock" size={14} />from {eta} min</span>}</p>
        <small>{p.dishes.length ? band ? `${p.dishes.length} dishes in ${band}, such as ${p.dishes[0].name} at ${rupees(p.dishes[0].price)}` : `${p.dishes.length} dishes for you, from ${rupees(Math.min(...p.dishes.map(d => d.price)))}` : 'No dishes match your preferences'}</small>
        <span className={`status ${p.is_orderable ? '' : 'cancelled'}`}>{p.is_orderable ? 'Open' : 'Closed'}</span><small className="hours">{p.hours_note}</small></div>
    </a></li>
}

const RATINGS = [1, 2, 3, 4, 5]
const stars = (n: number) => `${n} star${n > 1 ? 's' : ''} and above`
const ETAS = [30, 45, 60]

function Controls({ f, bands, places, set }: { f: Filters; bands: Band[]; places: Place[]; set: (p: Partial<Filters>) => void }) {
  const n = (p: Partial<Filters>) => places.filter(x => match(x, { ...f, ...p }, bands)).length
  return <>
    <label className="chip"><input type="checkbox" checked={f.veg} onChange={e => set({ veg: e.target.checked })} /><span>Vegetarian dishes</span></label>
    <label className="chip"><input type="checkbox" checked={f.open} onChange={e => set({ open: e.target.checked })} /><span>Open now</span></label>
    <select aria-label="Rating" value={f.rating} onChange={e => set({ rating: Number(e.target.value) })}><option value={0}>All ratings</option>{RATINGS.map(v => <option key={v} value={v}>{stars(v)} ({n({ rating: v })})</option>)}</select>
    <select aria-label="Delivery" value={f.eta} onChange={e => set({ eta: Number(e.target.value) })}><option value={0}>Delivery: any</option>{ETAS.map(v => <option key={v} value={v}>Within {v} min ({n({ eta: v })})</option>)}</select>
    <select aria-label="Dish price" value={f.price} onChange={e => set({ price: e.target.value })}><option value="">Dish price: any</option>{bands.map(b => <option key={b.key} value={b.key}>{b.label} ({n({ price: b.key })})</option>)}</select>
  </>
}

// Filters survive going into a menu and back.
let remembered: Filters = NONE

/** Opens Browse with just these filters, from Home or the header search. */
export function searchFor(p: Partial<Filters>) {
  remembered = { ...NONE, ...p }
  dispatchEvent(new Event('browse-filters'))
  location.hash = '#/browse'
}

function Discover() {
  const { me } = useStore()
  const [places, setPlaces] = useState<Place[]>(), [error, setError] = useState('')
  const [f, setF] = useState(remembered), [shown, setShown] = useState(12)
  const [bands, setBands] = useState<Band[]>([]), [draft, setDraft] = useState<Filters>()
  const set = (p: Partial<Filters>) => { remembered = { ...f, ...p }; setF(remembered); setShown(12) }
  const load = () => { setError(''); api('/api/browse').then(r => { setPlaces(r.restaurants); setBands(r.price_bands) }).catch(e => setError(e.message)) }
  useEffect(load, [])
  useEffect(() => { const f = () => setF(remembered); addEventListener('browse-filters', f); return () => removeEventListener('browse-filters', f) }, [])
  const cuisines = [...new Set(places?.map(p => p.cuisine))].sort()
  const filtering = JSON.stringify(f) !== JSON.stringify(NONE)
  const results = places?.filter(p => match(p, f, bands)).sort((a, b) => Number(b.is_orderable) - Number(a.is_orderable) || Number(!!b.dishes.length) - Number(!!a.dishes.length) || b.rating - a.rating) ?? []
  const featured = filtering ? [] : results.filter(p => p.is_orderable && p.dishes.length).slice(0, 3)
  const rest = results.filter(p => !featured.includes(p))
  return <div className="page browse">
    <header className="browse-hero"><div><h1>Restaurants in {me.city}</h1><small>Dish counts, prices and times respect your diet and allergens. Times are estimates.</small></div></header>
    <div className="filters" role="search">
      <div className="search"><Icon name="search" /><input type="search" aria-label="Search restaurants or dishes" placeholder="Search restaurants or dishes" value={f.q} onChange={e => set({ q: e.target.value })} /></div>
      <div className="chips" role="group" aria-label="Cuisine">{['', ...cuisines].map(c => <label key={c} className="chip"><input type="radio" name="cuisine" checked={f.cuisine === c} onChange={() => set({ cuisine: c })} /><span>{c || 'All cuisines'}</span></label>)}</div>
      <div className="filter-row desktop-filters"><Controls f={f} bands={bands} places={places ?? []} set={set} /></div>
      <button className="btn mobile-filters" onClick={() => setDraft(f)}>Filters</button>
      {filtering && <div className="filter-row" aria-label="Applied filters">
        {([['q', f.q && `Search: ${f.q}`], ['cuisine', f.cuisine], ['veg', f.veg && 'Vegetarian dishes'], ['open', f.open && 'Open now'],
          ['rating', f.rating && stars(f.rating)], ['eta', f.eta && `Within ${f.eta} min`], ['price', bands.find(b => b.key === f.price)?.label]] as [keyof Filters, unknown][])
          .filter(([, text]) => text).map(([key, text]) => <button key={key} className="btn" aria-label={`Remove filter ${text}`} onClick={() => set({ [key]: NONE[key] })}>{String(text)} ×</button>)}
        <button className="textbtn" onClick={() => set(NONE)}>Clear all</button></div>}
      {f.price && <small>A price band includes its lower price, not its upper one.</small>}
      {places && <p role="status">{results.length} of {places.length} restaurants</p>}
    </div>
    {draft && <Dialog sheet title="Filters" onClose={() => setDraft(undefined)}>
      <div className="filter-row"><Controls f={draft} bands={bands} places={places ?? []} set={p => setDraft({ ...draft, ...p })} /></div>
      <div className="actions"><button className="btn" onClick={() => setDraft({ ...NONE, q: f.q, cuisine: f.cuisine })}>Reset</button>
        <button className="btn primary" onClick={() => { set(draft); setDraft(undefined) }}>Show {places?.filter(p => match(p, draft, bands)).length ?? 0} restaurants</button></div></Dialog>}
    <Alert>{error}</Alert>
    {error && <button className="btn" onClick={load}>Try again</button>}
    {!places ? !error && <RestaurantSkeleton /> : !places.length ? <Empty title="No restaurants in this city"><p>There is nothing to show for {me.city} yet.</p></Empty> : !results.length ? <Empty title="No restaurant matches"><p>{me.city} has {places.length} restaurants, but none match all of these. Loosen a filter or clear the search.</p><button className="btn" onClick={() => set(NONE)}>Clear filters</button></Empty> : <>
      {featured.length > 0 && <section aria-labelledby="top"><h2 id="top">Highest rated, open now</h2><ul className="featured-grid">{featured.map(p => <PlaceCard key={p.restaurant_id} p={p} featured />)}</ul></section>}
      <section aria-labelledby="all"><h2 id="all">{filtering ? `${results.length} found` : 'More restaurants'}</h2>
        <ul className="places">{rest.slice(0, shown).map(p => <PlaceCard key={p.restaurant_id} band={bands.find(b => b.key === f.price)?.label} p={f.price || f.veg || f.eta ? { ...p, dishes: matching(p, f, bands) } : p} />)}</ul>
        {rest.length > shown && <button className="btn more" onClick={() => setShown(shown + 12)}>Show more</button>}</section></>}
  </div>
}

function Menu({ id }: { id: string }) {
  const [menu, setMenu] = useState<any>(), [error, setError] = useState(''), [veg, setVeg] = useState(false), [sort, setSort] = useState('rating')
  const [attempt, setAttempt] = useState(0)
  useEffect(() => { setMenu(undefined); setError(''); api(`/api/restaurants/${encodeURIComponent(id)}/menu`).then(setMenu).catch(e => setError(e.message)) }, [attempt, id])
  const back = <a className="btn back" href="#/browse">All restaurants</a>
  if (!menu) return <div className="page">{back}{error ? <><Alert>{error}</Alert><button className="btn" onClick={() => setAttempt(n => n + 1)}>Try again</button></> : <MenuSkeleton />}</div>
  const r = menu.restaurant
  const dishes: Dish[] = menu.dishes.filter((d: Dish) => !veg || d.veg_type === 'veg')
    .sort((a: Dish, b: Dish) => sort === 'price' ? a.price - b.price : sort === 'eta' ? a.estimated_eta_minutes - b.estimated_eta_minutes : b.rating - a.rating)
  const why = Object.entries(menu.excluded_reasons as Record<string, number>).map(([k, n]) => `${n} for ${k === 'bad_data' ? 'incomplete data' : label(k).toLowerCase()}`).join(', ')
  return <div className="page">{back}
    <header className="menu-hero"><FoodImage name={r.cuisine} cuisine={r.cuisine} eager />
      <div><h1>{r.display_name}</h1><p className="meta"><span>{r.cuisine}</span><span><Icon name="star" size={14} />{r.rating}</span><span>{r.city}</span></p>
        <span className={`status ${r.is_orderable ? '' : 'cancelled'}`}>{r.is_orderable ? 'Open now' : 'Closed right now'}</span> <small>{r.hours_note}</small></div></header>
    {menu.excluded_count > 0 && <p className="note">{menu.excluded_count} dishes are hidden by your profile: {why}.</p>}
    <div className="filter-row"><label className="chip"><input type="checkbox" checked={veg} onChange={e => setVeg(e.target.checked)} /><span>Vegetarian only</span></label>
      <select aria-label="Sort dishes" value={sort} onChange={e => setSort(e.target.value)}><option value="rating">Highest rated</option><option value="price">Lowest price</option><option value="eta">Fastest</option></select></div>
    {dishes.length ? <ul className="dishes">{dishes.map(d => <DishCard key={d.dish_id} dish={d} cuisine={r.cuisine} closed={!r.is_orderable} />)}</ul>
      : <Empty title="Nothing to show here"><p>No dish on this menu fits these filters and your profile.</p></Empty>}
    <small>{menu.message}</small>
  </div>
}

export function Browse({ id }: { id?: string }) {
  return id ? <Menu id={id} /> : <Discover />
}

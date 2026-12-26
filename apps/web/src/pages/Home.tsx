import { RestaurantSkeleton } from '../components/loaders'
import { useEffect, useState } from 'react'
import { api } from '../api'
import { useStore } from '../store'
import { getGreetingName, label, rupees } from '../lib/domain'
import { LEVEL, level, readQuest } from '../lib/quest'
import { Alert, Loading } from '../components/ui'
import { FoodImage } from '../components/FoodImage'
import { GenieHero } from '../components/GenieHero'
import { Icon } from '../components/icons'
import { Suggestions } from '../components/Suggestions'
import { searchFor } from './Browse'

export type BrowseDish = { dish_id: string; name: string; veg_type: string; spice_level: number; price: number; rating: number; estimated_eta_minutes: number }
export type Place = { restaurant_id: string; display_name: string; cuisine: string; rating: number; is_orderable: boolean; hours_note: string; dishes: BrowseDish[] }

function Orders() {
  const [orders, setOrders] = useState<any[]>()
  useEffect(() => { const load = () => api('/api/orders').then(r => setOrders(r.orders)).catch(() => { }); load(); const id = setInterval(load, 8000); return () => clearInterval(id) }, [])
  const active = orders?.find(o => !['DELIVERED', 'CANCELLED'].includes(o.status))
  const delivered = orders?.filter(o => o.status === 'DELIVERED').length ?? 0
  return <section className="panel" aria-labelledby="home-orders"><h2 id="home-orders">My orders</h2>
    {!orders ? <p>Loading…</p> : <>
      {active ? <p><b>{active.restaurant}</b><br /><span className="status">{label(active.status.toLowerCase())}</span></p> : <p>No active orders.</p>}
      <small>{delivered} delivered in your history</small>
      <a className="btn" href="#/orders">{active ? 'Track order' : 'View history'}</a></>}
  </section>
}

export function Home() {
  const { me, send, busy } = useStore()
  const [places, setPlaces] = useState<Place[]>(), [error, setError] = useState('')
  const load = () => { setError(''); api('/api/browse').then(r => setPlaces(r.restaurants)).catch(e => setError(e.message)) }
  useEffect(load, [me.city, me.diet, me.allergens])
  const name = getGreetingName(me), quest = readQuest(me.email)
  const usable = places?.filter(p => p.dishes.length) ?? []
  const top = [...usable].sort((a, b) => Number(b.is_orderable) - Number(a.is_orderable) || b.rating - a.rating).slice(0, 6)
  const cuisines = [...new Set(places?.map(p => p.cuisine))].sort()
  const dishes = usable.filter(p => p.is_orderable).flatMap(p => p.dishes.map(d => ({ ...d, p }))).sort((a, b) => b.rating - a.rating || a.price - b.price)
  const best = dishes.filter((d, i) => dishes.findIndex(x => x.name === d.name) === i).slice(0, 4)
  const ask = (text: string) => { send(text); location.hash = '#/chat' }
  return <div className="page home">
    <div className="home-main">
      <section className="hero">
        <p className="eyebrow">{name ? `Welcome back, ${name}` : 'Good food. Good mood.'}</p>
        <h1>Hungry? Let Twiggy Genie find your next favourite.</h1>
        <p>Tell Genie what you’re craving, or explore restaurants in {me.city}.</p>
        <div className="hero-actions"><a className="btn gold" href="#/chat">Ask Genie</a><a className="btn glass" href="#/browse">Explore restaurants</a></div>
      </section>
      <Alert>{error}</Alert>
      {error && <button className="btn" onClick={load}>Try again</button>}
      {!places ? !error && <RestaurantSkeleton home /> : <>
        <Suggestions />
        <section aria-labelledby="home-cuisines"><h2 id="home-cuisines">What are you in the mood for?</h2>
          <ul className="cuisines"><li><button onClick={() => searchFor({})}><FoodImage name="Veg Thali Coastal" />All</button></li>
            {cuisines.map(c => <li key={c}><button onClick={() => searchFor({ cuisine: c })}><FoodImage name={c} cuisine={c} />{c}</button></li>)}</ul></section>
        <section aria-labelledby="home-top"><div className="section-head"><h2 id="home-top">Top rated in {me.city}</h2><a href="#/browse">View all</a></div>
          {top.length ? <ul className="cards">{top.map(p => <li key={p.restaurant_id} className={p.is_orderable ? '' : 'closed'}><a href={`#/browse/${p.restaurant_id}`}>
            <FoodImage name={p.cuisine} cuisine={p.cuisine} />
            <span><b>{p.display_name}</b>
              <span className="meta"><span>{p.cuisine}</span><span><Icon name="star" size={14} />{p.rating}</span><span><Icon name="clock" size={14} />from {Math.min(...p.dishes.map(d => d.estimated_eta_minutes))} min</span></span>
              <small>{p.dishes.length} dishes for you, from {rupees(Math.min(...p.dishes.map(d => d.price)))}</small>
              <span className={`status ${p.is_orderable ? '' : 'cancelled'}`}>{p.is_orderable ? 'Open' : 'Closed'}</span> <small>{p.hours_note}</small></span></a></li>)}</ul>
            : <p className="panel">No restaurant in {me.city} has dishes that match your diet and allergens.</p>}</section>
        {best.length > 0 && <section aria-labelledby="home-dishes"><h2 id="home-dishes">Highest rated dishes open now</h2>
          <ul className="minis">{best.map(d => <li key={d.dish_id}><a href={`#/browse/${d.p.restaurant_id}`}><FoodImage name={d.name} cuisine={d.p.cuisine} />
            <span><b>{d.name}</b><small>{d.p.display_name}</small><small>{rupees(d.price)} · rated {d.rating}</small></span></a></li>)}</ul></section>}
      </>}
    </div>
    <div className="home-side">
      <section className="panel genie-panel" aria-labelledby="home-genie"><GenieHero small /><h2 id="home-genie">{name ? `Hi ${name}!` : 'Hello!'} Need an idea?</h2>
        <ul className="prompts">{['Find spicy food', 'Something under ₹300', 'Surprise me'].map(p => <li key={p}><button className="btn" disabled={busy} onClick={() => ask(p)}>{p}</button></li>)}</ul>
        <a className="btn primary" href="#/chat">Open chat</a></section>
      <section className="panel" aria-labelledby="home-quest"><h2 id="home-quest">Food Quest</h2>
        <p>Level {level(quest.xp)} · {quest.xp} XP</p>
        <progress aria-label="XP to the next level" value={quest.xp % LEVEL} max={LEVEL} />
        <small>Cosmetic progress, not redeemable for money or discounts.</small>
        <a className="btn" href="#/game-zone">Play</a></section>
      <Orders />
    </div>
  </div>
}

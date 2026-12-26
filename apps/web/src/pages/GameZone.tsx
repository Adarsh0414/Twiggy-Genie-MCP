import { InlineButtonLoader } from '../components/loaders'
import { FoodGameLoader } from '../components/loaders'
import { useEffect, useState } from 'react'
import { api } from '../api'
import { useStore } from '../store'
import { getGreetingName, rupees } from '../lib/domain'
import { BADGES, LEVEL, Quest, level, readQuest, saveQuest } from '../lib/quest'
import { Alert, Loading } from '../components/ui'
import { FoodImage } from '../components/FoodImage'
import { DietMark } from '../components/DishCard'
import { Arcade } from '../components/games/Arcade'
import { CravingPicker } from '../components/CravingPicker'
import type { BrowseDish, Place } from './Home'

type Pick = BrowseDish & { place: Place }
type Award = (xp: number, change?: (q: Quest) => Partial<Quest>) => void
const any = <T,>(list: T[]) => list[Math.floor(Math.random() * list.length)]
const shuffle = <T,>(list: T[]) => list.map(v => [Math.random(), v] as const).sort((a, b) => a[0] - b[0]).map(x => x[1])

/** Picks from the same list Browse shows, which the server has already filtered for diet and allergens. */
function Wheel({ places, award }: { places: Place[]; award: Award }) {
  const { me, cart, change, busy, pending } = useStore()
  const [cuisine, setCuisine] = useState(''), [spicy, setSpicy] = useState(''), [most, setMost] = useState(String(me.default_budget))
  const [pick, setPick] = useState<Pick>(), [why, setWhy] = useState(''), [turns, setTurns] = useState(0)
  const cuisines = [...new Set(places.map(p => p.cuisine))].sort()
  function spin() {
    const limit = Math.min(Number(most) || Infinity, cart?.max_total ?? Infinity)
    const fits = places.filter(p => !cuisine || p.cuisine === cuisine).flatMap(p => p.dishes.map(d => ({ ...d, place: p })))
      .filter(d => d.price <= limit && (!spicy || (spicy === 'mild' ? d.spice_level <= 2 : d.spice_level >= 3)))
    const open = fits.filter(d => d.place.is_orderable)
    setTurns(t => t + 1)
    if (!open.length) {
      setPick(undefined)
      return setWhy(fits.length ? 'Matching dishes exist, but those restaurants are closed right now. Try another cuisine or come back later.'
        : 'No dish fits these choices and your diet and allergens. Try a higher price, any spice or any cuisine.')
    }
    setWhy('')
    setPick(any(open.filter(d => d.dish_id !== pick?.dish_id)) ?? open[0])
    const today = new Date().toDateString()
    award(0, q => ({ spins: q.spins + 1, spunOn: today, xp: q.xp + (q.spunOn === today ? 0 : 5) }))
  }
  return <section className="panel game" aria-labelledby="wheel-h">
    <div className="game-head"><span className="wheel" style={{ transform: `rotate(${turns * 780}deg)` }} aria-hidden="true" />
      <div><h2 id="wheel-h">Craving wheel</h2><small>About 30 seconds · 5 XP for your first spin each day</small></div></div>
    <div className="game-controls">
      <label>Cuisine<select value={cuisine} onChange={e => setCuisine(e.target.value)}><option value="">Any</option>{cuisines.map(c => <option key={c}>{c}</option>)}</select></label>
      <label>Spice<select value={spicy} onChange={e => setSpicy(e.target.value)}><option value="">Any</option><option value="mild">Mild (0 to 2)</option><option value="hot">Spicy (3 to 5)</option></select></label>
      <label>Price up to (₹)<input type="number" min={0} inputMode="numeric" value={most} onChange={e => setMost(e.target.value)} /></label>
    </div>
    <button className="btn gold" onClick={spin}>{pick ? 'Spin again' : 'Spin the wheel'}</button>
    <div role="status">{why && <p>{why}</p>}
      {pick && <div className="result"><FoodImage name={pick.name} cuisine={pick.place.cuisine} />
        <div><h3><DietMark type={pick.veg_type} />{pick.name}</h3><a href={`#/browse/${pick.place.restaurant_id}`}>{pick.place.display_name}</a>
          <p>{rupees(pick.price)} · rated {pick.rating} · spice {pick.spice_level}/5 · about {pick.estimated_eta_minutes} min</p>
          <InlineButtonLoader pendingLabel="Adding…" className="btn primary" disabled={busy || pending || !cart} onClick={() => change(pick.dish_id, 'add', 1, pick.name)}>Add to cart</InlineButtonLoader></div></div>}</div>
  </section>
}

type Round = { name: string; cuisine: string; choices: string[] }
function rounds(places: Place[]): Round[] {
  const served = new Map<string, Set<string>>()
  places.forEach(p => p.dishes.forEach(d => { const name = d.name.replace(/\s*\(.*\)$/, ''); served.set(name, (served.get(name) ?? new Set()).add(p.cuisine)) }))
  const cuisines = [...new Set(places.map(p => p.cuisine))]
  // Only dishes served by exactly one cuisine here have a fair answer.
  return shuffle([...served].filter(([, c]) => c.size === 1)).slice(0, 5).map(([name, c]) => {
    const cuisine = [...c][0]
    return { name, cuisine, choices: shuffle([cuisine, ...shuffle(cuisines.filter(x => x !== cuisine)).slice(0, 3)]) }
  })
}

function Detective({ places, award }: { places: Place[]; award: Award }) {
  const { me } = useStore()
  const [game, setGame] = useState<Round[]>(), [at, setAt] = useState(0), [chosen, setChosen] = useState(''), [score, setScore] = useState(0)
  const start = () => { setGame(rounds(places)); setAt(0); setChosen(''); setScore(0) }
  const round = game?.[at]
  const playable = new Set(places.filter(p => p.dishes.length).map(p => p.cuisine)).size > 1
  function answer(c: string) { setChosen(c); if (c === round!.cuisine) setScore(s => s + 1) }
  function next() {
    if (at + 1 === game!.length) award(score * 10, q => ({ detective: q.detective + 1 }))
    setAt(at + 1); setChosen('')
  }
  const name = getGreetingName(me)
  return <section className="panel game" aria-labelledby="det-h">
    <div className="game-head"><img src="/images/mascot/genie-chef-thinking.webp" alt="" width={72} height={72} />
      <div><h2 id="det-h">Cuisine detective</h2><small>Five dishes · about a minute · 10 XP for each right answer</small></div></div>
    {!playable ? <p>Your city and diet leave only one cuisine, so there is nothing to guess.</p>
      : !game ? <button className="btn gold" onClick={start}>Start</button>
        : round ? <>
          <p>Dish {at + 1} of {game.length}: which cuisine’s menu is <b>{round.name}</b> on in {me.city}?</p>
          <div className="clue"><FoodImage name={round.name} /></div>
          <div className="choices">{round.choices.map(c => <button key={c} className={`btn ${chosen && c === round.cuisine ? 'right' : chosen === c ? 'wrong' : ''}`} disabled={!!chosen} onClick={() => answer(c)}>{c}</button>)}</div>
          <p role="status">{chosen && (chosen === round.cuisine ? 'Right. ' : 'Not quite. ') + `${round.name} is on ${round.cuisine} menus here.`}</p>
          {chosen && <button className="btn primary" onClick={next}>{at + 1 === game.length ? 'See score' : 'Next dish'}</button>}
        </> : <><p role="status"><b>{score} of {game.length}</b> right{score >= 3 ? `, well played${name ? ` ${name}` : ''}` : ''}. You earned {score * 10} XP.</p><button className="btn" onClick={start}>Play again</button></>}
  </section>
}

export function GameZone() {
  const { me } = useStore()
  const [places, setPlaces] = useState<Place[]>(), [error, setError] = useState('')
  const [quest, setQuest] = useState(() => readQuest(me.email))
  const load = () => { setError(''); api('/api/browse').then(r => setPlaces(r.restaurants)).catch(e => setError(e.message)) }
  useEffect(load, [])
  const award: Award = (xp, change) => {
    const now = readQuest(me.email)
    const next = { ...now, xp: now.xp + xp, ...change?.(now) }
    saveQuest(me.email, next); setQuest(next)
  }
  return <div className="page games">
    <header className="game-hero"><img src="/images/mascot/genie-chef-celebrate.webp" alt="" width={150} height={150} />
      <div><h1>Game Zone</h1><p>Food Quest: play for fun, find something to eat. Skip it any time; ordering works the same.</p></div></header>
    <section className="panel xp" aria-label="Your progress">
      <p><b>Level {level(quest.xp)}</b> · {quest.xp} XP</p>
      <progress aria-label="XP to the next level" value={quest.xp % LEVEL} max={LEVEL} />
      <ul className="badges">{BADGES.map(([title, how, has]) => <li key={title} className={has(quest) ? 'won' : ''}><b>{title}</b><small>{has(quest) ? 'Earned' : how}</small></li>)}</ul>
      <small>XP and badges are cosmetic, not redeemable for money or discounts. Saved on this device for your account.</small>
    </section>
    <Arcade best={quest.best ?? {}} onEnd={(id, score) => award(score > 0 ? 5 : 0, q => ({ best: { ...q.best, [id]: Math.max(score, q.best?.[id] ?? 0) } }))} />
    <Alert>{error}</Alert>
    {error && <button className="btn" onClick={load}>Try again</button>}
    {!places ? !error && <FoodGameLoader /> : <div className="game-grid">
      <Wheel places={places} award={award} />
      <Detective places={places} award={award} />
      <section className="panel game" aria-labelledby="mood-h"><h2 id="mood-h">Food mood</h2><small>Answer a few questions and Genie searches for you in chat.</small><CravingPicker /></section>
    </div>}
    <p><a className="btn" href="#/browse">Back to restaurants</a> <a className="btn" href="#/chat">Chat with Genie</a></p>
  </div>
}

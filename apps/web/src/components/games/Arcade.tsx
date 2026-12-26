import { Suspense, lazy, useEffect, useRef, useState } from 'react'
import { FoodGameLoader } from '../loaders'
import { BricksArtwork, CatchArtwork, MemoryArtwork, MergeArtwork, SnakeArtwork, StackArtwork } from './ArcadeArt'
import './arcade.css'

const GAMES = {
  snake: { name: 'Hungry Snake', about: 'Eat the food and grow. Avoid the walls and your own tail.', controls: 'Press any arrow key or direction button to start and steer.', Art: SnakeArtwork, Game: lazy(() => import('./Snake')) },
  memory: { name: 'Memory Match', about: 'Find all six food pairs in as few moves as you can.', controls: 'Tap a card, or Tab to it and press Enter.', Art: MemoryArtwork, Game: lazy(() => import('./Memory')) },
  catch: { name: 'Food Catch', about: 'Catch the food and dodge the flames. You have three lives.', controls: 'Press Start, then tap a lane, use the arrow buttons or arrow keys.', Art: CatchArtwork, Game: lazy(() => import('./Catch')) },
  stack: { name: 'Stack the Dosa', about: 'Drop each dosa onto the one below. A full miss ends it.', controls: 'Tap the board or press the button to drop.', Art: StackArtwork, Game: lazy(() => import('./Stack')) },
  merge: { name: 'Food 2048', about: 'Merge matching tiles, from chilli up to thali and beyond.', controls: 'Swipe the board, use arrow keys or the direction buttons.', Art: MergeArtwork, Game: lazy(() => import('./Merge')) },
  bricks: { name: 'Brick Breaker', about: 'Keep the ball up and clear all 24 food bricks.', controls: 'Press Start, then drag on the board, use the arrow buttons or arrow keys.', Art: BricksArtwork, Game: lazy(() => import('./Bricks')) },
}
type Id = keyof typeof GAMES
const bestText = (id: Id, best?: number) => best === undefined ? 'No best score yet' : `Best: ${best}${id === 'memory' ? ' points (30 minus moves)' : ''}`

export function Arcade({ best, onEnd }: { best: Record<string, number>; onEnd: (id: Id, score: number) => void }) {
  const [open, setOpen] = useState<Id>()
  const title = useRef<HTMLHeadingElement>(null), area = useRef<HTMLElement>(null)
  const cards = useRef<Partial<Record<Id, HTMLButtonElement | null>>>({})
  const game = open && GAMES[open]
  const show = () => {
    area.current?.scrollIntoView({ block: 'start', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches || document.documentElement.classList.contains('calm') ? 'auto' : 'smooth' })
    title.current?.focus({ preventScroll: true })
  }
  useEffect(() => { if (open) show() }, [open])
  const close = () => { const from = open!; setOpen(undefined); cards.current[from]?.focus() }
  return <>
    <section className="panel game arcade" aria-labelledby="arcade-h">
      <h2 id="arcade-h">Arcade</h2>
      <small>Pick a game. Scores, XP and badges are cosmetic only.</small>
      <ul className="arcade-grid">{(Object.keys(GAMES) as Id[]).map(id => { const { name, about, Art } = GAMES[id], on = open === id
        return <li key={id} className={on ? 'arcade-card on' : 'arcade-card'}>
          <Art />
          <div>
            <h3>{name}</h3>
            <p>{about}</p>
            <small>{bestText(id, best[id])}</small>
            <button ref={el => { cards.current[id] = el }} className={`btn ${on ? 'primary' : 'gold'}`} aria-pressed={on} aria-label={on ? `${name}, selected` : `Play ${name}`} onClick={() => on ? show() : setOpen(id)}>{on ? '✓ Selected' : 'Play'}</button>
          </div>
        </li> })}</ul>
    </section>
    {open && game && <section ref={area} className="panel game play" aria-labelledby="play-h">
      <div className="play-head"><h2 id="play-h" ref={title} tabIndex={-1}>{game.name}</h2><button className="btn" onClick={close}>✕ Back to games</button></div>
      <p>{game.about} {game.controls}</p>
      <small>{bestText(open, best[open])}. Cosmetic only.</small>
      <Suspense fallback={<FoodGameLoader />}><game.Game key={open} onEnd={(score: number) => onEnd(open, score)} /></Suspense>
    </section>}
  </>
}

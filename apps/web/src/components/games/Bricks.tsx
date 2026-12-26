import './games.css'
import { useEffect, useState } from 'react'
import { useTick } from './useTick'

const FOOD = ['🍅', '🧀', '🥟', '🍮']
const fresh = () => ({ x: 50, y: 80, dx: 1.1, dy: -1.3, paddle: 50, bricks: [...Array(24).keys()], lives: 3 })
const clamp = (v: number) => Math.max(12, Math.min(88, v))

/** The board is 100 by 100 units: 4 rows of 6 bricks, paddle 24 wide at y 92. */
export default function Bricks({ onEnd }: { onEnd: (score: number) => void }) {
  const [g, setG] = useState(fresh), [running, setRunning] = useState(false)
  const score = 24 - g.bricks.length, over = g.lives <= 0 || !g.bricks.length
  useTick(running, 30, () => setG(s => {
    let { x, y, dx, dy, bricks, lives } = s
    x += dx; y += dy
    if (x < 3 || x > 97) { dx = -dx; x = Math.max(3, Math.min(97, x)) }
    if (y < 3) { dy = -dy; y = 3 }
    const hit = y < 32 && y >= 0 ? Math.floor(y / 8) * 6 + Math.floor(x / (100 / 6)) : -1
    if (bricks.includes(hit)) { bricks = bricks.filter(b => b !== hit); dy = -dy }
    if (dy > 0 && y >= 89 && y <= 93 && Math.abs(x - s.paddle) <= 14) { dy = -Math.abs(dy); dx = (x - s.paddle) / 8 }
    if (y > 100) return { ...fresh(), paddle: s.paddle, bricks, lives: lives - 1 }
    return { ...s, x, y, dx, dy, bricks, lives }
  }), () => setRunning(false))
  useEffect(() => { if (over) { setRunning(false); onEnd(score) } }, [over])
  const to = (paddle: number) => setG(s => ({ ...s, paddle: clamp(paddle) }))
  return <div className="snake" onKeyDown={e => { if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') { e.preventDefault(); to(g.paddle + (e.key === 'ArrowLeft' ? -8 : 8)) } }}>
    <p role="status">Bricks {score}/24, lives {Math.max(0, g.lives)}{over ? (g.bricks.length ? '. Game over.' : '. Cleared!') : ''}</p>
    <svg className="bricks" viewBox="0 0 100 100" tabIndex={0} aria-label="Brick Breaker board. Use left and right arrow keys, drag, or the buttons."
      onPointerMove={e => { const r = e.currentTarget.getBoundingClientRect(); to((e.clientX - r.left) / r.width * 100) }}>
      {g.bricks.map(b => <text key={b} x={(b % 6 + .5) * 100 / 6} y={Math.floor(b / 6) * 8 + 6.5} textAnchor="middle" fontSize="7">{FOOD[Math.floor(b / 6)]}</text>)}
      <circle cx={g.x} cy={g.y} r="2.5" /><rect x={g.paddle - 12} y="92" width="24" height="3" rx="1.5" />
    </svg>
    <button className="btn primary" onClick={() => { if (over) setG(fresh()); setRunning(over || !running) }}>{over ? 'New brick game' : running ? 'Pause' : 'Start'}</button>
    <p><button className="btn" aria-label="Move left" onClick={() => to(g.paddle - 8)}>←</button> <button className="btn" aria-label="Move right" onClick={() => to(g.paddle + 8)}>→</button></p>
  </div>
}

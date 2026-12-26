import './games.css'
import { useEffect, useState } from 'react'
import { useTick } from './useTick'

const LANES = 5, ROWS = 8
type Item = { x: number; y: number; icon: string }
const fresh = () => ({ plate: 2, items: [] as Item[], score: 0, lives: 3, step: 0 })

export default function Catch({ onEnd }: { onEnd: (score: number) => void }) {
  const [g, setG] = useState(fresh), [running, setRunning] = useState(false)
  const over = g.lives <= 0
  const move = (by: number) => setG(s => ({ ...s, plate: Math.max(0, Math.min(LANES - 1, s.plate + by)) }))
  useTick(running, 320, () => setG(s => {
    if (s.lives <= 0) return s
    let { score, lives } = s
    const items: Item[] = []
    for (const it of s.items) {
      const y = it.y + 1, burnt = it.icon === '🔥'
      if (y < ROWS - 1) items.push({ ...it, y })
      else if (it.x === s.plate) { if (burnt) lives--; else score++ }
      else if (!burnt) lives--
    }
    if (s.step % 3 === 0) items.push({ x: Math.floor(Math.random() * LANES), y: 0, icon: ['🥟', '🍅', '🧀', '🔥'][Math.floor(Math.random() * 4)] })
    return { ...s, items, score, lives, step: s.step + 1 }
  }), () => setRunning(false))
  useEffect(() => { if (over) { setRunning(false); onEnd(g.score) } }, [over])
  return <div className="snake" onKeyDown={e => { if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') { e.preventDefault(); move(e.key === 'ArrowLeft' ? -1 : 1) } }}>
    <p role="status">Score {g.score}, lives {g.lives}{over ? '. Game over.' : ''}</p>
    <div className="catch" role="group" tabIndex={0} aria-label="Food Catch board. Use left and right arrow keys or the buttons." onPointerDown={e => { const r = e.currentTarget.getBoundingClientRect(); setG(s => ({ ...s, plate: Math.max(0, Math.min(LANES - 1, Math.floor((e.clientX - r.left) / r.width * LANES))) })) }}>
      {[...Array(LANES * ROWS).keys()].map(i => { const x = i % LANES, y = Math.floor(i / LANES)
        return <i key={i}>{y === ROWS - 1 && x === g.plate ? '🍽️' : g.items.find(it => it.x === x && it.y === y)?.icon}</i> })}
    </div>
    <button className="btn primary" onClick={() => { if (over) setG(fresh()); setRunning(over || !running) }}>{over ? 'New catch game' : running ? 'Pause' : 'Start'}</button>
    <p><button className="btn" aria-label="Move left" onClick={() => move(-1)}>←</button> <button className="btn" aria-label="Move right" onClick={() => move(1)}>→</button></p>
  </div>
}

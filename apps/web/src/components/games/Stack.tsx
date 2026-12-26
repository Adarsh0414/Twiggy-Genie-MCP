import './games.css'
import { useState } from 'react'
import { useTick } from './useTick'

type Layer = { left: number; width: number }
const fresh = () => ({ layers: [{ left: 25, width: 50 }] as Layer[], left: 0, step: 4, over: false })

/** Positions are percentages of the board width. */
export default function Stack({ onEnd }: { onEnd: (score: number) => void }) {
  const [g, setG] = useState(fresh), [running, setRunning] = useState(false)
  const top = g.layers[g.layers.length - 1], score = g.layers.length - 1
  useTick(running, 60, () => setG(s => {
    const max = 100 - s.layers[s.layers.length - 1].width, next = s.left + s.step
    return next >= max || next <= 0 ? { ...s, left: Math.max(0, Math.min(max, next)), step: -s.step } : { ...s, left: next }
  }), () => setRunning(false))
  const drop = () => {
    if (g.over) { setG(fresh()); setRunning(true); return }
    if (!running) { setRunning(true); return }
    const left = Math.max(g.left, top.left), width = Math.min(g.left + top.width, top.left + top.width) - left
    if (width <= 0) { setG({ ...g, over: true }); setRunning(false); onEnd(score); return }
    setG({ ...g, layers: [...g.layers, { left, width }], left: 0, step: Math.abs(g.step) })
  }
  const bar = (l: Layer, key: number) => <i key={key} style={{ left: `${l.left}%`, width: `${l.width}%` }} />
  return <div className="snake">
    <p role="status">Layers {score}{g.over ? '. Game over.' : ''}</p>
    <div className="stack" aria-hidden="true" onPointerDown={drop}>
      <div>{!g.over && bar({ left: g.left, width: top.width }, -1)}</div>
      {g.layers.map((l, i) => <div key={i}>{bar(l, i)}</div>).reverse().slice(0, 8)}
    </div>
    <button className="btn primary" onClick={drop}>{g.over ? 'New stack' : running ? 'Drop' : 'Start stacking'}</button>
  </div>
}

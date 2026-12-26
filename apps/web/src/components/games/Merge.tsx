import './games.css'
import { KeyboardEvent, useRef, useState } from 'react'

const TILES = ['', '🌶️', '🧅', '🥔', '🥟', '🫓', '🥞', '🍛', '🍲', '🍮', '🍱', '👑']
const spawn = (b: number[]) => { const open = b.flatMap((v, i) => v ? [] : [i]); const n = [...b]; n[open[Math.floor(Math.random() * open.length)]] = Math.random() < .9 ? 1 : 2; return n }
const fresh = () => ({ board: spawn(spawn(Array(16).fill(0))), score: 0, over: false })
// Cell order for each of the four lines, nearest to the pushed edge first.
const lines = (dir: string) => [0, 1, 2, 3].map(a => [0, 1, 2, 3].map(k => dir === 'Left' ? a * 4 + k : dir === 'Right' ? a * 4 + 3 - k : dir === 'Up' ? k * 4 + a : (3 - k) * 4 + a))
function slide(board: number[], dir: string) {
  const out = Array(16).fill(0); let gain = 0
  for (const line of lines(dir)) {
    const v = line.map(i => board[i]).filter(Boolean)
    for (let i = 0; i < v.length - 1; i++) if (v[i] === v[i + 1]) { v[i]++; gain += 2 ** v[i]; v.splice(i + 1, 1) }
    v.forEach((x, i) => { out[line[i]] = x })
  }
  return { out, gain, moved: out.some((x, i) => x !== board[i]) }
}

export default function Merge({ onEnd }: { onEnd: (score: number) => void }) {
  const [g, setG] = useState(fresh), start = useRef<[number, number]>()
  const move = (dir: string) => {
    if (g.over) return
    const { out, gain, moved } = slide(g.board, dir)
    if (!moved) return
    const board = spawn(out), score = g.score + gain
    const over = !['Up', 'Down', 'Left', 'Right'].some(d => slide(board, d).moved)
    setG({ board, score, over }); if (over) onEnd(score)
  }
  const key = (e: KeyboardEvent) => { if (e.key.startsWith('Arrow')) { e.preventDefault(); move(e.key.slice(5)) } }
  return <div className="snake" onKeyDown={key}>
    <p role="status">Score {g.score}{g.over ? '. No moves left.' : ''}</p>
    <div className="merge" role="group" tabIndex={0} aria-label="2048 board. Use arrow keys, swipe or the buttons."
      onPointerDown={e => { start.current = [e.clientX, e.clientY] }}
      onPointerUp={e => { if (!start.current) return; const x = e.clientX - start.current[0], y = e.clientY - start.current[1]; if (Math.max(Math.abs(x), Math.abs(y)) > 24) move(Math.abs(x) > Math.abs(y) ? (x > 0 ? 'Right' : 'Left') : (y > 0 ? 'Down' : 'Up')) }}>
      {g.board.map((v, i) => <i key={i} role="img" aria-label={v ? `Level ${v}` : 'Empty'} className={v ? 'full' : ''}>{TILES[Math.min(v, TILES.length - 1)]}</i>)}
    </div>
    <div className="pad">{[['Up', '↑'], ['Left', '←'], ['Down', '↓'], ['Right', '→']].map(([d, a]) => <button key={d} className={`btn ${d}`} aria-label={d} onClick={() => move(d)}>{a}</button>)}</div>
    <button className="btn" onClick={() => setG(fresh())}>New tiles</button>
  </div>
}

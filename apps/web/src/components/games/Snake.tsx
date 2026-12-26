import { useEffect, useRef, useState } from 'react'
import './games.css'

const N = 12
type Dir = [number, number]
const DIRS: Record<string, Dir> = { Up: [0, -1], Left: [-1, 0], Down: [0, 1], Right: [1, 0] }
const FOOD = ['🥟', '🍅', '🧀', '🌶️', '🥭']
// Drawing only: each cell is 10 units square, and the game itself still works in cell numbers.
const at = (i: number) => [i % N * 10 + 5, Math.floor(i / N) * 10 + 5]
const angle = (dx: number, dy: number) => Math.atan2(dy, dx) * 180 / Math.PI
const free = (body: number[]) => { const open = [...Array(N * N).keys()].filter(i => !body.includes(i)); return open[Math.floor(Math.random() * open.length)] }
const fresh = () => ({ body: [65, 64], dir: DIRS.Right, next: DIRS.Right, food: 68, score: 0, over: false })

/** One connected snake: a tapered tail, a continuous rounded body and a head that faces the way it moves. */
function SnakeArt({ body, dir, food, icon, over }: { body: number[]; dir: Dir; food: number; icon: string; over: boolean }) {
  const [hx, hy] = at(body[0])
  const spine = body.slice(0, -1).map(at)
  const line = `M${spine.join(' L')}${spine.length === 1 ? ' h0' : ''}`
  const [bx, by] = at(body[body.length - 2]), [tx, ty] = at(body[body.length - 1])
  const tail = `translate(${bx} ${by}) rotate(${angle(tx - bx, ty - by)})`
  const tailShape = 'M0 -3.8 C6 -3.6 10 -1.6 14.2 0 C10 1.6 6 3.6 0 3.8 Z'
  return <svg viewBox={`0 0 ${N * 10} ${N * 10}`} aria-hidden="true">
    <defs><pattern id="snake-tiles" width="20" height="20" patternUnits="userSpaceOnUse"><path className="tile" d="M0 0h10v10H0zM10 10h10v10H10z" /></pattern></defs>
    <rect width={N * 10} height={N * 10} fill="url(#snake-tiles)" />
    {food !== undefined && !body.includes(food) && <g className="food" data-cell={food} transform={`translate(${at(food)})`}>
      <circle r="4.6" /><text textAnchor="middle" dominantBaseline="central" y=".3" fontSize="6.6">{icon}</text></g>}
    <path className="edge" d={line} />
    <path className="tail" d={tailShape} transform={tail} />
    <path className="skin" d={line} data-body={body.join(' ')} />
    {body.slice(1, -1).map((cell, i) => <circle key={cell} className={i % 2 ? 'scale dark' : 'scale'} cx={at(cell)[0]} cy={at(cell)[1]} r="1.8" />)}
    <g className="head" data-cell={body[0]} data-facing={angle(...dir)} transform={`translate(${hx} ${hy}) rotate(${angle(...dir)})`}>
      <path className="tongue" d="M4 0h3.2l1.6 -1.3M7.2 0l1.6 1.3" />
      <path className="face" d="M-3.6 -3.8 C1 -6 6 -3.6 6 0 C6 3.6 1 6 -3.6 3.8 C-5 2 -5 -2 -3.6 -3.8 Z" />
      {[-2.4, 2.4].map(y => <g key={y} transform={`translate(1 ${y})`}>
        <circle className="eye" r="1.7" />
        {over ? <path className="shut" d="M-.9 -.9l1.8 1.8M.9 -.9l-1.8 1.8" /> : <circle className="pupil" cx=".5" r=".85" />}
      </g>)}
      <circle className="nose" cx="4.6" cy="-1" r=".4" /><circle className="nose" cx="4.6" cy="1" r=".4" />
    </g>
  </svg>
}

export default function Snake({ onEnd }: { onEnd: (score: number) => void }) {
  const [g, setG] = useState(fresh), [running, setRunning] = useState(false)
  const board = useRef<HTMLDivElement>(null), diedAt = useRef(0)
  const reverses = (d: Dir, from: Dir) => d[0] === -from[0] && d[1] === -from[1]
  // An arrow is all it takes: it steers, and also starts, resumes or (after a short beat) restarts the game.
  const turn = (d: Dir) => {
    if (g.over) {
      // The beat stops a key still being pressed at the moment of a crash from restarting at once.
      if (Date.now() - diedAt.current < 600 || reverses(d, DIRS.Right)) return
      setG({ ...fresh(), next: d })
    } else {
      if (reverses(d, g.dir)) return
      setG(s => reverses(d, s.dir) ? s : { ...s, next: d })
    }
    setRunning(true)
  }
  const steer = useRef(turn); steer.current = turn
  // Listens on the window so the keys work without clicking the board first, but only while the board is on screen.
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      const d = DIRS[e.key.replace('Arrow', '')]
      if (!d || !e.key.startsWith('Arrow') || e.altKey || e.ctrlKey || e.metaKey) return
      if ((e.target as HTMLElement).closest?.('input, select, textarea, dialog')) return
      const box = board.current!.getBoundingClientRect()
      if (box.bottom <= 0 || box.top >= innerHeight) return
      e.preventDefault(); steer.current(d)
    }
    addEventListener('keydown', key)
    return () => removeEventListener('keydown', key)
  }, [])
  useEffect(() => {
    if (!running) return
    const t = setInterval(() => setG(s => {
      if (s.over) return s
      const x = s.body[0] % N + s.next[0], y = Math.floor(s.body[0] / N) + s.next[1], head = y * N + x
      const ate = head === s.food
      if (x < 0 || y < 0 || x >= N || y >= N || (ate ? s.body : s.body.slice(0, -1)).includes(head)) return { ...s, over: true }
      const body = [head, ...(ate ? s.body : s.body.slice(0, -1))]
      return { ...s, body, dir: s.next, food: ate ? free(body) : s.food, score: s.score + (ate ? 1 : 0), over: body.length === N * N }
    }), 220)
    const hide = () => { if (document.hidden) setRunning(false) }
    document.addEventListener('visibilitychange', hide)
    return () => { clearInterval(t); document.removeEventListener('visibilitychange', hide) }
  }, [running])
  useEffect(() => { if (g.over) { diedAt.current = Date.now(); setRunning(false); onEnd(g.score) } }, [g.over])
  const started = (running || g.over || g.score > 0 || g.body[0] !== fresh().body[0])
  return <div className="snake">
    <p role="status">Score {g.score}{g.over ? '. Game over.' : started ? '' : '. Press an arrow to start.'}</p>
    <div ref={board} className="board" role="group" tabIndex={0} aria-label="Snake board. Use arrow keys or the direction buttons.">
      <SnakeArt body={g.body} dir={g.dir} food={g.food} icon={FOOD[g.score % FOOD.length]} over={g.over} />
    </div>
    {started && <button className="btn primary" onClick={() => { if (g.over) setG(fresh()); setRunning(g.over || !running) }}>{g.over ? 'New snake game' : running ? 'Pause' : 'Resume'}</button>}
    <div className="pad">{Object.entries(DIRS).map(([name, d]) => <button key={name} className={`btn ${name}`} aria-label={name} onClick={() => turn(d)}>{{ Up: '↑', Left: '←', Down: '↓', Right: '→' }[name]}</button>)}</div>
  </div>
}

import { useEffect, useState } from 'react'
import './games.css'

const DISHES = [['🍛', 'Curry'], ['🥟', 'Dumpling'], ['🍜', 'Noodles'], ['🥞', 'Dosa'], ['🍮', 'Custard'], ['🥗', 'Salad']]
const deal = () => { const c = [...DISHES, ...DISHES]; for (let i = c.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [c[i], c[j]] = [c[j], c[i]] } return c }

export default function Memory({ onEnd }: { onEnd: (score: number) => void }) {
  const [cards, setCards] = useState(deal), [up, setUp] = useState<number[]>([]), [found, setFound] = useState<number[]>([]), [moves, setMoves] = useState(0)
  const done = found.length === cards.length
  useEffect(() => {
    if (up.length < 2) return
    if (cards[up[0]][1] === cards[up[1]][1]) { setFound(f => [...f, ...up]); setUp([]); return }
    const t = setTimeout(() => setUp([]), 900)
    return () => clearTimeout(t)
  }, [up])
  // Fewer moves is better, so the saved best is the number of spare moves out of 30.
  useEffect(() => { if (done) onEnd(Math.max(1, 30 - moves)) }, [done])
  const flip = (i: number) => { if (up.length > 1 || up.includes(i) || found.includes(i)) return; if (up.length) setMoves(m => m + 1); setUp([...up, i]) }
  return <div className="memory">
    <p role="status">Moves {moves}{done ? '. All pairs found.' : ''}</p>
    <div className="cards-grid">{cards.map(([icon, name], i) => { const shown = up.includes(i) || found.includes(i)
      return <button key={i} className={`btn ${shown ? 'shown' : ''}`} aria-label={shown ? name : `Hidden card ${i + 1}`} onClick={() => flip(i)}>{shown ? icon : '?'}</button> })}</div>
    <button className="btn" onClick={() => { setCards(deal()); setUp([]); setFound([]); setMoves(0) }}>Restart</button>
  </div>
}

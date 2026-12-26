import { useState } from 'react'
import { api } from '../api'
import { useStore } from '../store'

type Answers = { cuisine: string; spice: string; budget: string; mood: string }
const FIXED: [keyof Answers, string, [string, string][]][] = [
  ['spice', 'How spicy?', [['', 'Any'], ['mild', 'Mild'], ['medium spicy', 'Medium'], ['very spicy', 'Hot']]],
  ['budget', 'Budget for this chat’s order', [['', 'My usual'], ['under ₹200', 'Under ₹200'], ['under ₹400', 'Under ₹400'], ['under ₹600', 'Under ₹600']]],
  ['mood', 'Mood', [['', 'Surprise me'], ['comforting', 'Comfort'], ['light', 'Light'], ['filling', 'Filling'], ['sweet', 'Sweet']]],
]

/** Optional and cosmetic: it only writes a normal chat message, so every safety rule still applies. */
export function CravingPicker() {
  const { busy, send } = useStore()
  const [cuisines, setCuisines] = useState<string[]>([])
  const [a, setA] = useState<Answers>({ cuisine: '', spice: '', budget: '', mood: '' })
  const load = () => { if (!cuisines.length) api('/api/browse').then(r => setCuisines([...new Set<string>(r.restaurants.map((p: any) => p.cuisine))].sort())).catch(() => { }) }
  const questions: typeof FIXED = [['cuisine', 'Cuisine', [['', 'Any'], ...cuisines.map(c => [c, c] as [string, string])]], ...FIXED]
  const message = `Suggest ${[a.spice, a.mood, a.cuisine].filter(Boolean).join(', ') || 'something tasty'} food${a.budget && ` ${a.budget}`}`
  return <details className="craving" onToggle={load}>
    <summary>Choose your mood</summary>
    {questions.map(([key, title, options]) => <label key={key}>{title}
      <select value={a[key]} onChange={e => setA({ ...a, [key]: e.target.value })}>{options.map(([v, t]) => <option key={t} value={v}>{t}</option>)}</select></label>)}
    <button className="btn primary" disabled={busy} onClick={() => { send(message); location.hash = '#/chat' }}>Find my food</button>
  </details>
}

import { useEffect, useState } from 'react'
import { api } from '../api'
import { DishCard } from './DishCard'

export function Suggestions() {
  const [data, setData] = useState<any>()
  useEffect(() => { api('/api/suggestions').then(setData).catch(() => { }) }, [])
  if (!data?.dishes.length) return null
  const w = data.weather
  return <section aria-labelledby="home-now"><h2 id="home-now">{data.title}</h2>
    {w && <small>{Math.round(w.temperature)}°C now · <a href="https://open-meteo.com/" target="_blank" rel="noreferrer">Weather data by Open-Meteo</a></small>}
    <ul className="dishes">{data.dishes.map((d: any) => <DishCard key={d.dish_id} dish={d} />)}</ul>
  </section>
}

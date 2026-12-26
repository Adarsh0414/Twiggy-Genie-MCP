import '../styles/loaders.css'
import { ButtonHTMLAttributes, useEffect, useRef, useState } from 'react'
import { Logo } from './icons'

const bars = <><i className="sk sk-img" /><span className="sk-body"><i className="sk" /><i className="sk short" /><i className="sk shorter" /></span></>
function Skeleton({ kind, what, count }: { kind: string; what: string; count: number }) {
  return <div className={`skgrid ${kind}`} role="status"><span className="sr">Loading {what}…</span>
    {Array.from({ length: count }, (_, i) => <div key={i} className="skcard" aria-hidden="true">{bars}</div>)}</div>
}
/** Browse reuses the real featured-card classes, so the grid sizes the placeholders like the cards. */
const FeaturedSkeleton = () => <section><div className="skgrid featured-grid" role="status">
  {[0, 1, 2].map(i => <div key={i} className="place" aria-hidden="true"><a className="skplace"><i className="food sk" /><div><i className="sk" /><i className="sk short" /><i className="sk shorter" /></div></a></div>)}
  <span className="sr">Loading restaurants…</span></div></section>
export const RestaurantSkeleton = ({ home }: { home?: boolean }) => home ? <Skeleton kind="cards" what="restaurants" count={6} /> : <FeaturedSkeleton />
export const MenuSkeleton = () => <Skeleton kind="dishes" what="the menu" count={6} />

export const DeliveryScooterLoader = () => <div className="loadbox" role="status">
  <svg viewBox="0 0 160 70" width="200" aria-hidden="true">
    <path className="road" d="M0 62H160" />
    <g className="ride"><path d="M48 46h38l10-22h10M96 24l12 26M50 46l6-14h16" fill="none" /><rect x="34" y="20" width="22" height="18" rx="3" /><circle cx="52" cy="52" r="8" /><circle cx="108" cy="52" r="8" /></g>
  </svg>Loading your orders…</div>

export const CookingGenieLoader = ({ message }: { message: string }) => <div className="cooking typing" role="status">
  <svg viewBox="0 0 70 60" width="70" aria-hidden="true">
    <path className="smoke" d="M14 30c-10-8 8-12 0-24M56 30c10-8-8-12 0-24" />
    <path className="steam" d="M28 24c-5-6 5-9 0-16M42 24c-5-6 5-9 0-16" />
    <path className="pot" d="M16 30h38v14a12 12 0 0 1-12 12H28a12 12 0 0 1-12-12zM10 34h6M54 34h6" />
  </svg><span>{message}…</span></div>

export const LampWakeLoader = () => <div className="lampwake" role="status">
  <svg viewBox="0 0 120 90" width="160" aria-hidden="true">
    <path className="smoke" d="M100 38c14-10-10-14 0-30" />
    <path className="lamp" d="M25 52c0-14 46-16 52 0l24-14c-4 18-16 30-36 32l4 10H37l4-10C32 68 25 61 25 52zM25 52C8 40 8 68 28 62" />
  </svg><p className="lampname"><Logo /> Twiggy Genie</p><span className="sr">Loading your profile…</span></div>

export const FoodGameLoader = () => <div className="loadbox" role="status"><span className="bounce" aria-hidden="true">🥟</span>Loading games…</div>

/** Shows its pending label and blocks repeat presses until the action settles. */
export function InlineButtonLoader({ pendingLabel, onClick, disabled, children, ...rest }: Omit<ButtonHTMLAttributes<HTMLButtonElement>, 'onClick'> & { pendingLabel: string; onClick: () => unknown }) {
  const [busy, setBusy] = useState(false), alive = useRef(true)
  useEffect(() => { alive.current = true; return () => { alive.current = false } }, [])
  const run = async () => { setBusy(true); try { await onClick() } finally { if (alive.current) setBusy(false) } }
  return <button {...rest} disabled={disabled || busy} aria-busy={busy} onClick={run}>{busy ? pendingLabel : children}</button>
}

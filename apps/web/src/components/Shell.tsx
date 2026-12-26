import { ReactNode, useEffect, useState } from 'react'
import { useStore } from '../store'
import { getGreetingName, rupees } from '../lib/domain'
import { Icon, Logo } from './icons'
import { CartPanel } from './CartPanel'
import { OrderDialogs } from './OrderDialogs'
import { Dialog, Toasts } from './ui'
import { InstallButton } from './InstallButton'
import { FloatingGenie } from './FloatingGenie'
import { searchFor } from '../pages/Browse'

// id, full name, short name for narrow screens, icon
const NAV = [['home', 'Home', 'Home', 'home'], ['browse', 'Browse', 'Browse', 'browse'], ['chat', 'Chat with Genie', 'Chat', 'chat'], ['orders', 'Orders', 'Orders', 'orders'],
  ['game-zone', 'Game Zone', 'Games', 'game'], ['profile', 'Profile', 'Profile', 'profile']] as const
// The cart stays beside these pages; elsewhere it opens from the header.
const RAIL = ['chat', 'browse', 'orders', 'profile']
// Chat and Browse have their own headers.
const HEADER = ['home', 'orders', 'game-zone']

function useMedia(query: string) {
  const [on, setOn] = useState(() => matchMedia(query).matches)
  useEffect(() => { const m = matchMedia(query), f = () => setOn(m.matches); m.addEventListener('change', f); return () => m.removeEventListener('change', f) }, [query])
  return on
}

function TopBar({ onCart, rail, home }: { onCart: () => void; rail: boolean; home: boolean }) {
  const { me, cart, count } = useStore()
  const [q, setQ] = useState('')
  const who = getGreetingName(me)
  return <header className="topbar">
    <form role="search" onSubmit={e => { e.preventDefault(); searchFor({ q: q.trim() }) }}><Icon name="search" />
      <input type="search" aria-label="Search restaurants and dishes" placeholder="Search restaurants and dishes" value={q} onChange={e => setQ(e.target.value)} />
      <button className="btn">Search</button></form>
    {home && <InstallButton />}
    <span className="where"><Icon name="pin" />{me.city}</span>
    {!rail && <button className="btn cartbtn" onClick={onCart} aria-label={`Cart, ${count} ${count === 1 ? 'item' : 'items'}`}><Icon name="bag" /><span>{count}</span>{count > 0 && <b>{rupees(cart!.subtotal)}</b>}</button>}
    <a className="avatar-link" href="#/profile" aria-label="Your profile">{who ? Array.from(who)[0].toUpperCase() : <Icon name="profile" />}</a>
  </header>
}

export function Shell({ page, view, children }: { page: string; view: string; children: ReactNode }) {
  const { me, logout, cart, count } = useStore()
  const wide = useMedia('(min-width: 1181px)')
  const [open, setOpen] = useState(false)
  useEffect(() => { setOpen(false); scrollTo(0, 0) }, [view, wide])
  const rail = wide && RAIL.includes(page)
  return <div className={`shell ${rail ? '' : 'no-rail'}`}>
    <a className="skip" href="#content" onClick={e => { e.preventDefault(); document.getElementById('content')!.focus() }}>Skip to content</a>
    <div className="side">
      <p className="brand"><Logo /><span>Twiggy Genie</span></p>
      <nav aria-label="Main">{NAV.map(([id, name, short, icon]) => <a key={id} href={`#/${id}`} aria-current={page === id ? 'page' : undefined}><Icon name={icon} /><span className="full">{name}</span><span className="short">{short}</span></a>)}</nav>
      <div className="account"><small title={me.email}>{getGreetingName(me) && <b>{getGreetingName(me)}<br /></b>}{me.email}</small><button className="btn ghost" onClick={logout}><Icon name="out" />Log out</button></div>
    </div>
    <main id="content" tabIndex={-1}>{HEADER.includes(page) && <TopBar onCart={() => setOpen(true)} rail={rail} home={page === 'home'} />}{children}</main>
    {rail ? <aside className="rail" aria-label="Your cart"><CartPanel /></aside> : <>
      {count > 0 && !HEADER.includes(page) && <button className="viewcart btn primary" onClick={() => setOpen(true)}><Icon name="bag" />View cart, {count} {count === 1 ? 'item' : 'items'}<b>{rupees(cart!.subtotal)}</b></button>}
      {open && <Dialog title="Cart" sheet onClose={() => setOpen(false)}><CartPanel onNavigate={() => setOpen(false)} /></Dialog>}</>}
    <FloatingGenie page={page} />
    <OrderDialogs />
    <Toasts />
  </div>
}

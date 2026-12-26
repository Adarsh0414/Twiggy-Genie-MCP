import { readSettings, saveSettings } from '../lib/settings'
import { Genie } from '../components/Genie'
import { Logo } from '../components/icons'
import { FormEvent, ReactNode, useEffect, useRef, useState } from 'react'
import { api } from '../api'
import { useStore } from '../store'
import { Profile as P, cityConflict, dietLabel, label, rupees , getGreetingName } from '../lib/domain'
import { AllergenChoice, BudgetChoice, DietChoice, LocationFields , IdentityFields, Names } from '../components/preferences'
import { Alert , Dialog } from '../components/ui'
import { manifest } from '../components/FoodImage'

function Section({ title, summary, draft, form, check }: {
  title: string; summary: ReactNode; draft: () => Partial<P>
  form: (d: Partial<P>, set: (p: Partial<P>) => void) => ReactNode; check?: (d: Partial<P>) => string
}) {
  const { setMe, refresh, say } = useStore()
  const [d, setD] = useState<Partial<P>>(), [error, setError] = useState(''), [busy, setBusy] = useState(false)
  async function save(e: FormEvent) {
    e.preventDefault()
    const problem = check?.(d!)
    if (problem) return setError(problem)
    setBusy(true)
    try {
      setMe(await api<P>('/api/me/profile', d, 'PATCH'))
      setD(undefined); say(`${title} saved`); await refresh()
    } catch (err: any) { setError(err.message) }
    setBusy(false)
  }
  return <section className="paper setting" aria-label={title}>
    <header><h2>{title}</h2>{!d && <button className="btn" aria-label={`Edit ${title.toLowerCase()}`} onClick={() => { setError(''); setD(draft()) }}>Edit</button>}</header>
    {!d ? summary : <form onSubmit={save}>{form(d, p => { setError(''); setD({ ...d, ...p }) })}<Alert>{error}</Alert>
      <div className="actions"><button type="button" className="btn" onClick={() => setD(undefined)}>Cancel</button><button className="btn primary" disabled={busy}>{busy ? 'Saving…' : <>Save changes</>}</button></div></form>}
  </section>
}

const LIMIT_HELP = 'This limit applies to every order, whether you order through Genie or Browse, until you change or turn it off.'
const LIMIT_MIN = 50, LIMIT_MAX = 100_000  // same bounds as the server, which is what enforces them

// In the draft, null is off and NaN is on with no amount typed yet (nothing is pre-filled).
function OrderLimit() {
  const { me, setMe, refresh, say } = useStore()
  const [busy, setBusy] = useState(false)
  const limit = me.order_limit_amount
  async function turnOff() {
    setBusy(true)
    try {
      setMe(await api<P>('/api/me/profile', { order_limit_amount: null }, 'PATCH'))
      say('Order spending limit turned off'); await refresh()
    } catch (err: any) { say(err.message, true) }
    setBusy(false)
  }
  return <Section title="Order spending limit" draft={() => ({ order_limit_amount: me.order_limit_amount })}
    summary={<><p className="limit-state"><b>{limit == null ? 'No profile order limit' : `Enabled — ${rupees(limit)} per order`}</b></p><p>{LIMIT_HELP}</p>
      {limit != null && <button className="btn" disabled={busy} onClick={turnOff}>{busy ? 'Turning off…' : 'Turn off limit'}</button>}</>}
    check={d => d.order_limit_amount === null || (Number.isInteger(d.order_limit_amount) && d.order_limit_amount! >= LIMIT_MIN && d.order_limit_amount! <= LIMIT_MAX)
      ? '' : `Enter a whole amount from ${rupees(LIMIT_MIN)} to ${rupees(LIMIT_MAX)}.`}
    form={(d, set) => <>
      <label className="toggle"><input type="checkbox" checked={d.order_limit_amount !== null} onChange={e => set({ order_limit_amount: e.target.checked ? NaN : null })} /><span><b>Set a maximum order amount</b><small>{LIMIT_HELP}</small></span></label>
      {d.order_limit_amount !== null && <label>Maximum per order (₹)<input type="number" inputMode="numeric" min={LIMIT_MIN} max={LIMIT_MAX} step={1} required
        value={Number.isNaN(d.order_limit_amount) ? '' : d.order_limit_amount} onChange={e => set({ order_limit_amount: e.target.value === '' ? NaN : Number(e.target.value) })} /></label>}
    </>} />
}

function Credits() {
  const [list, setList] = useState<any[]>([])
  // Only credit what is recorded. Filter a copy: this list is shared with every picture in the app.
  useEffect(() => { manifest().then(all => setList(all.filter((e: any) => e.author))) }, [])
  if (!list.length) return null
  return <section className="paper credits"><h2>Image credits</h2>
    <p>Food and mascot images were generated with Google Gemini. They are representative, not pictures of any restaurant’s own food.</p></section>
}

function DeleteAccount() {
  const [open, setOpen] = useState(false), [password, setPassword] = useState('')
  const [error, setError] = useState(''), [busy, setBusy] = useState(false)
  const close = () => { setOpen(false); setPassword(''); setError('') }
  async function remove(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    try {
      await api('/api/me', { password }, 'DELETE')
      sessionStorage.clear(); location.hash = ''; location.reload()
    } catch (err: any) { setError(err.message); setBusy(false) }
  }
  return <section className="paper setting danger-zone" aria-label="Delete account">
    <header><h2>Delete account</h2><button className="btn danger" onClick={() => setOpen(true)}>Delete account</button></header>
    <p>Permanently removes your profile, cart, order history and chats.</p>
    {open && <Dialog title="Delete your account?" onClose={close}><form onSubmit={remove}>
      <p>This can’t be undone. Active orders are removed too. Enter your password to confirm.</p>
      <label>Password<input type="password" required autoComplete="current-password" value={password} onChange={e => { setPassword(e.target.value); setError('') }} /></label>
      <Alert>{error}</Alert>
      <div className="actions"><button type="button" className="btn" onClick={close}>Keep my account</button><button className="btn danger" disabled={busy}>{busy ? 'Deleting…' : <>Delete permanently</>}</button></div>
    </form></Dialog>}
  </section>
}

function Motion() {
  const [calm, setCalm] = useState(() => readSettings().calm)
  return <section className="paper setting" aria-label="Display">
    <h2>Display</h2>
    <label className="toggle"><input type="checkbox" checked={calm} onChange={e => { saveSettings({ calm: e.target.checked }); setCalm(e.target.checked) }} /><span><b>Reduce motion</b><small>Stops the floating, vapour and sparkle effects.</small></span></label>
    <small>Saved on this device only. Your device’s own reduced-motion setting is always followed.</small>
  </section>
}

export function Profile() {
  const { me, logout } = useStore()
  const asked = useRef('')
  return <div className="page profile">
    <header className="profile-hero">
      <div>
        <span className="initials" aria-hidden="true">{Array.from(getGreetingName(me) ?? '').slice(0, 1).join('').toUpperCase() || <Logo />}</span>
        <h1>Profile</h1>
        <p className="hello">{getGreetingName(me) ? `Your table, your taste, ${getGreetingName(me)}` : 'Your table, your taste'}</p>
        <p>Make Twiggy Genie feel a little more like you.</p>
        <button className="btn" onClick={() => document.querySelector<HTMLButtonElement>('[aria-label="Edit a little about you"]')?.click()}>Edit profile</button>
      </div>
      <Genie size={170} />
    </header>
    <div className="profile-grid">
    <Section title="A little about you" draft={() => ({ display_name: me.display_name, nickname: me.nickname ?? '', greeting_name_preference: me.greeting_name_preference })}
      summary={<><dl className="facts"><div><dt>Name</dt><dd>{me.display_name || 'Not added yet'}</dd></div><div><dt>Nickname</dt><dd>{me.nickname || 'None'}</dd></div><div><dt>Genie calls you</dt><dd>{getGreetingName(me) ?? 'No name yet'}</dd></div><div><dt>Account email</dt><dd>{me.email}</dd></div></dl><p className="preview">{getGreetingName(me) ? `Hi ${getGreetingName(me)}! ` : ''}What are you craving today?</p></>}
      check={d => d.display_name?.trim() ? '' : 'Enter a name to save.'}
      form={(d, set) => <IdentityFields value={d as Names} onChange={set} />} />
    <Section title="Delivery" draft={() => ({ city: me.city, address_line: me.address_line })}
      summary={<><dl className="facts"><div><dt>City</dt><dd>{me.city}</dd></div><div><dt>Address</dt><dd>{me.address_line}</dd></div></dl><small>We deliver in the six listed cities.</small><Alert>{cityConflict(me.address_line, me.city)}</Alert></>}
      check={d => {
        const key = `${d.city}|${d.address_line}`
        if (!cityConflict(d.address_line!, d.city!) || asked.current === key) return ''
        asked.current = key  // an address may name a landmark, so ask once, then respect the choice
        return `Please check: the address mentions another place. Press Save again to keep ${d.city}.`
      }}
      form={(d, set) => <LocationFields city={d.city!} address={d.address_line!} onCity={city => set({ city })} onAddress={address_line => set({ address_line })} />} />
    <Section title="Food preferences" draft={() => ({ diet: me.diet, allergens: me.allergens })}
      summary={<dl className="facts"><div><dt>Diet</dt><dd>{dietLabel(me.diet)}</dd></div><div><dt>Allergens</dt><dd>{me.allergens.length ? me.allergens.map(a => <span key={a} className="badge">{label(a)}</span>) : 'None saved'}</dd></div></dl>}
      form={(d, set) => <><DietChoice value={d.diet!} onChange={diet => set({ diet })} /><AllergenChoice value={d.allergens!} onChange={allergens => set({ allergens })} /></>} />
    <Section title="Preferred meal budget" draft={() => ({ default_budget: me.default_budget })}
      summary={<dl className="facts"><div><dt>Preferred amount</dt><dd>{rupees(me.default_budget)}</dd></div><div><dt>How it is used</dt><dd>For personalised recommendations only. It is not an order limit and never blocks a higher total.</dd></div></dl>}
      form={(d, set) => <BudgetChoice value={String(d.default_budget ?? '')} onChange={v => set({ default_budget: v === '' ? undefined : Number(v) })} />} />
    <OrderLimit />
    </div>
    <Motion />
    <DeleteAccount />
    <Credits />
    <button className="btn mobile-only" onClick={logout}>Log out</button>
  </div>
}

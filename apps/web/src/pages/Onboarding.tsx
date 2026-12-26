import { FormEvent, useState } from 'react'
import { api } from '../api'
import { Profile, cityConflict } from '../lib/domain'
import { AllergenChoice, BudgetChoice, DietChoice, IdentityFields, LocationFields, Names } from '../components/preferences'
import { Alert } from '../components/ui'
import { Logo } from '../components/icons'

const STEPS = ['You', 'Delivery', 'Food', 'Allergens', 'Budget']
const TITLES = ['A little about you', 'Where should we deliver?', 'How do you eat?', 'Anything to avoid?', 'What do you usually spend?']
const KEY = 'onboarding-step'
const saved = () => { try { return Number(localStorage.getItem(KEY)) || 0 } catch { return 0 } }
const remember = (n: number) => { try { localStorage.setItem(KEY, String(n)) } catch { /* private window */ } }

export function Onboarding({ me, onDone, onLogout }: { me: Profile; onDone: (p: Profile) => void; onLogout: () => void }) {
  // Each step is saved on the server, so an unfinished profile resumes where it stopped.
  const [step, setStep] = useState(!me.display_name ? 0 : me.address_line ? Math.min(Math.max(saved(), 2), 4) : 1)
  const [names, setNames] = useState<Names>({ display_name: me.display_name, nickname: me.nickname ?? '', greeting_name_preference: me.greeting_name_preference })
  const [city, setCity] = useState(me.address_line ? me.city : ''), [address, setAddress] = useState(me.address_line)
  const [diet, setDiet] = useState(me.address_line ? me.diet : ''), [allergens, setAllergens] = useState(me.allergens)
  const [budget, setBudget] = useState(String(me.default_budget))
  const [error, setError] = useState(''), [busy, setBusy] = useState(false)
  const go = (n: number) => { setError(''); remember(n); setStep(n) }

  async function next(e: FormEvent) {
    e.preventDefault()
    if (step === 0 && !names.display_name.trim()) return setError('Enter a name to continue.')
    if (step === 1 && cityConflict(address, city)) return setError('Make the address and city match to continue.')
    if (step === 2 && !diet) return setError('Choose how you eat to continue.')
    const patch = [names, { city, address_line: address.trim() }, { diet }, { allergens }, { default_budget: Number(budget), onboarded: true }][step]
    setBusy(true)
    try {
      const p = await api<Profile>('/api/me/profile', patch, 'PATCH')
      if (step === 4) { remember(0); onDone(p) } else go(step + 1)
    } catch (err: any) { setError(err.message) }
    setBusy(false)
  }

  return <div className="onboarding">
    <header><p className="brand"><Logo />Twiggy Genie</p><button className="btn ghost" onClick={onLogout}>Log out</button></header>
    <main>
      <ol className="steps" aria-label="Progress">{STEPS.map((s, i) => <li key={s} aria-current={i === step ? 'step' : undefined} className={i < step ? 'done' : ''}><span />{s}</li>)}</ol>
      <form className="paper" onSubmit={next}>
        <img className="auth-mascot" src={`/images/mascot/genie-chef-${step === 4 ? 'celebrate' : 'idle'}.webp`} alt="" width={96} height={96} />
        <h1>{TITLES[step]}</h1>
        {step === 0 && <IdentityFields value={names} onChange={v => setNames({ ...names, ...v })} />}
        {step === 1 && <LocationFields city={city} address={address} onCity={setCity} onAddress={setAddress} />}
        {step === 2 && <DietChoice value={diet} onChange={setDiet} />}
        {step === 3 && <><p>Pick any that apply. None is selected until you choose one. Checks use each dish’s listed allergens, so cross-contamination can’t be ruled out.</p><AllergenChoice value={allergens} onChange={setAllergens} /></>}
        {step === 4 && <BudgetChoice value={budget} onChange={setBudget} />}
        <Alert>{error}</Alert>
        <div className="actions">{step > 0 ? <button type="button" className="btn" onClick={() => go(step - 1)}>Back</button> : <span />}
          <button className="btn primary" disabled={busy}>{step === 4 ? 'Finish and meet Genie' : 'Continue'}</button></div>
      </form>
    </main>
  </div>
}

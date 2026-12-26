import { FormEvent, useState } from 'react'
import { api } from '../api'
import { Alert, Field, Password } from '../components/ui'
import { Logo } from '../components/icons'
import { FoodImage } from '../components/FoodImage'

export function Auth({ mode, onDone }: { mode: 'login' | 'signup'; onDone: () => void }) {
  const signup = mode === 'signup'
  const [email, setEmail] = useState(''), [password, setPassword] = useState(''), [confirm, setConfirm] = useState('')
  const [error, setError] = useState(''), [busy, setBusy] = useState(false)
  async function submit(e: FormEvent) {
    e.preventDefault()
    if (signup && password !== confirm) return setError('The two passwords don’t match.')
    setError(''); setBusy(true)
    try {
      const r = await api(signup ? '/api/auth/signup' : '/api/auth/login', { email, password })
      sessionStorage.clear()
      sessionStorage.setItem('t', r.token)
      onDone()
    } catch (err: any) { setError(err.message); setBusy(false) }
  }
  return <div className="auth">
    <section className={`auth-art ${signup ? '' : 'feast-art'}`}>
      {!signup && <img className="genie-backdrop" src="/images/mascot/genie-chef-wave.webp" alt="" />}
      <p className="brand"><Logo />Twiggy Genie</p>
      {signup ? <div className="table-setting" aria-hidden="true">
        <FoodImage name="Masala Dosa" eager /><FoodImage name="Veg Dum Biryani" eager /><FoodImage name="Gulab Jamun" eager /></div>
        // Local photographs; FoodImage draws a plate if one is missing or fails to load.
        : <div className="feast">
          {['Masala Dosa', 'Hyderabadi Chicken Biryani', 'Gulab Jamun'].map(name => <div key={name} className="frame"><FoodImage name={name} eager /></div>)}</div>}
      <div className="auth-words"><p className="headline">{signup ? 'Your table is almost ready.' : 'Tell us what you’re hungry for.'}</p>{signup && <p>Set your tastes once. Genie keeps to them.</p>}</div>
    </section>
    <main className={`auth-form ${signup ? '' : 'plain'}`}>
      <form className="auth-card" onSubmit={submit} noValidate={false}>
        {signup && <img className="auth-mascot" src="/images/mascot/genie-chef-wave.webp" alt="" width={104} height={104} />}
        <h1>{signup ? 'Create your account' : 'Welcome back'}</h1>
        {signup && <><p className="auth-sub">Just an email and a password to begin.</p>
        <span className="ornament" aria-hidden="true"><i /></span></>}
        <Field label="Email">{id => <input id={id} type="email" autoComplete="email" required value={email} onChange={e => setEmail(e.target.value)} />}</Field>
        <Password label="Password" required minLength={8} maxLength={128} autoComplete={signup ? 'new-password' : 'current-password'} hint={signup ? 'At least 8 characters.' : undefined} value={password} onChange={e => setPassword(e.target.value)} />
        {signup && <Password label="Confirm password" required minLength={8} maxLength={128} autoComplete="new-password" value={confirm} onChange={e => setConfirm(e.target.value)} />}
        <Alert>{error}</Alert>
        <button className="btn primary wide" disabled={busy}>{signup ? 'Create account' : 'Sign in'}</button>
        <p className="swap">{signup ? <>Already have an account? <a href="#/login">Sign in</a></> : <>New here? <a href="#/signup">Create an account</a></>}</p>
      </form>
    </main>
  </div>
}

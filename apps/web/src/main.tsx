import { LampWakeLoader } from './components/loaders'
import { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import '@fontsource/fraunces/500.css'
import '@fontsource/inter/400.css'
import '@fontsource/inter/500.css'
import '@fontsource/inter/600.css'
import './styles/tokens.css'
import './styles/base.css'
import './styles/entry.css'
import { api, token } from './api'
import { Profile } from './lib/domain'
import { Auth } from './pages/Auth'
import { Onboarding } from './pages/Onboarding'
import { Alert, Loading } from './components/ui'
import './styles/app.css'
import './styles/food.css'
import './styles/backgrounds.css'
import './styles/chat.css'
import { Store } from './store'
import { App } from './App'
import { applySettings } from './lib/settings'
import './styles/home.css'
import './styles/pwa.css'
import { registerServiceWorker } from './lib/pwa'
import { PwaStatus } from './components/PwaStatus'

// Lets backgrounds.css target one page.
const markPage = () => { document.body.dataset.page = location.hash.split('/')[1] || 'login' }
addEventListener('hashchange', markPage)
markPage()
applySettings()
if (import.meta.env.PROD) registerServiceWorker()

function Root() {
  const [hash, setHash] = useState(location.hash)
  const [session, setSession] = useState(token())
  const [me, setMe] = useState<Profile>(), [error, setError] = useState('')
  useEffect(() => { const f = () => setHash(location.hash); addEventListener('hashchange', f); return () => removeEventListener('hashchange', f) }, [])
  const load = () => { setError(''); api<Profile>('/api/me').then(setMe).catch(e => setError(e.message)) }
  useEffect(() => { if (session) load() }, [session])
  const logout = async () => {
    await api('/api/auth/logout', undefined, 'POST').catch(() => { })
    sessionStorage.clear(); location.hash = '#/login'; location.reload()
  }
  if (!session) return <Auth key={hash} mode={hash === '#/signup' ? 'signup' : 'login'} onDone={() => { location.hash = '#/home'; setSession(token()) }} />
  if (!me) return error ? <div className="emptystate"><Alert>{error}</Alert><button className="btn" onClick={load}>Try again</button></div> : <LampWakeLoader />
  if (!me.onboarded) return <Onboarding me={me} onLogout={logout} onDone={p => { location.hash = '#/home'; setMe(p) }} />
  return <Store me={me} setMe={setMe} logout={logout}><App hash={hash} /></Store>
}

createRoot(document.getElementById('root')!).render(<><PwaStatus /><Root /></>)

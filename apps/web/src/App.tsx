import { useStore } from './store'
import { Shell } from './components/Shell'
import { Orders } from './pages/Orders'
import { Profile } from './pages/Profile'
import { Chat } from './pages/Chat'
import { Browse } from './pages/Browse'
import { Home } from './pages/Home'
import { GameZone } from './pages/GameZone'

export function App({ hash }: { hash: string }) {
  const [, raw, id] = hash.split('/')
  const page = ['home', 'chat', 'browse', 'orders', 'game-zone', 'profile'].includes(raw) ? raw : 'home'
  const { me } = useStore()
  return <Shell page={page} view={page + (id ?? '')}>
    {page === 'home' && <Home />}
    {page === 'chat' && <Chat />}
    {page === 'game-zone' && <GameZone />}
    {page === 'browse' && <Browse key={me.city + me.diet + me.allergens} id={id} />}
    {page === 'orders' && <Orders />}
    {page === 'profile' && <Profile />}
  </Shell>
}

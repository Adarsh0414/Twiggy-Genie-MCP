import { useSyncExternalStore } from 'react'

type PromptEvent = Event & { prompt: () => Promise<unknown>; userChoice: Promise<{ outcome: string }> }
type State = { prompt: PromptEvent | null; installed: boolean; update: ServiceWorker | null; online: boolean }

const standalone = () => matchMedia('(display-mode: standalone)').matches || (navigator as { standalone?: boolean }).standalone === true
let state: State = { prompt: null, installed: standalone(), update: null, online: navigator.onLine }
const listeners = new Set<() => void>()
const set = (change: Partial<State>) => { state = { ...state, ...change }; listeners.forEach(f => f()) }
export const usePwa = () => useSyncExternalStore(f => { listeners.add(f); return () => { listeners.delete(f) } }, () => state)

// Registered on import: beforeinstallprompt can fire before anyone has signed in.
addEventListener('beforeinstallprompt', e => { e.preventDefault(); set({ prompt: e as PromptEvent, installed: false }) })
addEventListener('appinstalled', () => set({ installed: true, prompt: null }))
addEventListener('online', () => set({ online: true }))
addEventListener('offline', () => set({ online: false }))

/** Must be called from a click. A saved prompt can be used only once. */
export async function install() {
  const p = state.prompt
  if (!p) return
  set({ prompt: null })
  await p.prompt()
  await p.userChoice
}

let refreshing = false
export function applyUpdate() { refreshing = true; state.update?.postMessage('SKIP_WAITING') }

export function registerServiceWorker() {
  if (!('serviceWorker' in navigator)) return
  navigator.serviceWorker.addEventListener('controllerchange', () => { if (refreshing) location.reload() })
  addEventListener('load', () => navigator.serviceWorker.register('/sw.js').then(reg => {
    const offer = (w: ServiceWorker | null) => { if (w && navigator.serviceWorker.controller) set({ update: w }) }
    offer(reg.waiting)
    reg.addEventListener('updatefound', () => {
      const w = reg.installing
      w?.addEventListener('statechange', () => { if (w.state === 'installed') offer(w) })
    })
    setInterval(() => reg.update().catch(() => { }), 60 * 60 * 1000)
  }).catch(() => { }))
}

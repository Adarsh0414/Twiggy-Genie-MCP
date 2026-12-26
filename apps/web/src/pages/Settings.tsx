import { useState } from 'react'
import { readSettings, saveSettings } from '../lib/settings'

export function Settings() {
  const [s, setS] = useState(readSettings)
  const set = (p: Partial<typeof s>) => { const next = { ...s, ...p }; saveSettings(next); setS(next) }
  return <div className="page narrow">
    <h1>Settings</h1>
    <section className="paper setting">
      <h2>Display</h2>
      <label className="toggle"><input type="checkbox" checked={s.calm} onChange={e => set({ calm: e.target.checked })} /><span><b>Reduce motion</b><small>Stops the floating, vapour and sparkle effects.</small></span></label>
      <small>Saved on this device only. Your device’s own reduced-motion setting is always followed.</small>
    </section>
    <section className="paper setting"><h2>Account and food preferences</h2><p>Name, address, diet, allergens, budget and account deletion are on your <a href="#/profile">profile</a>.</p></section>
  </div>
}

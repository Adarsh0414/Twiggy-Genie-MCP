/** Display preferences for this device only. */
export type Settings = { calm: boolean }
const KEY = 'display-settings'
export function readSettings(): Settings {
  try { return { calm: false, ...JSON.parse(localStorage.getItem(KEY) ?? '{}') } } catch { return { calm: false } }
}
export function applySettings(s: Settings = readSettings()) {
  document.documentElement.classList.toggle('calm', s.calm)
}
export function saveSettings(s: Settings) {
  try { localStorage.setItem(KEY, JSON.stringify(s)) } catch { /* private window: applies until reload */ }
  applySettings(s)
}

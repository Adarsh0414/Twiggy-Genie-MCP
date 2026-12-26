/** Cosmetic Food Quest progress, kept on this device and separated per account. Never redeemable. */
export type Quest = { xp: number; detective: number; spins: number; spunOn: string; best?: Record<string, number> }
const EMPTY: Quest = { xp: 0, detective: 0, spins: 0, spunOn: '' }
const key = (email: string) => { let h = 5381; for (const c of email) h = (h * 33 + c.charCodeAt(0)) >>> 0; return `quest-${h.toString(36)}` }
export function readQuest(email: string): Quest {
  try { return { ...EMPTY, ...JSON.parse(localStorage.getItem(key(email)) ?? '{}') } } catch { return { ...EMPTY } }
}
export function saveQuest(email: string, q: Quest) { try { localStorage.setItem(key(email), JSON.stringify(q)) } catch { /* private window */ } }
export const LEVEL = 50
export const level = (xp: number) => Math.floor(xp / LEVEL) + 1
export const BADGES: [string, string, (q: Quest) => boolean][] = [
  ['First spin', 'Spin the craving wheel once', q => q.spins > 0],
  ['Detective', 'Finish a cuisine detective round', q => q.detective > 0],
  ['Regular', 'Reach level 3', q => level(q.xp) >= 3],
]

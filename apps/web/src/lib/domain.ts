/** Values the backend supports, and small formatting helpers. */
export const CITIES = ['Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Chennai', 'Pune']
export const DIETS = [
  { value: 'veg', label: 'Vegetarian', note: 'No meat, fish or egg' },
  { value: 'jain', label: 'Jain', note: 'Only dishes marked Jain friendly' },
  { value: 'eggetarian', label: 'Eggetarian', note: 'Vegetarian food and egg' },
  { value: 'nonveg', label: 'Non-vegetarian', note: 'Everything' },
]
export const ALLERGENS = ['dairy', 'egg', 'gluten', 'peanut', 'shellfish', 'soy', 'tree_nut']
export const BUDGETS = [300, 500, 800, 1200]
export const label = (s: string) => { const t = s.replace(/_/g, ' '); return t.charAt(0).toUpperCase() + t.slice(1) }
export const dietLabel = (v: string) => DIETS.find(d => d.value === v)?.label ?? v
export const rupees = (n: number) => '₹' + n.toLocaleString('en-IN')
export const time = (iso: string) => new Date(/[zZ]|[+-]\d\d:\d\d$/.test(iso) ? iso : iso + 'Z')
  .toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit', timeZone: 'Asia/Kolkata' })

export type Profile = {
  email: string; display_name: string; nickname: string | null; greeting_name_preference: 'display_name' | 'nickname'; address_line: string; city: string; diet: string
  allergens: string[]; default_budget: number; onboarded: boolean; order_limit_amount: number | null
}

// Cities people commonly type that are spelled differently or not served.
const ALIASES: Record<string, string> = { bangalore: 'Bengaluru', bombay: 'Mumbai', 'new delhi': 'Delhi', madras: 'Chennai' }
const UNSERVED = ['bhopal', 'indore', 'patna', 'kolkata', 'ahmedabad', 'jaipur', 'lucknow', 'bhabua', 'nagpur', 'surat', 'noida', 'gurugram', 'gurgaon', 'kochi', 'chandigarh']
/** A warning when the typed address names a different city from the one selected. */
export function cityConflict(address: string, city: string) {
  const text = address.toLowerCase()
  const has = (w: string) => new RegExp(`\\b${w}\\b`).test(text)
  if (!city || has(city.toLowerCase()) || Object.entries(ALIASES).some(([a, c]) => c === city && has(a))) return ''
  const other = CITIES.find(c => c !== city && has(c.toLowerCase())) ?? Object.entries(ALIASES).find(([a, c]) => c !== city && has(a))?.[1] ?? UNSERVED.find(has)
  return other ? `Your address mentions ${label(other)}, but the delivery city is ${city}. We deliver only in ${CITIES.join(', ')}.` : ''
}

/** The one place that decides what to call the user. null means use neutral words, never the email. */
export const getGreetingName = (p: { display_name: string; nickname: string | null; greeting_name_preference: string }) =>
  (p.greeting_name_preference === 'nickname' && p.nickname) || p.display_name || null

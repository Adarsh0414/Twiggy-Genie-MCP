import { ALLERGENS, BUDGETS, CITIES, DIETS, cityConflict, label, rupees } from '../lib/domain'
import { Field } from './ui'

export function LocationFields({ city, address, onCity, onAddress }: { city: string; address: string; onCity: (v: string) => void; onAddress: (v: string) => void }) {
  const warn = cityConflict(address, city)
  return <>
    <Field label="City" hint={`We currently deliver in ${CITIES.join(', ')}.`}>{(id, d) =>
      <select id={id} aria-describedby={d} value={city} onChange={e => onCity(e.target.value)} required>
        <option value="" disabled>Choose your city</option>{CITIES.map(c => <option key={c}>{c}</option>)}</select>}</Field>
    <Field label="Delivery address">{id => <textarea id={id} rows={3} minLength={5} maxLength={300} required value={address} onChange={e => onAddress(e.target.value)} placeholder="Flat, building, street, area" />}</Field>
    {warn && <p role="alert" className="alert">{warn}</p>}
  </>
}

export function DietChoice({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  return <fieldset className="tiles"><legend>Diet</legend>{DIETS.map(d => <label key={d.value} className="tile">
    <input type="radio" name="diet" value={d.value} checked={value === d.value} onChange={() => onChange(d.value)} />
    <span><b>{d.label}</b><small>{d.note}</small></span></label>)}</fieldset>
}

export function AllergenChoice({ value, onChange }: { value: string[]; onChange: (v: string[]) => void }) {
  return <fieldset className="chips"><legend>Allergens to avoid</legend><label className="chip">
    <input type="checkbox" checked={!value.length} onChange={() => onChange([])} />
    <span>None</span></label>{ALLERGENS.map(a => <label key={a} className="chip">
    <input type="checkbox" checked={value.includes(a)} onChange={e => onChange(e.target.checked ? [...value, a] : value.filter(x => x !== a))} />
    <span>{label(a)}</span></label>)}</fieldset>
}

export function BudgetChoice({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  return <>
    <fieldset className="chips"><legend>Preferred meal budget</legend>{BUDGETS.map(b => <label key={b} className="chip">
      <input type="radio" name="preset" checked={Number(value) === b} onChange={() => onChange(String(b))} /><span>{rupees(b)}</span></label>)}</fieldset>
    <Field label="Or enter an amount (₹)" hint="Used to suggest suitable dishes. It is not a limit: an order can cost more.">{(id, d) =>
      <input id={id} aria-describedby={d} type="number" inputMode="numeric" min={0} max={100000} step={1} required value={value} onChange={e => onChange(e.target.value)} />}</Field>
  </>
}

export type Names = { display_name: string; nickname: string; greeting_name_preference: 'display_name' | 'nickname' }

export function IdentityFields({ value, onChange }: { value: Names; onChange: (v: Partial<Names>) => void }) {
  return <>
    <label>What should we call you?<input required maxLength={40} autoComplete="nickname" placeholder="Enter your preferred name" value={value.display_name} onChange={e => onChange({ display_name: e.target.value })} /></label>
    <label>Your nickname (optional)<input maxLength={24} placeholder="What do your friends call you?" value={value.nickname} onChange={e => onChange({ nickname: e.target.value })} /></label>
    {value.nickname.trim() && <label>How should Genie greet you?<select value={value.greeting_name_preference} onChange={e => onChange({ greeting_name_preference: e.target.value as Names['greeting_name_preference'] })}>
      <option value="display_name">Use my name</option><option value="nickname">Use my nickname</option></select></label>}
    <small>You can change this anytime in your profile.</small>
  </>
}

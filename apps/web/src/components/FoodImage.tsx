import { useEffect, useState } from 'react'

/** Local photographs listed in public/images/manifest.json; a drawn ceramic plate otherwise. */
type Entry = { key: string; path: string }
let cache: Promise<Entry[]> | undefined
export const manifest = (): Promise<Entry[]> => cache ??= fetch('/images/manifest.json').then(r => r.ok ? r.json() : { images: [] })
  .then(m => m.images ?? []).catch(() => [])

export const slug = (name: string) => name.replace(/\s*\((Combo|Large|Regular|Special)\)\s*$/i, '')
  .toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '')

const GLYPHS: [RegExp, string][] = [
  [/dosa|roll|paratha/, 'M8 42C16 27 36 17 56 21c-2 9-8 17-17 22-11 5-23 4-31-1zM15 40c9-10 22-16 36-17'],
  [/idli|vada|jamun|rasmalai/, 'M22 26a8 8 0 1 0 .1 0M42 26a8 8 0 1 0 .1 0M32 42a8 8 0 1 0 .1 0'],
  [/noodle|chinese/, 'M14 32h36c0 12-8 18-18 18S14 44 14 32zM20 30c2-8 6 0 8-8s6 0 8-8M30 30c2-8 6 0 8-8M38 8L26 30M46 12L32 30'],
  [/biryani|rice|khichdi|upma|thali/, 'M12 34h40c0 10-9 17-20 17S12 44 12 34zM16 34c4-14 28-14 32 0M26 27l3-2M36 25l3 2M31 30l2-2'],
  [/fish|prawn|crab|seafood/, 'M10 32c10-14 26-14 36 0-10 14-26 14-36 0zM46 32l10-9v18zM20 29v.1'],
  [/brownie|custard|chikki|dessert/, 'M16 34h32l-6 18H22zM20 34c0-16 24-16 24 0M32 22v-6M27 40v6M37 40v6'],
  [/salad|sprout|healthy/, 'M32 50C14 44 12 24 18 14c18 2 30 16 14 36zM22 20l12 28'],
  [/puri|chaat|bhaji|pav|chole|dabeli|street/, 'M14 36c0-24 36-24 36 0zM12 42h40M22 28v.1M32 24v.1M42 29v.1'],
]
const BOWL = 'M12 32h40c0 12-9 19-20 19S12 44 12 32zM24 24c-4-6 4-6 0-12M36 24c-4-6 4-6 0-12'

export function FoodImage({ name, cuisine, className = '', eager }: { name: string; cuisine?: string; className?: string; eager?: boolean }) {
  const [src, setSrc] = useState<string>()
  const [failed, setFailed] = useState(false)
  useEffect(() => {
    let live = true
    setFailed(false)
    manifest().then(list => {
      const hit = list.find(e => e.key === slug(name)) ?? (cuisine ? list.find(e => e.key === slug(cuisine)) : undefined)
      if (live) setSrc(hit?.path)
    })
    return () => { live = false }
  }, [name, cuisine])
  if (src && !failed) return <span className={`food ${className}`}><img src={src} alt={`Representative photo: ${name}`} loading={eager ? 'eager' : 'lazy'} onError={() => setFailed(true)} /></span>
  const key = `${slug(name)} ${slug(cuisine ?? '')}`
  const glyph = GLYPHS.find(([re]) => re.test(slug(name)))?.[1] ?? GLYPHS.find(([re]) => re.test(key))?.[1] ?? BOWL
  return <span className={`food plate ${className}`} aria-hidden="true">
    <svg viewBox="0 0 64 64" fill="none" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" strokeLinejoin="round"><path d={glyph} /></svg></span>
}

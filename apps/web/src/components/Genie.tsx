import { useState } from 'react'

export type Mood = 'idle' | 'thinking' | 'explain' | 'success' | 'empty'
const MOUTH: Record<Mood, string> = { idle: 'M26 40q6 5 12 0', thinking: 'M28 42h8', explain: 'M27 39q5 9 10 0z', success: 'M24 38q8 11 16 0', empty: 'M26 43q6-5 12 0' }

const POSE: Record<Mood, string> = { idle: 'idle', thinking: 'thinking', explain: 'wave', success: 'celebrate', empty: 'thinking' }

/** Decorative mascot, hidden from screen readers. The drawn one below is used if the image fails to load. */
export function Genie({ mood = 'idle', size = 40 }: { mood?: Mood; size?: number }) {
  const [failed, setFailed] = useState('')
  const src = `/images/mascot/genie-chef-${size > 40 && mood === 'idle' ? 'wave' : POSE[mood]}.webp`
  if (failed !== src) return <img className={`genie-mascot ${mood}`} src={src} width={size} height={size} alt="" onError={() => setFailed(src)} />
  return <svg className={`genie-mascot ${mood}`} width={size} height={size} viewBox="0 0 64 64" aria-hidden="true">
    <path d="M22 48q2 10 16 9-8 6-17 1t1-10z" fill="#3f7d6e" />
    <circle cx="32" cy="34" r="17" fill="#5b9a86" />
    <path d="M19 19q-6-12 7-11 6-9 13 0 13-1 6 11v4H19z" fill="#fffdf6" stroke="#c9bfa5" />
    <path d="M18 46q14 8 28 0l-4 7q-10 4-20 0z" fill="#d98b1f" />
    <circle cx="26" cy="32" r="2.5" fill="#1f2a24" /><circle cx="38" cy="32" r="2.5" fill="#1f2a24" />
    <path d={MOUTH[mood]} fill="none" stroke="#1f2a24" strokeWidth="2" strokeLinecap="round" />
  </svg>
}

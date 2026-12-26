import { useEffect, useRef, useState } from 'react'
import { useStore } from '../store'

const composer = () => document.querySelector<HTMLTextAreaElement>('.composer textarea')

/** A shortcut to the Chat page, not a second chat. */
export function FloatingGenie({ page }: { page: string }) {
  const { me } = useStore()
  const [shown, setShown] = useState(false)
  const timer = useRef<number>()
  const wantsFocus = useRef(false)
  const keep = () => clearTimeout(timer.current)
  const show = () => { keep(); setShown(true) }
  const hide = () => { keep(); setShown(false) }
  const hideSoon = () => { keep(); timer.current = window.setTimeout(() => setShown(false), 3000) }
  // Changing page never carries the greeting along.
  useEffect(() => {
    hide()
    if (page === 'chat' && wantsFocus.current) composer()?.focus()
    wantsFocus.current = false
    return keep
  }, [page])
  const open = () => {
    hide()
    if (page === 'chat') { composer()?.focus(); composer()?.scrollIntoView({ block: 'nearest' }) }
    else { wantsFocus.current = true; location.hash = '#/chat' }
  }
  const name = (me.nickname || me.display_name || '').trim()
  return <div className="genie-fab" onPointerEnter={e => { if (e.pointerType === 'mouse') show() }}
    onPointerLeave={e => { if (e.pointerType === 'mouse') hideSoon() }}>
    <p id="genie-greeting" className={shown ? 'shown' : ''} role="tooltip">{`Hey${name ? ` ${name}` : ''}! What's the craving today? 😋`}</p>
    <button type="button" aria-label="Genie shortcut" aria-describedby="genie-greeting" onClick={open}
      onFocus={e => { if (e.currentTarget.matches(':focus-visible')) show() }} onBlur={hideSoon}
      onKeyDown={e => { if (e.key === 'Escape') hide() }}>
      <img src="/images/mascot/genie-chef-idle.webp" alt="" />
    </button>
  </div>
}

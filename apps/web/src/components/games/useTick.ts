import { useEffect, useRef } from 'react'

/** Runs tick on an interval while running; pauses when the tab is hidden. */
export function useTick(running: boolean, ms: number, tick: () => void, pause: () => void) {
  const fn = useRef(tick); fn.current = tick
  useEffect(() => {
    if (!running) return
    const t = setInterval(() => fn.current(), ms)
    const hide = () => { if (document.hidden) pause() }
    document.addEventListener('visibilitychange', hide)
    return () => { clearInterval(t); document.removeEventListener('visibilitychange', hide) }
  }, [running, ms])
}

import { InputHTMLAttributes, ReactNode, useEffect, useId, useRef, useState } from 'react'
import { Icon } from './icons'
import { useStore } from '../store'

/** A modal dialog covers the page, so each dialog shows its own copy of the current message. */
export function Toasts() {
  const { toast } = useStore()
  return <div className="toasts" role="status" aria-live="polite">{toast && <p key={toast.n} className={toast.bad ? 'bad' : ''}>{toast.text}</p>}</div>
}

export function Field({ label, hint, children }: { label: string; hint?: string; children: (id: string, described?: string) => ReactNode }) {
  const id = useId()
  return <div className="field"><label htmlFor={id}>{label}</label>{children(id, hint ? id + 'h' : undefined)}{hint && <small id={id + 'h'}>{hint}</small>}</div>
}

export function Password({ label, hint, ...props }: { label: string; hint?: string } & InputHTMLAttributes<HTMLInputElement>) {
  const [shown, setShown] = useState(false)
  return <Field label={label} hint={hint}>{(id, d) => <div className="affix">
    <input id={id} aria-describedby={d} type={shown ? 'text' : 'password'} {...props} />
    <button type="button" className="icon" aria-pressed={shown} aria-label={`Show ${label.toLowerCase()}`} onClick={() => setShown(!shown)}><Icon name={shown ? 'eyeoff' : 'eye'} /></button></div>}</Field>
}

export const Alert = ({ children }: { children: ReactNode }) => children ? <p role="alert" className="alert">{children}</p> : null
export const Loading = ({ what }: { what: string }) => <div className="loading" role="status"><span className="spinner" />Loading {what}…</div>
export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return <div className="emptystate"><span className="ring" /><h2>{title}</h2>{children}</div>
}

/** Native dialog: focus is trapped, Escape closes. */
export function Dialog({ title, onClose, children, sheet }: { title: string; onClose: () => void; children: ReactNode; sheet?: boolean }) {
  const ref = useRef<HTMLDialogElement>(null)
  const id = useId()
  const [opener] = useState(() => document.activeElement as HTMLElement | null)
  useEffect(() => {
    const d = ref.current!
    if (!d.open) d.showModal()
    return () => {
      d.close()
      // The dialog leaves the page with its focus, so hand focus back to where the user was.
      setTimeout(() => {
        if (document.activeElement && document.activeElement !== document.body) return
        const back = opener?.isConnected && opener !== document.body ? opener : document.querySelector<HTMLElement>('.viewcart') ?? document.getElementById('content')
        back?.focus({ preventScroll: true })
        // A disabled or hidden control refuses focus; the main content always accepts it.
        if (document.activeElement === document.body) document.getElementById('content')?.focus({ preventScroll: true })
      })
    }
  }, [opener])
  return <dialog ref={ref} className={sheet ? 'sheet-dialog' : 'modal'} aria-labelledby={id}
    onCancel={e => { e.preventDefault(); onClose() }} onClick={e => { if (e.target === ref.current) onClose() }}>
    <div className="dialog-body"><header><h2 id={id}>{title}</h2><button className="icon" aria-label="Close" onClick={onClose}><Icon name="close" /></button></header>{children}</div><Toasts /></dialog>
}

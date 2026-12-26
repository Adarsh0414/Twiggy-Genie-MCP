import { useState } from 'react'
import { install, usePwa } from '../lib/pwa'
import { Dialog } from './ui'

const steps = () => {
  const ua = navigator.userAgent
  // iPadOS reports itself as a Mac but has a touch screen.
  if (/iPad|iPhone|iPod/.test(ua) || (/Macintosh/.test(ua) && navigator.maxTouchPoints > 1))
    return ['Open this page in Safari.', 'Tap the Share button.', 'Choose “Add to Home Screen”, then tap Add.']
  if (/Android/.test(ua)) return ['Open the browser menu (⋮).', 'Choose “Install app” or “Add to Home screen”.']
  if (/Macintosh/.test(ua) && /Safari/.test(ua) && !/Chrome|Edg/.test(ua)) return ['In Safari, open the File menu.', 'Choose “Add to Dock”.']
  return ['Open the browser menu, or the install icon in the address bar.', 'Choose “Install Twiggy Genie”, if it is listed.', 'If it is not listed, this browser cannot install the app. Try Chrome or Edge.']
}

export function InstallButton() {
  const { prompt, installed } = usePwa()
  const [help, setHelp] = useState(false)
  if (installed) return <span className="installed">Installed</span>
  return <>
    <button type="button" className="btn installbtn" onClick={() => prompt ? install() : setHelp(true)}>Install App</button>
    {help && <Dialog title="Install Twiggy Genie" onClose={() => setHelp(false)}>
      <ol>{steps().map(s => <li key={s}>{s}</li>)}</ol></Dialog>}
  </>
}

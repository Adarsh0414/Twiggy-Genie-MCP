import { applyUpdate, usePwa } from '../lib/pwa'

/** Offline notice and "new version" offer. Never reloads on its own. */
export function PwaStatus() {
  const { online, update } = usePwa()
  return <div className="pwa-status" role="status">
    {!online && <p>You’re offline. Cart changes and ordering need a connection; nothing is queued.</p>}
    {update && <p>A new version is ready. <button className="btn" onClick={applyUpdate}>Refresh</button></p>}
  </div>
}

// Caches only the public files listed here. API, MCP and every other request go straight to the network,
// so no personal data is stored and nothing is queued or replayed.
const BUILD = '__BUILD__' // replaced at build time, so each release is seen as a new worker
const CACHE = `twiggy-shell-${BUILD}`
const SHELL = ['/offline.html', '/manifest.webmanifest', '/favicon.ico', '/icons/favicon-32.png', '/icons/icon-192.png', '/icons/icon-512.png']

self.addEventListener('install', e => e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL))))
self.addEventListener('activate', e => e.waitUntil(caches.keys()
  .then(keys => Promise.all(keys.filter(k => k.startsWith('twiggy-shell-') && k !== CACHE).map(k => caches.delete(k))))
  .then(() => self.clients.claim())))
// The new worker waits until the person chooses to refresh.
self.addEventListener('message', e => { if (e.data === 'SKIP_WAITING') self.skipWaiting() })
self.addEventListener('fetch', e => {
  const { request } = e, url = new URL(request.url)
  if (request.method !== 'GET' || url.origin !== location.origin) return
  if (request.mode === 'navigate') e.respondWith(fetch(request).catch(() => caches.match('/offline.html')))
  else if (SHELL.includes(url.pathname)) e.respondWith(caches.match(request).then(hit => hit || fetch(request)))
})

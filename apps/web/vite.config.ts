import { createHash } from 'node:crypto'
import { readFileSync, writeFileSync } from 'node:fs'
import { defineConfig, Plugin } from 'vite'
import react from '@vitejs/plugin-react'
const api = 'http://127.0.0.1:8000'
// index.html names the hashed bundles, so its hash changes with every release of the app code.
const stampServiceWorker = (): Plugin => ({ name: 'stamp-sw', apply: 'build', closeBundle() {
  const sw = readFileSync('dist/sw.js', 'utf8'), hash = createHash('sha256').update(readFileSync('dist/index.html')).update(sw).digest('hex').slice(0, 12)
  writeFileSync('dist/sw.js', sw.replace('__BUILD__', hash))
} })
export default defineConfig({ plugins: [react(), stampServiceWorker()], server: { proxy: { '/api': api } } })

import legacy from '@vitejs/plugin-legacy'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  // The LED screens have built-in browsers that may be years old.
  plugins: [react(), legacy({ targets: ['chrome >= 49', 'safari >= 10'] })],
  // In development, API calls go to the Python server.
  server: { proxy: { '/api': 'http://127.0.0.1:8000', '/ws': { target: 'ws://127.0.0.1:8000', ws: true } } },
})

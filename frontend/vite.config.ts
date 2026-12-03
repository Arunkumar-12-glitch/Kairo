import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// The dev server proxies /api to the backend unchanged, so the browser sees one origin (as in production) and
// the backend's same-origin write check accepts requests from http://localhost:5173.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    strictPort: true,
    proxy: { '/api': { target: process.env.KAIRO_API ?? 'http://127.0.0.1:8000' } },
  },
  build: { target: 'es2023', sourcemap: true },
})

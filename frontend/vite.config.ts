import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

declare const process: { env: Record<string, string | undefined> }

// /api/* is forwarded to FastAPI, so the backend needs no CORS change.
// Docker sets API_TARGET; a normal local run uses 127.0.0.1.
const proxy = {
  '/api': { target: process.env.API_TARGET ?? 'http://127.0.0.1:8000', changeOrigin: true, rewrite: (p: string) => p.replace(/^\/api/, '') },
}

export default defineConfig({ plugins: [react()], server: { port: 5173, proxy }, preview: { proxy } })
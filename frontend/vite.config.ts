import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Port 3000 is the origin the backend allows in CORS (see backend/app/config.py).
export default defineConfig({
  plugins: [react()],
  server: { port: 3000, strictPort: true },
})

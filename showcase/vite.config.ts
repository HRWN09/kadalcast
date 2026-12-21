import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// base './' so the build works under any sub-path (GitHub Pages serves it at /kadalcast/).
// In dev, data comes from the Python-built site: run `python field/serve.py site 8080` first.
export default defineConfig({
  base: './',
  plugins: [react()],
  build: { target: 'es2020', chunkSizeWarningLimit: 1200, reportCompressedSize: true },
  server: { proxy: { '/data': 'http://127.0.0.1:8080', '/lite': 'http://127.0.0.1:8080' } },
});

import { defineConfig, loadEnv } from 'vite';
export default defineConfig(({ mode, command }) => {
  const env = loadEnv(mode, process.cwd(), 'VITE_');
  const base = process.env.VITE_API_BASE || env.VITE_API_BASE;
  if (command === 'build') {
    let url;
    try { url = new URL(base); } catch { throw new Error('Set VITE_API_BASE to the HTTPS backend URL'); }
    if (url.protocol !== 'https:' || url.username || url.password || url.search || url.hash || url.pathname !== '/') {
      throw new Error('VITE_API_BASE must be an HTTPS origin without a path');
    }
  }
  return { server: { host: 'localhost', port: 5173, strictPort: true } };
});

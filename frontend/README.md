# Frontend
Node 24 LTS. Copy .env.example to .env.local, set VITE_API_BASE=http://localhost:8080 for local development and run npm install then npm run dev.
Production builds require an HTTPS API origin, e.g. https://api.example.com (replace with actual API).
Vercel Root Directory: frontend; framework: Vite; output: dist.
No secrets in VITE_ variables; values are public and compiled into the bundle.

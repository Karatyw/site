# Frontend (Vite)

Node 22. Run npm install, then npm run dev. Copy .env.example to .env.local for local development. On Vercel set Root Directory to frontend, Framework to Vite, and VITE_API_BASE to the actual HTTPS backend origin. Rebuild after changing the variable. The build rejects a missing or invalid origin. Configure CORS_ORIGINS on the backend for the exact frontend domain. Preview domains must be explicitly allowed.

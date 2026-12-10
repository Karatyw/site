# Gesture Studio
Vite frontend on Vercel; FastAPI + MediaPipe backend in a separate Linux x86_64 Docker container.

## Local development
1. Build: `docker build -t gesture-backend ./backend`.
2. Start: `docker run --rm -p 8080:8080 gesture-backend`.
3. In frontend: `npm install` (Node 24 LTS), set VITE_API_BASE=http://localhost:8080 in .env.local and run `npm run dev`.
4. Open http://localhost:5173.

## Production
- Render: import the root render.yaml blueprint. Select a suitable plan; free instances can sleep.
- Fly: deploy from backend; choose a unique app name and set CORS_ORIGINS; select sufficient RAM/CPU.
- Vercel: root directory frontend, Vite preset, Node 24, output dist. Set VITE_API_BASE to the public HTTPS origin of the backend and redeploy. Set backend CORS_ORIGINS to the exact frontend origins (including approved previews, if needed).
- VPS: use an HTTPS reverse proxy with request size, connection/read timeout and per-client rate limits. Do not expose unencrypted API traffic.
- CI must pass before merging/releasing. Commit the generated frontend/package-lock.json from CI and review the resolved Python dependency artifact; until then transitive dependencies are not fully locked.
- Check all ten gestures with actual camera frames on desktop and mobile, including front/rear camera, calibration, disconnects, and concurrent clients. Calibration currently supports OK and thumbs up/down only; other gesture calibration controls are disabled.
- Frames are transmitted as JPEGs; the application does not intentionally persist them. Verify hosting/proxy logging and privacy policies. The global in-process rate limiter is not an authentication or distributed abuse-prevention mechanism.
- Confirm image ownership and licenses before public release. Existing PNGs are retained; Wikimedia photos are not downloaded at runtime.

See GitHub Actions for Docker build, import, unit, API smoke tests and frontend build.

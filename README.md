# Gesture Studio

Vite frontend on Vercel; FastAPI/MediaPipe backend in Docker. Deploy backend first, then frontend with its HTTPS origin in VITE_API_BASE. See frontend/README.md and backend/README.md.

## Deployment
- Render: root render.yaml Blueprint, configure CORS_ORIGINS with exact Vercel production and approved preview origins.
- Fly: run fly launch / fly deploy from backend; choose a unique app name and set CORS_ORIGINS. For production keep a machine running and verify memory.
- VPS: use HTTPS reverse proxy, restrict direct access to the container, set edge request limits, monitor resource usage.
- Vercel: Root Directory frontend, Node 22, Vite, dist. Configure VITE_API_BASE for each environment.
- CI: install locked frontend dependencies, build frontend and backend, run tests and dependency audits before merge. Roll back both services together if necessary (raw JPEG API differs from v2 multipart).
- Test all gestures with both hands, camera switching, calibration, iOS Safari, Chrome, outages and multiple users. Verify image provenance and licenses before public release. The Wikimedia downloader is optional; existing images are bundled and their licensing has not been verified.
- No frame persistence is implemented; verify host logging and publish a privacy notice appropriate to the deployment.

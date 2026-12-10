# Backend
Build from the backend directory on Linux x86_64. Docker uses Python 3.11 and an unprivileged user.
Set PORT=8080 and CORS_ORIGINS to a comma-separated list of permitted frontend origins.
Endpoints: GET /api/health, GET /api/gestures, POST /api/predict, POST /api/calibrate?gesture=OK, /images/*.
POST accepts multipart JPEG file (1 MB), optional X-Profile JSON header (2 KB). Calibration accepts OK, THUMBS_UP, THUMBS_DOWN and returns accepted plus profile. A 429 indicates capacity limits. No user session state is retained by inference.
Render uses the root render.yaml; Fly uses backend/fly.toml. Configure HTTPS and upstream per-client rate limits and read timeouts for production.

# Backend

Python 3.11, MediaPipe Tasks Hand Landmarker 0.10.35; official versioned model (SHA-256 verified) downloaded at Docker build time (Linux x86-64). Build with docker build -t gesture-backend ./backend from repository root. Run with docker run --rm -p 8080:8080 -e CORS_ORIGINS=http://localhost:5173 gesture-backend.

- GET /api/health: model initialized and warmed up
- GET /api/gestures: supported names and relative image paths
- POST /api/predict: raw image/jpeg body, optional X-Profile JSON header
- POST /api/calibrate?gesture=NAME: same body; returns accepted and profile
- GET /images/*: static images

Breaking API change: no multipart upload; frontend and backend must be deployed together. For local non-Docker development run python scripts/download_model.py first. Frames are bounded to 512 KiB and 921600 pixels, processed in memory, and not persisted by this app. One model per process, serialized inference, four active requests, 12 frames/sec per observed client IP. For a public deployment add edge rate limits and configure trusted proxy IPs explicitly; do not blindly trust X-Forwarded-For. Free instances may cold-start and may lack enough memory. Verify CPU/RAM and concurrency before production.

MediaPipe privacy notice: https://goo.gle/mediapipe-privacy. Verify metrics behavior and applicable consent requirements before public release.

from __future__ import annotations

import asyncio
import json
import logging
import math
import os
import threading
import time
from contextlib import asynccontextmanager
from typing import Optional

# OpenCV checks these limits before allocating the decoded pixel buffer.
os.environ["OPENCV_IO_MAX_IMAGE_PIXELS"] = "2073600"
os.environ["OPENCV_IO_MAX_IMAGE_WIDTH"] = "1920"
os.environ["OPENCV_IO_MAX_IMAGE_HEIGHT"] = "1920"

import cv2
import mediapipe as mp
import numpy as np
from fastapi import FastAPI, File, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from gesture import classify, calibrate_update

logger = logging.getLogger(__name__)
IMAGES_DIR = os.path.join(os.path.dirname(__file__), "static", "images")
MAX_BODY = 1100000
MAX_FILE = 1000000
MAX_PROFILE = 2048
SUPPORTED_GESTURES = [
    "OPEN_PALM", "FIST", "THUMBS_UP", "THUMBS_DOWN", "PEACE",
    "OK", "ROCK", "SHAKA", "ILY", "POINT",
]
CALIBRATABLE = {"OK", "THUMBS_UP", "THUMBS_DOWN"}
PROFILE_RANGES = {
    "ok_pinch_ema": (0, 2), "ok_pinch_thr": (0.18, 0.45),
    "thumb_up_ema": (0, 5), "thumb_down_ema": (-5, 0),
    "thumb_up_thr": (0.05, 0.8), "thumb_down_thr": (-0.8, -0.05),
    "y_bias": (-0.05, 0.05), "thumb_far_ratio": (0.2, 0.8),
}
lock = threading.Lock()
hands = None

@asynccontextmanager
async def lifespan(app):
    global hands
    hands = mp.solutions.hands.Hands(
        static_image_mode=True, max_num_hands=1, model_complexity=1,
        min_detection_confidence=0.6,
    )
    try:
        # Fail startup if the graph cannot actually process an image.
        hands.process(np.zeros((64, 64, 3), dtype=np.uint8))
        yield
    finally:
        hands.close()
        hands = None

class InferenceGuard:
    """Bound uploads before multipart parsing; process-local global rate and concurrency limits."""
    def __init__(self, app):
        self.app = app
        self.active = 0
        self.tokens = 24.0
        self.last = time.monotonic()

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST" or scope["path"] not in ("/api/predict", "/api/calibrate"):
            return await self.app(scope, receive, send)
        async def reject(status, detail):
            await JSONResponse({"detail": detail}, status_code=status)(scope, receive, send)
        now = time.monotonic()
        self.tokens = min(24.0, self.tokens + (now - self.last) * 24)
        self.last = now
        if self.tokens < 1 or self.active >= 4:
            return await reject(429, "Server busy; retry later")
        self.tokens -= 1
        self.active += 1
        try:
            headers = dict(scope.get("headers", []))
            try:
                length = int(headers.get(b"content-length", b"0"))
            except ValueError:
                return await reject(400, "Invalid Content-Length")
            if length < 0 or length > MAX_BODY:
                return await reject(413, "Request too large")
            body = bytearray()
            deadline = time.monotonic() + 10
            while True:
                try:
                    message = await asyncio.wait_for(receive(), timeout=max(0.001, deadline - time.monotonic()))
                except asyncio.TimeoutError:
                    return await reject(408, "Upload timed out")
                if message["type"] == "http.disconnect":
                    return
                chunk = message.get("body", b"")
                if len(body) + len(chunk) > MAX_BODY:
                    return await reject(413, "Request too large")
                body.extend(chunk)
                if not message.get("more_body", False):
                    break
            replayed = False
            async def replay():
                nonlocal replayed
                if replayed:
                    return await receive()
                replayed = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            await self.app(scope, replay, send)
        finally:
            self.active -= 1

app = FastAPI(title="Gesture Backend", lifespan=lifespan)
app.add_middleware(InferenceGuard)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[x.strip() for x in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",") if x.strip() and x.strip() != "*"],
    allow_credentials=False, allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "X-Profile"],
)
app.mount("/images", StaticFiles(directory=IMAGES_DIR), name="images")

@app.get("/api/health")
def health():
    if hands is None:
        raise HTTPException(503, "Model not ready")
    return {"ok": True}

def image_url(gesture):
    for suffix in ("jpg", "png"):
        name = f"{gesture}.{suffix}"
        if os.path.isfile(os.path.join(IMAGES_DIR, name)):
            return f"/images/{name}"
    return None

@app.get("/api/gestures")
def gestures():
    return [{"name": g, "imageUrl": image_url(g)} for g in SUPPORTED_GESTURES]

def get_profile(raw):
    if not raw:
        return {}
    if len(raw) > MAX_PROFILE:
        raise HTTPException(400, "Profile too large")
    try:
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError()
        result = {}
        for key, (low, high) in PROFILE_RANGES.items():
            if key not in data:
                continue
            value = data[key]
            if isinstance(value, bool) or not isinstance(value, (float, int)) or not math.isfinite(value):
                raise ValueError()
            result[key] = max(low, min(high, float(value)))
        return result
    except (ValueError, TypeError, OverflowError, RecursionError):
        raise HTTPException(400, "Invalid profile")

def landmarks(file):
    if file.content_type != "image/jpeg":
        raise HTTPException(415, "JPEG required")
    content = file.file.read(MAX_FILE + 1)
    if len(content) > MAX_FILE:
        raise HTTPException(413, "Image too large")
    if not content.startswith(b"\xff\xd8"):
        raise HTTPException(400, "Invalid JPEG")
    try:
        bgr = cv2.imdecode(np.frombuffer(content, dtype=np.uint8), cv2.IMREAD_COLOR)
        if bgr is None or bgr.size == 0:
            raise HTTPException(400, "Invalid image")
        if bgr.shape[0] * bgr.shape[1] > 2073600:
            raise HTTPException(413, "Image dimensions too large")
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    except cv2.error:
        raise HTTPException(400, "Invalid or oversized image")
    if hands is None:
        raise HTTPException(503, "Model not ready")
    try:
        with lock:
            results = hands.process(rgb)
        if not results.multi_hand_landmarks or not results.multi_handedness:
            return None
        points = results.multi_hand_landmarks[0].landmark
        # Use equal units for x/y, accounting for the frame aspect ratio.
        ratio = bgr.shape[1] / bgr.shape[0]
        return [(p.x * ratio, p.y) for p in points], results.multi_handedness[0].classification[0].label
    except Exception:
        logger.exception("Hand inference failed")
        raise HTTPException(500, "Inference failed")

@app.post("/api/predict")
def predict(file: UploadFile = File(...), x_profile: Optional[str] = Header(default=None, alias="X-Profile")):
    profile = get_profile(x_profile)
    result = landmarks(file)
    g = classify(*result, profile=profile) if result else None
    return {"gesture": g.name if g else None, "confidence": g.confidence if g else 0.0, "imageUrl": image_url(g.name) if g else None}

@app.post("/api/calibrate")
def calibrate(gesture: str, file: UploadFile = File(...), x_profile: Optional[str] = Header(default=None, alias="X-Profile")):
    if gesture not in CALIBRATABLE:
        raise HTTPException(422, "Unsupported calibration gesture")
    profile = get_profile(x_profile)
    result = landmarks(file)
    if not result:
        return {"profile": profile, "accepted": False}
    lm, handed = result
    candidate = classify(lm, handed, profile={})
    if not candidate or candidate.name != gesture:
        return {"profile": profile, "accepted": False}
    return {"profile": calibrate_update(profile, gesture, lm), "accepted": True}

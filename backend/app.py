from __future__ import annotations

import asyncio
from collections import OrderedDict, deque
from contextlib import asynccontextmanager
import io
import json
import logging
import math
import os
from pathlib import Path
import time

import cv2
import mediapipe as mp
import numpy as np
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from PIL import Image, UnidentifiedImageError
from starlette.concurrency import run_in_threadpool

from gesture import SUPPORTED, classify, calibrate_update

IMAGES = Path(__file__).resolve().parent / "static" / "images"
MAX_BYTES = 512 * 1024
MAX_PIXELS = 1280 * 720
MAX_PROFILE = 4096
RATE = 12
MAX_CLIENTS = 4096
log = logging.getLogger("uvicorn.error")
cv2.setNumThreads(1)


@asynccontextmanager
async def lifespan(app):
    model = mp.tasks.vision.HandLandmarker.create_from_options(
        mp.tasks.vision.HandLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(
                model_asset_path=str(Path(__file__).resolve().parent / "models" / "hand_landmarker.task")
            ),
            running_mode=mp.tasks.vision.RunningMode.IMAGE,
            num_hands=1, min_hand_detection_confidence=0.6,
            min_hand_presence_confidence=0.6,
        )
    )
    try:
        model.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.zeros((64, 64, 3), dtype=np.uint8)))
        app.state.model = model
        app.state.slot = asyncio.Semaphore(1)
        app.state.active = 0
        app.state.clients = OrderedDict()
        yield
    finally:
        model.close()


app = FastAPI(title="Gesture Backend", lifespan=lifespan,
              docs_url=None, redoc_url=None, openapi_url=None)
origins = [s.strip().rstrip("/") for s in os.getenv(
    "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
).split(",") if s.strip()]
if "*" in origins:
    raise RuntimeError("CORS_ORIGINS must contain explicit origins")
app.add_middleware(CORSMiddleware, allow_origins=origins,
                   allow_credentials=False, allow_methods=["GET", "POST"],
                   allow_headers=["Content-Type", "X-Profile"])
app.mount("/images", StaticFiles(directory=IMAGES), name="images")


def image_url(name):
    for suffix in (".jpg", ".png"):
        filename = name + suffix
        if (IMAGES / filename).is_file():
            return "/images/" + filename
    return None


@app.get("/api/health")
def health(request: Request):
    if not getattr(request.app.state, "model", None):
        raise HTTPException(503, "Model unavailable")
    return {"ok": True}


@app.get("/api/gestures")
def gestures():
    return [{"name": name, "imageUrl": image_url(name)} for name in SUPPORTED]


def profile_from_header(raw):
    if not raw:
        return {}
    if len(raw) > MAX_PROFILE:
        raise HTTPException(400, "Profile too large")
    try:
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError()
        # Ignore obsolete v2 calibration fields; validate new templates.
        clean = {}
        for name in SUPPORTED:
            if name not in data:
                continue
            entry = data[name]
            vector = entry["vector"]
            count = entry["count"]
            if (not isinstance(vector, list) or len(vector) != 7
                    or type(count) is not int or not 1 <= count <= 100
                    or any(type(v) not in (int, float) or not math.isfinite(v)
                           or not -4 <= v <= 4 for v in vector)):
                raise ValueError()
            clean[name] = {"vector": vector, "count": count}
        return clean
    except (ValueError, TypeError, KeyError, OverflowError):
        raise HTTPException(400, "Invalid profile") from None


def rate_limit(request):
    # Uvicorn trusts forwarded IPs only from explicitly configured proxies.
    ip = request.client.host if request.client else "unknown"
    clients = request.app.state.clients
    now = time.monotonic()
    while clients and now - next(iter(clients.values()))[-1] > 60:
        clients.popitem(last=False)
    history = clients.get(ip, deque())
    while history and now - history[0] >= 1:
        history.popleft()
    if len(history) >= RATE:
        raise HTTPException(429, "Too many frames", headers={"Retry-After": "1"})
    if ip not in clients and len(clients) >= MAX_CLIENTS:
        raise HTTPException(429, "Server busy", headers={"Retry-After": "1"})
    history.append(now)
    clients[ip] = history
    clients.move_to_end(ip)


async def read_frame(request):
    if request.headers.get("content-type", "").split(";")[0].strip().lower() != "image/jpeg":
        raise HTTPException(415, "Expected image/jpeg")
    length = request.headers.get("content-length")
    if length is not None:
        try:
            size = int(length)
            if size < 0:
                raise ValueError()
        except ValueError:
            raise HTTPException(400, "Invalid Content-Length") from None
        if size > MAX_BYTES:
            raise HTTPException(413, "Frame too large")
    body = bytearray()
    try:
        async with asyncio.timeout(5):
            async for chunk in request.stream():
                if len(body) + len(chunk) > MAX_BYTES:
                    raise HTTPException(413, "Frame too large")
                body.extend(chunk)
    except TimeoutError:
        raise HTTPException(408, "Upload timeout") from None
    if not body:
        raise HTTPException(400, "Empty frame")
    return bytes(body)


def landmarks(model, content):
    try:
        with Image.open(io.BytesIO(content)) as img:
            w, h = img.size
            if img.format != "JPEG" or w < 16 or h < 16 or w * h > MAX_PIXELS:
                raise HTTPException(400, "Invalid image dimensions or format")
            rgb = np.asarray(img.convert("RGB"))
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise HTTPException(400, "Invalid JPEG") from None
    result = model.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb)))
    if not result.hand_landmarks:
        return None
    return [(p.x * w / h, p.y) for p in result.hand_landmarks[0]]


async def process(request, target=None):
    rate_limit(request)
    state = request.app.state
    if state.active >= 4:
        raise HTTPException(503, "Server busy", headers={"Retry-After": "1"})
    state.active += 1
    try:
        profile = profile_from_header(request.headers.get("X-Profile"))
        content = await read_frame(request)
        async with state.slot:
            lm = await run_in_threadpool(landmarks, state.model, content)
        if target is not None:
            return {"accepted": lm is not None,
                    "profile": calibrate_update(profile, target, lm) if lm else profile}
        result = classify(lm, profile) if lm else None
        return {"gesture": result.name if result else None,
                "confidence": result.confidence if result else 0,
                "imageUrl": image_url(result.name) if result else None}
    except HTTPException:
        raise
    except Exception:
        log.exception("Frame processing failed")
        raise HTTPException(500, "Frame processing failed") from None
    finally:
        state.active -= 1


@app.post("/api/predict")
async def predict(request: Request):
    return await process(request)


@app.post("/api/calibrate")
async def calibrate(request: Request, gesture: str):
    if gesture not in SUPPORTED:
        raise HTTPException(400, "Unsupported gesture")
    return await process(request, gesture)

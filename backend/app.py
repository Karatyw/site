\
from __future__ import annotations

import json
import os
from typing import Any, Dict, Optional

import cv2
import numpy as np
from fastapi import FastAPI, File, Header, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

import mediapipe as mp

from gesture import classify, calibrate_update

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
IMAGES_DIR = os.path.join(STATIC_DIR, "images")

app = FastAPI(title="Gesture Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/images", StaticFiles(directory=IMAGES_DIR), name="images")

@app.get("/api/health")
def health():
    return {"ok": True}

mp_hands = mp.solutions.hands
hands = mp_hands.Hands(
    static_image_mode=False,
    max_num_hands=1,
    model_complexity=1,
    min_detection_confidence=0.6,
    min_tracking_confidence=0.6,
)

SUPPORTED_GESTURES = [
    "OPEN_PALM","FIST","THUMBS_UP","THUMBS_DOWN","PEACE","OK","ROCK","SHAKA","ILY","POINT"
]

@app.get("/api/gestures")
def gestures():
    out = []
    for g in SUPPORTED_GESTURES:
        jpg = os.path.exists(os.path.join(IMAGES_DIR, f"{g}.jpg"))
        png = os.path.exists(os.path.join(IMAGES_DIR, f"{g}.png"))
        url = f"/images/{g}.jpg" if jpg else (f"/images/{g}.png" if png else None)
        out.append({"name": g, "imageUrl": url})
    return out

def _decode_image(image_bytes: bytes) -> Optional[np.ndarray]:
    arr = np.frombuffer(image_bytes, dtype=np.uint8)
    return cv2.imdecode(arr, cv2.IMREAD_COLOR)

def _get_profile(x_profile: Optional[str]) -> Dict[str, Any]:
    if not x_profile:
        return {}
    try:
        data = json.loads(x_profile)
        if isinstance(data, dict):
            return data
    except Exception:
        pass
    return {}

@app.post("/api/predict")
def predict(
    file: UploadFile = File(...),
    x_profile: Optional[str] = Header(default=None, convert_underscores=False),
):
    try:
        content = file.file.read()
        bgr = _decode_image(content)
        if bgr is None:
            return JSONResponse({"gesture": None, "confidence": 0.0, "imageUrl": None}, status_code=400)

        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        results = hands.process(rgb)

        if not results.multi_hand_landmarks or not results.multi_handedness:
            return {"gesture": None, "confidence": 0.0, "imageUrl": None}

        hand_landmarks = results.multi_hand_landmarks[0]
        handed = results.multi_handedness[0].classification[0].label

        lm = [(p.x, p.y) for p in hand_landmarks.landmark]
        profile = _get_profile(x_profile)

        g = classify(lm, handed, profile=profile)
        if not g:
            return {"gesture": None, "confidence": 0.0, "imageUrl": None}

        image_url = None
        if os.path.exists(os.path.join(IMAGES_DIR, f"{g.name}.jpg")):
            image_url = f"/images/{g.name}.jpg"
        elif os.path.exists(os.path.join(IMAGES_DIR, f"{g.name}.png")):
            image_url = f"/images/{g.name}.png"

        return {"gesture": g.name, "confidence": float(g.confidence), "imageUrl": image_url}
    except Exception:
        return JSONResponse({"gesture": None, "confidence": 0.0, "imageUrl": None}, status_code=500)

@app.post("/api/calibrate")
def calibrate(
    gesture: str,
    file: UploadFile = File(...),
    x_profile: Optional[str] = Header(default=None, convert_underscores=False),
):
    try:
        content = file.file.read()
        bgr = _decode_image(content)
        prof = _get_profile(x_profile)
        if bgr is None:
            return {"profile": prof}

        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        results = hands.process(rgb)

        if not results.multi_hand_landmarks or not results.multi_handedness:
            return {"profile": prof}

        hand_landmarks = results.multi_hand_landmarks[0]
        lm = [(p.x, p.y) for p in hand_landmarks.landmark]

        prof2 = calibrate_update(prof, gesture, lm)
        return {"profile": prof2}
    except Exception:
        return JSONResponse({"profile": _get_profile(x_profile)}, status_code=500)

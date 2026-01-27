\
from __future__ import annotations

import os
from typing import Optional

import cv2
import numpy as np
from fastapi import FastAPI, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

import mediapipe as mp

from gesture import classify

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
IMAGES_DIR = os.path.join(STATIC_DIR, "images")

app = FastAPI(title="Gesture Demo (Frontend + Backend)")

# If you deploy frontend separately, set allowed origins as needed.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve frontend + images
app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")

mp_hands = mp.solutions.hands
hands = mp_hands.Hands(
    static_image_mode=False,
    max_num_hands=1,
    model_complexity=1,
    min_detection_confidence=0.6,
    min_tracking_confidence=0.6,
)


def _decode_image(image_bytes: bytes) -> Optional[np.ndarray]:
    arr = np.frombuffer(image_bytes, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    return img


@app.post("/api/predict")
def predict(file: UploadFile = File(...)):
    """
    Accepts a JPEG/PNG frame and returns:
    { gesture: str|null, confidence: number, imageUrl: str|null }
    """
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
        handed = results.multi_handedness[0].classification[0].label  # "Left"/"Right"

        # normalized (x,y) in [0..1]
        lm = [(p.x, p.y) for p in hand_landmarks.landmark]
        g = classify(lm, handed)
        if not g:
            return {"gesture": None, "confidence": 0.0, "imageUrl": None}

        image_url = f"/images/{g.name}.jpg"
        # If jpg not present, fall back to png placeholder
        if not os.path.exists(os.path.join(IMAGES_DIR, f"{g.name}.jpg")):
            if os.path.exists(os.path.join(IMAGES_DIR, f"{g.name}.png")):
                image_url = f"/images/{g.name}.png"
            else:
                image_url = None

        return {"gesture": g.name, "confidence": float(g.confidence), "imageUrl": image_url}
    except Exception:
        return JSONResponse({"gesture": None, "confidence": 0.0, "imageUrl": None}, status_code=500)

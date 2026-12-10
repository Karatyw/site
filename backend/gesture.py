from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
import math

TIP = {"thumb": 4, "index": 8, "middle": 12, "ring": 16, "pinky": 20}
PIP = {"index": 6, "middle": 10, "ring": 14, "pinky": 18}
MCP = {"thumb": 2, "index": 5, "middle": 9, "ring": 13, "pinky": 17}
WRIST = 0

@dataclass(frozen=True)
class GestureResult:
    name: str
    confidence: float

def _dist(a, b) -> float:
    return math.hypot(a[0]-b[0], a[1]-b[1])

def _angle(a, b, c) -> float:
    u = (a[0]-b[0], a[1]-b[1])
    v = (c[0]-b[0], c[1]-b[1])
    denom = math.hypot(*u) * math.hypot(*v)
    if denom < 1e-8:
        return 0.0
    return math.degrees(math.acos(max(-1.0, min(1.0, (u[0]*v[0]+u[1]*v[1])/denom))))

def _hand_scale(lm: List[Tuple[float,float]]) -> float:
    return _dist(lm[MCP["index"]], lm[MCP["pinky"]]) + 1e-6

def _finger_extended(lm: List[Tuple[float,float]], finger: str, handedness: str, profile: Dict) -> bool:
    y_bias = float(profile.get("y_bias", 0.0))
    if finger == "thumb":
        tip = lm[TIP["thumb"]]
        idx_mcp = lm[MCP["index"]]
        wrist = lm[WRIST]
        far_ratio = float(profile.get("thumb_far_ratio", 0.45))
        far = _dist(tip, idx_mcp) > _dist(wrist, idx_mcp) * far_ratio
        # The thumb should be extended away from the palm, independent of mirroring.
        thumb_mcp = lm[MCP["thumb"]]
        thumb_ip = lm[3]
        return far and _angle(thumb_mcp, thumb_ip, tip) > 145
    tip = lm[TIP[finger]]
    pip = lm[PIP[finger]]
    mcp = lm[MCP[finger]]
    return _angle(mcp, pip, tip) > 155 and _dist(tip, lm[WRIST]) > _dist(pip, lm[WRIST]) + y_bias

def _pinch_ratio(lm) -> float:
    return _dist(lm[TIP["thumb"]], lm[TIP["index"]]) / _hand_scale(lm)

def _thumb_vertical_ratio(lm) -> float:
    return (lm[WRIST][1] - lm[TIP["thumb"]][1]) / _hand_scale(lm)

def classify(lm: List[Tuple[float,float]], handedness: str, profile: Optional[Dict]=None) -> Optional[GestureResult]:
    profile = profile or {}
    ext = {f: _finger_extended(lm, f, handedness, profile) for f in ["thumb","index","middle","ring","pinky"]}
    num_ext = sum(ext.values())

    pinch = _pinch_ratio(lm)
    pinch_thr = float(profile.get("ok_pinch_thr", 0.30))
    if pinch < pinch_thr and ext["middle"] and ext["ring"] and ext["pinky"]:
        return GestureResult("OK", 0.90)

    if num_ext == 0:
        return GestureResult("FIST", 0.85)

    if num_ext >= 4 and ext["index"] and ext["middle"] and ext["ring"] and ext["pinky"]:
        return GestureResult("OPEN_PALM", 0.85)

    if ext["index"] and ext["middle"] and not ext["ring"] and not ext["pinky"]:
        return GestureResult("PEACE", 0.85)

    if not ext["thumb"] and ext["index"] and ext["pinky"] and not ext["middle"] and not ext["ring"]:
        return GestureResult("ROCK", 0.82)

    if ext["thumb"] and ext["index"] and ext["pinky"] and not ext["middle"] and not ext["ring"]:
        return GestureResult("ILY", 0.80)

    if ext["thumb"] and ext["pinky"] and not ext["index"] and not ext["middle"] and not ext["ring"]:
        return GestureResult("SHAKA", 0.85)

    if ext["index"] and not ext["middle"] and not ext["ring"] and not ext["pinky"]:
        return GestureResult("POINT", 0.78)

    if ext["thumb"] and not ext["index"] and not ext["middle"] and not ext["ring"] and not ext["pinky"]:
        v = _thumb_vertical_ratio(lm)
        up_thr = float(profile.get("thumb_up_thr", 0.18))
        down_thr = float(profile.get("thumb_down_thr", -0.18))
        if v > up_thr:
            return GestureResult("THUMBS_UP", 0.78)
        if v < down_thr:
            return GestureResult("THUMBS_DOWN", 0.78)
        return GestureResult("FIST", 0.75)

    return None

def calibrate_update(profile: Dict, gesture: str, lm) -> Dict:
    profile = dict(profile or {})
    gesture = (gesture or "").upper()

    if gesture == "OK":
        pinch = _pinch_ratio(lm)
        ema = float(profile.get("ok_pinch_ema", pinch))
        ema = 0.85 * ema + 0.15 * pinch
        profile["ok_pinch_ema"] = ema
        profile["ok_pinch_thr"] = min(0.45, max(0.18, ema * 1.25))

    if gesture in ("THUMBS_UP", "THUMBS_DOWN"):
        v = _thumb_vertical_ratio(lm)
        if gesture == "THUMBS_UP" and v > 0:
            ema = 0.85 * float(profile.get("thumb_up_ema", v)) + 0.15 * v
            profile["thumb_up_ema"] = min(5.0, ema)
            profile["thumb_up_thr"] = min(0.8, max(0.05, ema * 0.5))
        elif gesture == "THUMBS_DOWN" and v < 0:
            ema = 0.85 * float(profile.get("thumb_down_ema", v)) + 0.15 * v
            profile["thumb_down_ema"] = max(-5.0, ema)
            profile["thumb_down_thr"] = max(-0.8, min(-0.05, ema * 0.5))

    profile["y_bias"] = float(profile.get("y_bias", 0.0))
    return profile

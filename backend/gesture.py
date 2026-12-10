"""Rotation-tolerant finger angles and optional per-gesture calibration."""
from dataclasses import dataclass
import math

SUPPORTED = ("OPEN_PALM", "FIST", "THUMBS_UP", "THUMBS_DOWN", "PEACE",
             "OK", "ROCK", "SHAKA", "ILY", "POINT")
FINGERS = ((5, 6, 7, 8), (9, 10, 11, 12), (13, 14, 15, 16), (17, 18, 19, 20))


@dataclass(frozen=True)
class GestureResult:
    name: str
    confidence: float  # heuristic score, not a probability


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def angle(a, b, c):
    u = (a[0] - b[0], a[1] - b[1])
    v = (c[0] - b[0], c[1] - b[1])
    denom = math.hypot(*u) * math.hypot(*v)
    if denom < 1e-8:
        return 0.0
    return math.acos(max(-1.0, min(1.0, (u[0]*v[0]+u[1]*v[1])/denom))) / math.pi


def features(lm):
    scale = max(dist(lm[5], lm[17]), 1e-6)
    thumb = min(angle(lm[2], lm[3], lm[4]), dist(lm[4], lm[5]) / scale)
    fingers = [min(angle(lm[a], lm[b], lm[c]), angle(lm[b], lm[c], lm[d]))
               for a, b, c, d in FINGERS]
    pinch = min(4.0, dist(lm[4], lm[8]) / scale)
    vertical = max(-4.0, min(4.0, (lm[2][1] - lm[4][1]) / scale))
    return [thumb, *fingers, pinch, vertical]


def rule(v):
    thumb, index, middle, ring, pinky = (x >= 0.72 for x in v[:5])
    pinch, vertical = v[5:]
    if pinch < 0.30 and middle and ring and pinky:
        return "OK"
    if thumb and not any((index, middle, ring, pinky)):
        if vertical > 0.25:
            return "THUMBS_UP"
        if vertical < -0.25:
            return "THUMBS_DOWN"
    if not any((index, middle, ring, pinky)):
        return "FIST"
    if all((index, middle, ring, pinky)):
        return "OPEN_PALM"
    if index and middle and not ring and not pinky:
        return "PEACE"
    if index and pinky and not middle and not ring:
        return "ILY" if thumb else "ROCK"
    if thumb and pinky and not any((index, middle, ring)):
        return "SHAKA"
    if index and not any((middle, ring, pinky)):
        return "POINT"
    return None


def distance(a, b, name):
    weights = [1, 1, 1, 1, 1, 0.7 if name == "OK" else 0.15,
               1 if name in ("THUMBS_UP", "THUMBS_DOWN") else 0]
    return math.sqrt(sum(w*(x-y)**2 for x,y,w in zip(a,b,weights)) / sum(weights))


def classify(lm, profile=None):
    v = features(lm)
    candidates = sorted((distance(v, p["vector"], name), name)
                        for name, p in (profile or {}).items() if p["count"] >= 5)
    if candidates and candidates[0][0] < 0.13:
        d, name = candidates[0]
        if len(candidates) == 1 or candidates[1][0] - d > 0.035:
            return GestureResult(name, 0.85)
    name = rule(v)
    return GestureResult(name, 0.78) if name else None


def calibrate_update(profile, gesture, lm):
    result = dict(profile)
    v = features(lm)
    old = result.get(gesture)
    count = min(100, (old["count"] + 1) if old else 1)
    if old:
        v = [a + (b-a)/count for a,b in zip(old["vector"], v)]
    result[gesture] = {"vector": [round(x, 5) for x in v], "count": count}
    return result

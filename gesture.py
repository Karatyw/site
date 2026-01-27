\
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

# MediaPipe Hands landmarks indexes:
# https://ai.google.dev/edge/mediapipe/solutions/vision/hand_landmarker
# We'll use common finger-tip / pip/mcp indices.
TIP = {"thumb": 4, "index": 8, "middle": 12, "ring": 16, "pinky": 20}
PIP = {"index": 6, "middle": 10, "ring": 14, "pinky": 18}
MCP = {"thumb": 2, "index": 5, "middle": 9, "ring": 13, "pinky": 17}
WRIST = 0

@dataclass(frozen=True)
class GestureResult:
    name: str
    confidence: float  # heuristic 0..1


def _dist(a, b) -> float:
    dx = a[0] - b[0]
    dy = a[1] - b[1]
    return (dx * dx + dy * dy) ** 0.5


def _finger_extended(lm: List[Tuple[float, float]], finger: str, handedness: str) -> bool:
    """
    Heuristic: for index/middle/ring/pinky: tip y < pip y (raised).
    For thumb: compare x direction relative to hand (depends on handedness).
    """
    if finger == "thumb":
        # Thumb is extended if thumb tip is far from index mcp and "outside" the palm.
        tip = lm[TIP["thumb"]]
        idx_mcp = lm[MCP["index"]]
        wrist = lm[WRIST]
        # distance check
        far = _dist(tip, idx_mcp) > _dist(wrist, idx_mcp) * 0.45
        if handedness.lower().startswith("right"):
            outside = tip[0] > idx_mcp[0]
        else:
            outside = tip[0] < idx_mcp[0]
        return far and outside
    else:
        tip = lm[TIP[finger]]
        pip = lm[PIP[finger]]
        return tip[1] < pip[1]


def classify(lm: List[Tuple[float, float]], handedness: str) -> Optional[GestureResult]:
    """
    Returns a gesture name (no numbers) using simple, fast heuristics.
    Works best when the hand is roughly facing the camera.
    """
    ext = {f: _finger_extended(lm, f, handedness) for f in ["thumb", "index", "middle", "ring", "pinky"]}
    num_ext = sum(ext.values())

    # Helpful distances
    thumb_tip = lm[TIP["thumb"]]
    index_tip = lm[TIP["index"]]
    wrist = lm[WRIST]

    hand_scale = _dist(lm[MCP["index"]], lm[MCP["pinky"]]) + 1e-6
    ok_close = _dist(thumb_tip, index_tip) < hand_scale * 0.30

    # Detect common gestures (order matters)
    # OK: thumb+index touching, middle+ring+pinky extended
    if ok_close and ext["middle"] and ext["ring"] and ext["pinky"]:
        return GestureResult("OK", 0.90)

    # FIST: none extended (or only thumb slightly)
    if num_ext == 0 or (num_ext == 1 and ext["thumb"] and not ext["index"]):
        return GestureResult("FIST", 0.85)

    # OPEN_PALM: all (or almost all) extended
    if num_ext >= 4 and ext["index"] and ext["middle"] and ext["ring"] and ext["pinky"]:
        return GestureResult("OPEN_PALM", 0.85)

    # PEACE: index+middle only
    if ext["index"] and ext["middle"] and not ext["ring"] and not ext["pinky"]:
        return GestureResult("PEACE", 0.85)

    # ROCK (horns): index+pinky, middle+ring folded, thumb may be in/out
    if ext["index"] and ext["pinky"] and not ext["middle"] and not ext["ring"]:
        return GestureResult("ROCK", 0.80)

    # ILY: thumb+index+pinky
    if ext["thumb"] and ext["index"] and ext["pinky"] and not ext["middle"] and not ext["ring"]:
        return GestureResult("ILY", 0.80)

    # SHAKA / CALL_ME: thumb+pinky only
    if ext["thumb"] and ext["pinky"] and not ext["index"] and not ext["middle"] and not ext["ring"]:
        return GestureResult("SHAKA", 0.85)

    # POINT: index only (thumb can be relaxed)
    if ext["index"] and not ext["middle"] and not ext["ring"] and not ext["pinky"]:
        return GestureResult("POINT", 0.75)

    # THUMBS_UP / THUMBS_DOWN: thumb extended, others folded; decide by thumb tip relative to wrist
    if ext["thumb"] and not ext["index"] and not ext["middle"] and not ext["ring"] and not ext["pinky"]:
        # y axis: smaller y is higher on image
        if thumb_tip[1] < wrist[1] - hand_scale * 0.20:
            return GestureResult("THUMBS_UP", 0.75)
        if thumb_tip[1] > wrist[1] + hand_scale * 0.20:
            return GestureResult("THUMBS_DOWN", 0.75)

    return None

\
"""
Downloads gesture photos from Wikimedia Commons into backend/static/images.

Uses Special:FilePath (direct redirect to file) — see MediaWiki help:
https://www.mediawiki.org/wiki/Help:Linking_to_files#Direct_links_from_external_sites
"""
from __future__ import annotations

import os
import urllib.request

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMAGES_DIR = os.path.join(BASE, "static", "images")
os.makedirs(IMAGES_DIR, exist_ok=True)

# Use Special:FilePath to get the original file. You can append ?width=... to get a scaled version.
# Note: filenames are case-sensitive on Wikimedia.
FILES = {
    "THUMBS_UP": "Thumbs_Up.JPG",
    "THUMBS_DOWN": "Thumb_down.JPG",
    "OK": "OK_Hand_Gesture.jpg",
    "ROCK": "Rock_On_gesture.jpg",
    "PEACE": "Peace_Sign.jpg",
    "FIST": "Fist_picture.jpg",
    "OPEN_PALM": "Open_Palm_of_the_Left_Hand,_Fingers.jpg",
    "SHAKA": "MiniShaka.jpg",
    "ILY": "I_love_you-gesture.JPG",
    "POINT": "Gesture_thumb_up_then_down_forefinger.jpg",
}

def url_for(filename: str, width: int = 1200) -> str:
    # Scaled is usually enough and faster:
    # Special:FilePath/<file>?width=1200
    return f"https://commons.wikimedia.org/wiki/Special:FilePath/{filename}?width={width}"

def main() -> None:
    for gesture, filename in FILES.items():
        out = os.path.join(IMAGES_DIR, f"{gesture}.jpg")
        u = url_for(filename)
        print(f"Downloading {gesture} ← {filename}")
        urllib.request.urlretrieve(u, out)
    print("Done. Images saved to:", IMAGES_DIR)

if __name__ == "__main__":
    main()

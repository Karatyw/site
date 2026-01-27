"""Download gesture photos from Wikimedia Commons via Special:FilePath."""
from __future__ import annotations
import os, urllib.request

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMAGES_DIR = os.path.join(BASE, "static", "images")
os.makedirs(IMAGES_DIR, exist_ok=True)

FILES = {
    "OPEN_PALM": "Open_Palm_of_the_Left_Hand,_Fingers.jpg",
    "FIST": "Fist_picture.jpg",
    "THUMBS_UP": "Thumbs_Up.JPG",
    "THUMBS_DOWN": "Thumb_down.JPG",
    "PEACE": "Peace_Sign.jpg",
    "OK": "OK_Hand_Gesture.jpg",
    "ROCK": "Rock_On_gesture.jpg",
    "SHAKA": "MiniShaka.jpg",
    "ILY": "I_love_you-gesture.JPG",
    "POINT": "Pointing_finger.jpg",
}

def url_for(filename: str, width: int = 1400) -> str:
    return f"https://commons.wikimedia.org/wiki/Special:FilePath/{filename}?width={width}"

def main():
    for gesture, filename in FILES.items():
        out = os.path.join(IMAGES_DIR, f"{gesture}.jpg")
        urllib.request.urlretrieve(url_for(filename), out)
        print("Saved", out)
    print("Done.")

if __name__ == "__main__":
    main()

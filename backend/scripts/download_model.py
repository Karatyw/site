"""Download the official versioned MediaPipe hand landmark model at build time."""
from pathlib import Path
import hashlib
import urllib.request
import zipfile

URL = "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"
SHA256 = "fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1"
DEST = Path(__file__).resolve().parents[1] / "models" / "hand_landmarker.task"

def main():
    DEST.parent.mkdir(exist_ok=True)
    with urllib.request.urlopen(URL, timeout=60) as response:
        content = response.read(16 * 1024 * 1024 + 1)
    if not 1024 < len(content) <= 16 * 1024 * 1024:
        raise RuntimeError("Unexpected model size")
    if hashlib.sha256(content).hexdigest() != SHA256:
        raise RuntimeError("Model checksum mismatch")
    DEST.write_bytes(content)
    with zipfile.ZipFile(DEST) as model:
        if model.testzip() is not None:
            raise RuntimeError("Corrupt model")
    print("Model SHA256:", hashlib.sha256(content).hexdigest())

if __name__ == "__main__":
    main()

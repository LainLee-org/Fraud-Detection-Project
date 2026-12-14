"""Write the two demo QR images to docs/qr_samples/.

    cd backend && python scripts/make_qr_samples.py
"""
import sys
from pathlib import Path

import cv2

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.qr_security.qr import make_payload  # noqa: E402

SAMPLES = {
    "genuine_shop.png": make_payload("M0001", "SYN-ALG-0001-01", 2500),
    "fake_sticker.png": make_payload("M0001", "SYN-ALG-8000-01", 2500),
}


def qr_image(text):
    code = cv2.QRCodeEncoder.create().encode(text)
    code = cv2.resize(code, None, fx=10, fy=10, interpolation=cv2.INTER_NEAREST)
    return cv2.copyMakeBorder(code, 40, 40, 40, 40, cv2.BORDER_CONSTANT, value=255)


if __name__ == "__main__":
    out = BACKEND_DIR.parent / "docs" / "qr_samples"
    out.mkdir(parents=True, exist_ok=True)
    for name, text in SAMPLES.items():
        cv2.imwrite(str(out / name), qr_image(text))
        print(out / name)

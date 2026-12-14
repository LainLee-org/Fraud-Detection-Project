"""Write the demo QR images to docs/qr_samples/.

    cd backend && python scripts/make_qr_samples.py
"""
import sys
from pathlib import Path

import cv2

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.methods.qr.code import make_payload, sign  # noqa: E402
from scripts.seed_db import _merchant_rows  # noqa: E402


def samples(dataset_dir):
    keys = {m["merchant_id"]: m["hmac_key"] for m in _merchant_rows(dataset_dir)}
    shop, account = "M0031", "SYN-ALG-0031-01"  # a grocery in Constantine
    genuine_signature = sign(keys[shop], shop, account, 2500)
    altered = make_payload(shop, account, 25000)[:-1] + f', "sig": "{genuine_signature}"}}'
    return {
        "genuine_shop.png": make_payload(shop, account, 2500, keys[shop]),
        # A scammer's own account behind the shop's name, with no valid signature.
        "fake_sticker.png": make_payload(shop, "SYN-ALG-8000-01", 2500),
        # A genuine code whose amount was changed afterwards.
        "altered_amount.png": altered,
        # A genuine code of a shop in Tlemcen, scanned somewhere else.
        "other_city.png": make_payload("M0001", "SYN-ALG-0001-01", 2500, keys["M0001"]),
    }


def qr_image(text):
    code = cv2.QRCodeEncoder.create().encode(text)
    code = cv2.resize(code, None, fx=10, fy=10, interpolation=cv2.INTER_NEAREST)
    return cv2.copyMakeBorder(code, 40, 40, 40, 40, cv2.BORDER_CONSTANT, value=255)


if __name__ == "__main__":
    out = BACKEND_DIR.parent / "docs" / "qr_samples"
    out.mkdir(parents=True, exist_ok=True)
    for name, text in samples(BACKEND_DIR / "dataset").items():
        cv2.imwrite(str(out / name), qr_image(text))
        print(out / name)

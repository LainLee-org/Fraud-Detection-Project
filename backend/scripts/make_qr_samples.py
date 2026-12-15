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
        **review_samples(keys),
    }


def review_samples(keys):
    """Codes that put a payment in the Review Queue (checked against the real model).

    The first two fail the scan check, so the payment is always held. The others are genuine
    codes whose amount is large for a phone the payer has not used before: pick "New phone" on
    New Payment (any customer) and the model scores them for review.
    """
    shop, other = ("M0031", "SYN-ALG-0031-01"), ("M0002", "SYN-ALG-0002-01")
    return {
        # A printed copy of a shop's code without its signature.
        "review_unsigned_copy.png": make_payload(*other, 4000),
        # A code signed with the wrong key, like one made by a scammer who guessed.
        "review_wrong_signature.png": make_payload(*other, 4000, "not-the-shop-key"),
        # More codes that fail the scan, at other shops and amounts. Always held.
        "review_unsigned_shop15.png": make_payload("M0015", "SYN-ALG-0015-01", 1500),
        "review_unsigned_no_amount.png": make_payload("M0020", "SYN-ALG-0020-01"),
        "review_unsigned_7000.png": make_payload("M0025", "SYN-ALG-0025-01", 7000),
        "review_wrong_signature_shop40.png": make_payload(
            "M0040", "SYN-ALG-0040-01", 2500, "not-the-shop-key"),
        "review_new_phone_9000.png": make_payload(*shop, 9000, keys[shop[0]]),
        "review_new_phone_12000.png": make_payload(*shop, 12000, keys[shop[0]]),
        "review_new_phone_shop2_9000.png": make_payload(*other, 9000, keys[other[0]]),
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

"""Read a payment from a QR image.

The payload is this project's own demo format, not an official Algerian or banking standard:

    {"type": "SF-DEMO-QR", "merchant_id": "M0001", "beneficiary_id": "...", "amount_dzd": 2500}

`amount_dzd` is optional. The content is only ever parsed as data, never opened or run.
It is not signed, so nothing here proves a code is genuine.
"""
import io
import json

import cv2
import numpy as np
from PIL import Image, ImageOps

QR_TYPE = "SF-DEMO-QR"
MAX_PIXELS = 25_000_000


class QrError(ValueError):
    """The image or its content cannot be used."""


def make_payload(merchant_id, beneficiary_id, amount_dzd=None):
    payload = {"type": QR_TYPE, "merchant_id": merchant_id, "beneficiary_id": beneficiary_id}
    if amount_dzd is not None:
        payload["amount_dzd"] = amount_dzd
    return json.dumps(payload)


def read_text(image_bytes):
    """Return the text of the QR code in an image."""
    try:
        with Image.open(io.BytesIO(image_bytes)) as image:
            if image.width * image.height > MAX_PIXELS:
                raise QrError("The image is too large. Use one under 25 megapixels.")
            # Phone photos store their rotation separately.
            gray = np.array(ImageOps.exif_transpose(image).convert("L"))
    except QrError:
        raise
    except Exception:
        raise QrError("This file is not a readable image.") from None

    detector = cv2.QRCodeDetector()
    # Large photos often decode only after shrinking, tight crops only with a white border.
    for longest in (None, 1600, 1000, 600):
        attempt = gray
        if longest and max(gray.shape) > longest:
            scale = longest / max(gray.shape)
            attempt = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        attempt = cv2.copyMakeBorder(attempt, 40, 40, 40, 40, cv2.BORDER_CONSTANT, value=255)
        try:
            text = detector.detectAndDecode(attempt)[0]
        except cv2.error:
            continue
        if text:
            return text
    raise QrError("No QR code found. Fill more of the picture with the code and keep it sharp.")


def parse_payload(text, max_amount):
    try:
        data = json.loads(text)
    except (ValueError, RecursionError):
        data = None
    if not isinstance(data, dict) or data.get("type") != QR_TYPE:
        raise QrError("This QR code is not a Sentinel demo payment code.")

    payment = {}
    for name, limit in (("merchant_id", 20), ("beneficiary_id", 24)):
        value = data.get(name)
        if not isinstance(value, str) or not 0 < len(value) <= limit:
            raise QrError(f"The QR code has no valid '{name}'.")
        payment[name] = value
    amount = data.get("amount_dzd")
    if amount is not None:
        if type(amount) is not int or not 0 < amount <= max_amount:
            raise QrError("The amount in the QR code is not valid.")
        payment["amount_dzd"] = amount
    return payment

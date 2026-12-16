"""Tesseract OCR with light OpenCV preprocessing."""
import shutil

import cv2
import numpy as np
import pytesseract

from services.responses import ApiError

MAX_PIXELS = 40_000_000


def ocr_status() -> dict:
    if not shutil.which("tesseract"):
        return {"available": False, "engine": "tesseract", "languages": []}
    langs = [l for l in pytesseract.get_languages() if l != "osd"]
    return {"available": True, "engine": "tesseract", "languages": langs}


def decode(raw: bytes, color: bool = False) -> np.ndarray:
    flag = cv2.IMREAD_COLOR if color else cv2.IMREAD_GRAYSCALE
    img = cv2.imdecode(np.frombuffer(raw, np.uint8), flag)
    if img is None:
        raise ApiError(400, "invalid_image", "File is not a readable image")
    if img.shape[0] * img.shape[1] > MAX_PIXELS:
        raise ApiError(413, "image_too_large", "Image has too many pixels")
    return img


def read_lines(raw: bytes) -> list[dict]:
    """Lines in reading order with word boxes [x, y, w, h] in original (EXIF-rotated) image pixels."""
    status = ocr_status()
    if not status["available"] or "eng" not in status["languages"]:
        raise ApiError(503, "ocr_unavailable", "Tesseract with English data is not installed; enter medicines manually")
    img = decode(raw)
    scale = 1.0
    if img.shape[1] < 1600:
        scale = 1600 / img.shape[1]
        if img.shape[0] * scale * 1600 <= MAX_PIXELS:
            img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    lang = "eng+hin" if "hin" in status["languages"] else "eng"
    try:
        d = pytesseract.image_to_data(img, lang=lang, config="--psm 6",
                                      output_type=pytesseract.Output.DICT, timeout=40)
    except RuntimeError as exc:
        raise ApiError(503, "ocr_failed", "OCR failed or timed out") from exc
    lines: dict[tuple, list] = {}
    for i, word in enumerate(d["text"]):
        if word.strip() and float(d["conf"][i]) >= 0:
            key = (d["block_num"][i], d["par_num"][i], d["line_num"][i])
            box = [round(d[k][i] / scale) for k in ("left", "top", "width", "height")]
            lines.setdefault(key, []).append(
                {"text": word.strip(), "confidence": round(float(d["conf"][i]) / 100, 2), "bbox": box})
    return [{"text": " ".join(w["text"] for w in ws),
             "confidence": round(sum(w["confidence"] for w in ws) / len(ws), 2),
             "bbox": union([w["bbox"] for w in ws]), "words": ws}
            for ws in lines.values()]


def union(boxes: list[list[int]]) -> list[int]:
    x, y = min(b[0] for b in boxes), min(b[1] for b in boxes)
    return [x, y, max(b[0] + b[2] for b in boxes) - x, max(b[1] + b[3] for b in boxes) - y]


def crop_png(raw: bytes, bbox: list[int], pad: int = 8) -> bytes:
    img = decode(raw, color=True)
    x, y, w, h = bbox
    part = img[max(y - pad, 0):y + h + pad, max(x - pad, 0):x + w + pad]
    return cv2.imencode(".png", part)[1].tobytes()

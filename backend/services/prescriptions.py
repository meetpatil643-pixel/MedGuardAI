"""Upload validation, per-image extraction, consolidation and deletion."""
import uuid
from pathlib import Path

from database import store
from prescription_engine import ocr, parser, vision
from services.responses import ApiError

MAX_BYTES = 8 * 1024 * 1024
BASE = "/api/v1/prescriptions"


def validate(filename: str, raw: bytes) -> None:
    if len(raw) > MAX_BYTES:
        raise ApiError(413, "file_too_large", "Maximum size is 8 MB per image", [{"file": filename}])
    if not raw.startswith((b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n")):
        raise ApiError(415, "unsupported_media_type", "Upload JPEG or PNG images", [{"file": filename}])
    ocr.decode(raw)  # reject corrupt images before any OCR or storage


def analyze_one(raw: bytes, filename: str, batch_id: str, provider) -> dict:
    lines = ocr.read_lines(raw)
    prescription_id = uuid.uuid4().hex
    for number, line in enumerate(lines):
        line["line_id"] = f"L{number}"
    meds, unparsed = parser.extract(lines)
    height, width = ocr.decode(raw).shape[:2]
    warnings = ["OCR output is unverified. Compare every field with the prescription before confirming. "
                "Medicines may have been missed."]
    if not lines or sum(l["confidence"] for l in lines) / len(lines) < 0.60:
        warnings.append("Text is hard to read (possibly handwriting). Check the original image and type the medicines.")
    if provider:
        try:
            seen = parser.from_transcription(provider.transcribe(raw))
            if seen:
                names = {(m["brand_name"] or "").lower() for m in seen}
                meds = seen + [m for m in meds if (m["brand_name"] or "").lower() not in names]
                warnings.append("A vision model read this image. It can be wrong; check every field. "
                                "A line may appear twice (once per engine): reject the extra copy.")
        except vision.VisionError:
            warnings.append("Vision model failed; showing Tesseract results only.")

    source = {"prescription_id": prescription_id, "filename": filename}
    url = f"{BASE}/{prescription_id}"
    for med in meds:
        med["draft_id"] = uuid.uuid4().hex
        med["source_prescription"] = source
        med["crop_url"] = f"{url}/crops/{med['line_id']}" if med["line_id"] else None
    if not meds:
        warnings.append("No medicine lines were recognised. Retake the photo or enter medicines manually.")
    return {"prescription_id": prescription_id, "batch_id": batch_id, "filename": filename,
            "image_url": f"{url}/image", "image_width": width, "image_height": height,
            "raw_text": [l["text"] for l in lines], "lines": lines, "medicines": meds,
            "unparsed_lines": [{"line_id": l["line_id"], "text": l["text"], "confidence": l["confidence"],
                                "bbox": l["bbox"], "crop_url": f"{url}/crops/{l['line_id']}"} for l in unparsed],
            "warnings": warnings}


def analyze(owner: str, files: list[tuple[str, bytes]], use_vision: bool) -> list[dict]:
    files = [(Path(name or "upload").name[:100], raw) for name, raw in files]
    for name, raw in files:
        validate(name, raw)
    provider = vision.get_provider() if use_vision else None
    batch_id = uuid.uuid4().hex
    results = [analyze_one(raw, name, batch_id, provider) for name, raw in files]
    if use_vision and not provider:
        for result in results:
            result["warnings"].append("Vision model is not configured (MEDIGUARD_VISION_API_KEY); used Tesseract only.")
    rows = []
    for result, (_, raw) in zip(results, files):
        rows += [("prescription", result["prescription_id"], result), ("image", result["prescription_id"], raw)]
    store.save(owner, rows)  # all or nothing
    return results


def consolidate(results: list[dict]) -> dict:
    medicines = [m for r in results for m in r["medicines"]]
    by_ingredient: dict[str, list] = {}
    for med in medicines:
        for ing in med["active_ingredients"]:
            by_ingredient.setdefault(ing["name"], []).append(
                {"draft_id": med["draft_id"], "brand_name": med["brand_name"],
                 "prescription_id": med["source_prescription"]["prescription_id"]})
    return {"batch_id": results[0]["batch_id"], "prescriptions": results, "medicines": medicines,
            "duplicate_candidates": [{"ingredient": k, "medicines": v, "unconfirmed": True}
                                     for k, v in by_ingredient.items() if len(v) > 1],
            "warnings": ["This combined list is unconfirmed. Run the safety check after confirming."]}


def delete_medicine(owner: str, medicine_id: str) -> None:
    record = store.get(owner, "medicine", medicine_id)
    if record is None:
        raise ApiError(404, "medicine_not_found", "Unknown medicine_id")
    keys = [("medicine", medicine_id)]
    if record.get("draft_id"):
        keys.append(("review", record["draft_id"]))
    store.delete(owner, keys)


def delete_prescription(owner: str, prescription_id: str) -> None:
    if store.get(owner, "prescription", prescription_id) is None:
        raise ApiError(404, "prescription_not_found", "Unknown prescription_id")
    keys = [("prescription", prescription_id), ("image", prescription_id)]
    keys += [("medicine", m["medicine_id"]) for m in store.all_of(owner, "medicine")
             if m["source_prescription"]["prescription_id"] == prescription_id]
    keys += [("review", r["draft_id"]) for r in store.all_of(owner, "review") if r["prescription_id"] == prescription_id]
    store.delete(owner, keys)

"""Turns user-confirmed input into stored medicine records."""
import re
import uuid

from api.schemas import ConfirmRequest
from database import store
from medicine_engine.catalog import canonical_ingredient, lookup
from services.responses import ApiError


def _stated_mg(strength: str | None) -> list[float]:
    if not strength:
        return []
    scale = {"mg": 1, "g": 1000, "mcg": 0.001}
    return [float(n) * scale[u.lower()] for n, u in re.findall(r"(\d+(?:\.\d+)?)\s*(mcg|mg|g)\b", strength, re.I)]


def get_prescription(owner: str, prescription_id: str) -> dict:
    found = store.get(owner, "prescription", prescription_id)
    if found is None:
        raise ApiError(404, "prescription_not_found", "Unknown prescription_id")
    return found


def _draft_owner(prescriptions: dict, draft_id: str) -> str | None:
    return next((pid for pid, p in prescriptions.items() if any(m["draft_id"] == draft_id for m in p["medicines"])), None)


def confirm(owner: str, req: ConfirmRequest) -> list[dict]:
    prescriptions = {p["prescription_id"]: p for p in store.all_of(owner, "prescription")}
    if req.prescription_id:
        get_prescription(owner, req.prescription_id)
    ids = [m.draft_id for m in req.medicines if m.draft_id] + req.rejected_draft_ids
    if len(ids) != len(set(ids)):
        raise ApiError(422, "validation_error", "A draft_id appears more than once")
    if any(_draft_owner(prescriptions, i) is None for i in ids):
        raise ApiError(404, "draft_not_found", "Unknown draft_id")
    records, reviews, replaced = {}, [], []
    for item in req.medicines:
        source_id = item.prescription_id or req.prescription_id
        if item.draft_id:
            source_id = _draft_owner(prescriptions, item.draft_id)
            if item.prescription_id and item.prescription_id != source_id:
                raise ApiError(422, "validation_error", "draft_id does not belong to prescription_id")
            if old := store.get(owner, "review", item.draft_id):
                replaced.append(("medicine", old["medicine_id"] or ""))
        elif source_id:
            get_prescription(owner, source_id)
        entry = lookup(item.brand_name)
        uncertain, conflicts, source, info = [], [], None, {}
        if entry:
            brand, match_type, source = entry["brand_name"], entry["match_type"], entry["source"]
            ingredients = [dict(i) for i in entry["ingredients"]]
            info = {k: entry.get(k) for k in ("generic_name", "dosage_form", "verification_status",
                                              "last_updated", "max_units_per_day")}
            stated = _stated_mg(item.strength)
            if match_type == "generic":
                if len(stated) == 1:
                    ingredients[0]["strength_mg"] = stated[0]
            else:
                known = [i["strength_mg"] for i in ingredients]
                if any(s not in known for s in stated):
                    conflicts.append(f"Stated strength '{item.strength}' differs from dataset strength for {brand}")
        else:
            brand = item.brand_name
            ingredients = [{"name": canonical_ingredient(i.name), "strength_mg": i.strength_mg}
                           for i in item.active_ingredients]
            match_type = "user_entered" if ingredients else "unmapped"
            if ingredients:
                source = {"title": "Entered by user; not verified", "url": None}
            else:
                uncertain.append("active_ingredients")
        if any(i["strength_mg"] is None for i in ingredients):
            uncertain.append("strength")
        if conflicts:
            uncertain.append("strength")
        for field in ("prescribed_dose", "frequency", "duration"):
            if getattr(item, field) is None:
                uncertain.append(field)
        medicine_id = uuid.uuid4().hex
        records[medicine_id] = {
            "medicine_id": medicine_id,
            "brand_name": brand,
            "match_type": match_type,
            "active_ingredients": ingredients,
            "mapping_source": source,
            **info,
            "strength": item.strength,
            "prescribed_dose": item.prescribed_dose.model_dump() if item.prescribed_dose else None,
            "frequency": item.frequency.model_dump() if item.frequency else None,
            "duration": item.duration.model_dump() if item.duration else None,
            "food_instruction": item.food_instruction,
            "confidence": None,
            "uncertain_fields": list(dict.fromkeys(uncertain)),
            "conflicts": conflicts,
            "confirmation_required": bool(conflicts),
            "draft_id": item.draft_id,
            "source_prescription": {"prescription_id": source_id,
                                    "filename": prescriptions[source_id]["filename"] if source_id else None},
        }
        if item.draft_id:
            reviews.append(("review", item.draft_id, {"draft_id": item.draft_id, "status": "confirmed",
                            "medicine_id": medicine_id, "prescription_id": source_id}))
    for draft_id in req.rejected_draft_ids:
        if old := store.get(owner, "review", draft_id):
            replaced.append(("medicine", old["medicine_id"] or ""))
        reviews.append(("review", draft_id, {"draft_id": draft_id, "status": "rejected", "medicine_id": None,
                                             "prescription_id": _draft_owner(prescriptions, draft_id)}))
    store.delete(owner, replaced)
    store.save(owner, [("medicine", i, r) for i, r in records.items()] + reviews)
    return list(records.values())


def load_confirmed(owner: str, ids: list[str]) -> list[dict]:
    ids = list(dict.fromkeys(ids))  # the same record sent twice is not a duplicate prescription
    records = [store.get(owner, "medicine", i) for i in ids]
    missing = [i for i, r in zip(ids, records) if r is None]
    if missing:
        raise ApiError(404, "medicine_not_found", "Some medicines have not been confirmed",
                       [{"medicine_id": i} for i in missing])
    return records


def coverage(owner: str, records: list[dict], extra_ids: list[str]) -> tuple[list[dict], int]:
    """Extracted medicines that are not in this check, across the whole upload batch, plus unread line count."""
    wanted = {r["source_prescription"]["prescription_id"] for r in records} - {None}
    wanted |= {get_prescription(owner, i)["prescription_id"] for i in extra_ids}
    everything = store.all_of(owner, "prescription")
    batches = {p["batch_id"] for p in everything if p["prescription_id"] in wanted}
    submitted = {r["medicine_id"] for r in records}
    loose = [r for r in records if not r["draft_id"]]  # confirmed without a draft_id: match by name
    missing, unread = [], 0
    for p in (p for p in everything if p["batch_id"] in batches):
        unread += len(p["unparsed_lines"])
        for draft in p["medicines"]:
            review = store.get(owner, "review", draft["draft_id"])
            if review and (review["status"] == "rejected" or review["medicine_id"] in submitted):
                continue
            match = next((r for r in loose
                          if r["source_prescription"]["prescription_id"] == p["prescription_id"]
                          and r["brand_name"].lower() == (draft["brand_name"] or "").lower()), None)
            if match:
                loose.remove(match)
                continue
            missing.append({"medicine_id": None, "brand_name": draft["brand_name"] or draft["source_text"]})
    return missing, unread

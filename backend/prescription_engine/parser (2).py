"""Rule-based extraction. Anything not explicitly readable stays null and is listed as uncertain."""
import re

from medicine_engine.catalog import index, lookup, normalize
from prescription_engine.ocr import union

FORM = re.compile(r"^\s*(?:\d+[.)]\s*)?(?:(tab(?:let)?|cap(?:sule)?|syp|syrup|inj)\b\.?\s+)", re.I)
NUMBERING = re.compile(r"^\s*\d+[.)]\s*")
STRENGTH = re.compile(r"\b(\d+(?:\.\d+)?)\s*(mg|mcg|g)\b", re.I)
PATTERN = re.compile(r"(?<![\d-])([01])\s*-\s*([01])\s*-\s*([01])(?![\d-])")
CODES = [(r"\b(?:od|once\s+(?:a\s+)?da(?:y|ily))\b", 1, []),
         (r"\b(?:bd|bid|twice\s+(?:a\s+)?da(?:y|ily))\b", 2, []),
         (r"\b(?:tds|tid|thrice\s+(?:a\s+)?da(?:y|ily))\b", 3, []),
         (r"\b(?:qid|four\s+times\s+(?:a\s+)?day)\b", 4, []),
         (r"\b(?:hs|at\s+bed\s*time)\b", 1, ["night"])]
AS_NEEDED = re.compile(r"\b(?:sos|prn|as\s+needed|if\s+required)\b", re.I)
DURATION = re.compile(r"(?:\bx|\bfor)\s*(\d{1,3})\s*(days?|weeks?)\b", re.I)
DOSE = re.compile(r"(?<![\d./])(\d+(?:\.\d+)?|1/2|½)\s*(?:tab(?:let)?s?|caps?(?:ule)?s?)\b", re.I)
NON_DAILY = re.compile(r"\b(?:alternate\s+days?|every\s+other\s+day|weekly|monthly|(?:once|twice|thrice|times)\s+(?:a|per|every)\s+(?:week|month)"
                       r"|every\s+\d+\s*(?:days?|weeks?|hours?|hrs?|h)|q\d+h)\b", re.I)
# a small number just before the dose means a mixed number or range ("1 1/2", "1-2"): do not pick one half
SPLIT_DOSE = re.compile(r"(?<![\d.])(?:[0-9]|½|1/2)\s*(?:-|to|or|&|\+|and)?\s*$", re.I)
FOOD = [(r"\bafter\s+(?:food|meals?)\b", "after_food"), (r"\bbefore\s+(?:food|meals?)\b", "before_food")]


def parse_frequency(text: str) -> dict | None:
    if NON_DAILY.search(text):  # only daily schedules are supported
        return None
    found = []
    for m in PATTERN.finditer(text):
        slots = [s for s, v in zip(("morning", "afternoon", "night"), m.groups()) if v == "1"]
        if slots:
            found.append((len(slots), slots))
    found += [(n, slots) for rx, n, slots in CODES if re.search(rx, text, re.I)]
    as_needed = bool(AS_NEEDED.search(text))
    if len({n for n, _ in found}) > 1:  # contradictory instructions: do not choose
        return None
    if not found:
        return {"times_per_day": None, "timing": [], "as_needed": True} if as_needed else None
    timing = next((s for _, s in found if s), [])
    return {"times_per_day": found[0][0], "timing": timing, "as_needed": as_needed}


def find_brand(body: str) -> tuple[str, dict] | None:
    """Longest known name at the start of the line, matched on whole words."""
    norm = normalize(body)
    for name in sorted(index(), key=len, reverse=True):
        if re.match(re.escape(name) + r"(?![\w+])", norm):
            return name, lookup(name)
    return None


def find_dose(text: str) -> float | None:
    matches = list(DOSE.finditer(text))
    if len(matches) != 1 or SPLIT_DOSE.search(text[:matches[0].start()]):
        return None
    raw = matches[0].group(1)
    amount = 0.5 if raw in ("1/2", "½") else float(raw)
    return amount if 0 < amount <= 10 else None  # larger is most likely a strength


def parse_line(text: str, confidence: float) -> dict | None:
    has_form = bool(FORM.match(text))
    body = FORM.sub("", text) if has_form else NUMBERING.sub("", text)
    match = find_brand(body)
    frequency = parse_frequency(text)
    syrup_or_injection = bool(re.match(r"\s*(?:\d+[.)]\s*)?(?:syp|syrup|inj)\b", text, re.I)
                              or re.search(r"\b(?:syrup|suspension|susp|drops|injection)\b", text, re.I))
    if not (match or has_form or frequency or (STRENGTH.search(text) and DURATION.search(text))):
        return None  # header, patient details and similar

    if match:
        name, entry = match
        brand = entry["brand_name"]
        rest = normalize(body)[len(name):]
        ingredients = [dict(i) for i in entry["ingredients"]]
        source = entry["source"]
        match_type = entry["match_type"]
        # "Combiflam Plus" must not be treated as "Combiflam"
        if re.match(r"\s*(?:plus|forte|ds|mr|sr|xr|er|cv|p)\b", rest):
            match, ingredients, source, match_type = None, [], None, "unmapped"
        # the dataset describes tablets only
        elif syrup_or_injection and match_type == "brand":
            match, ingredients, source, match_type = None, [], None, "unmapped"
    if not match:
        # Keep only the likely medicine-name portion. OCR often appends indications,
        # strength and route to the same line (e.g. "Vitamin C immune system 500mg oral").
        # These suffixes must never become part of the medicine name.
        head = re.split(
            r"\s+(?=(?:(?:\d+(?:\.\d+)?|1/2|½)\s*(?:mg|mcg|g|tab|cap)|"
            r"\d+\s*-|x\s*\d|for\s+(?:fever|pain|cough)|immune\s+system|"
            r"oral\b|topical\b|od\b|bd\b|bid\b|tds\b|tid\b|qid\b|hs\b|sos\b))",
            body, maxsplit=1, flags=re.I)[0]
        brand, ingredients, source, match_type = head.strip(" -:,."), [], None, "unmapped"
        brand = brand or None


    strength = STRENGTH.search(text)
    duration = DURATION.search(text)
    # search after the product name so "Calpol 650 tablet" is not read as 650 tablets
    after_name = body
    if match:
        after_name = re.sub(r"^\s*" + r"[\s\-]+".join(map(re.escape, match[0].split())), "", body, flags=re.I)
    amount = find_dose(after_name)
    med = {
        "brand_name": brand,
        "match_type": match_type,
        "active_ingredients": ingredients,
        "mapping_source": source,
        "strength": f"{strength.group(1)} {strength.group(2).lower()}" if strength else None,
        "prescribed_dose": {"amount": amount, "unit": "tablet"} if amount else None,
        "frequency": frequency,
        "duration": {"days": int(duration.group(1)) * (7 if duration.group(2).lower().startswith("week") else 1)}
        if duration else None,
        "food_instruction": next((v for rx, v in FOOD if re.search(rx, text, re.I)), None),
        "confidence": confidence,
        "confirmation_required": True,
    }
    uncertain = [f for f in ("brand_name", "prescribed_dose", "frequency", "duration") if med[f] is None]
    if not ingredients:
        uncertain.append("active_ingredients")
    if NON_DAILY.search(text):
        # This backend's schedule model only represents daily frequencies. Preserve
        # the source text and require human review instead of converting q4h to 6/day.
        uncertain.append("unsupported_frequency")
    if match_type != "brand" and not strength:
        uncertain.append("strength")
    if confidence < 0.80:
        uncertain += ["brand_name", "strength"]
    med["uncertain_fields"] = list(dict.fromkeys(uncertain))
    return med


LOW_CONFIDENCE = 0.80


def field_spans(text: str, med: dict) -> dict[str, tuple[int, int]]:
    """Character range in the OCR line that each extracted field came from."""
    spans = {}
    patterns = {"strength": [STRENGTH], "prescribed_dose": [DOSE], "duration": [DURATION],
                "frequency": [PATTERN, AS_NEEDED, *[re.compile(rx, re.I) for rx, _, _ in CODES]]}
    if med["brand_name"]:
        words = re.split(r"[\s\-]+", med["brand_name"])
        patterns["brand_name"] = [re.compile(r"[\s\-]*".join(map(re.escape, words)), re.I)]
    for field, options in patterns.items():
        found = next((m for rx in options if (m := rx.search(text))), None)
        if found and (field == "brand_name" or med.get(field) is not None):
            spans[field] = found.span()
    return spans


def field_evidence(line: dict, med: dict) -> dict:
    offsets, position = [], 0
    for word in line["words"]:
        offsets.append((position, position + len(word["text"]), word))
        position += len(word["text"]) + 1
    out = {}
    for field, (start, end) in field_spans(line["text"], med).items():
        hit = [w for a, b, w in offsets if a < end and b > start]
        if hit:
            out[field] = {"bbox": union([w["bbox"] for w in hit]), "confidence": min(w["confidence"] for w in hit)}
    return out


def _table_medicine_text(line: dict) -> str | None:
    """Rebuild a medication row from OCR word positions in a common prescription table.

    The template has five columns: medicine name, purpose, dosage, route and frequency.
    Tesseract's line grouping flattens those cells, so use the horizontal word positions
    to keep the medicine name separate from the indication/purpose column.
    """
    words = line.get("words") or []
    text = line.get("text", "")
    if not words or not re.search(r"\boral\b", text, re.I):
        return None
    if not (re.search(r"\bevery\s+\d+\s*(?:hours?|hrs?)\b", text, re.I)
            or re.search(r"\bonce\s+(?:a\s+)?day\b", text, re.I)):
        return None
    # The uploaded template places the first column before x≈330 and dosage at x≈530.
    # Derive the cutoff from the rightmost OCR word to tolerate resized copies.
    right = max(w["bbox"][0] + w["bbox"][2] for w in words)
    name_cutoff = right * 0.37
    name_words = [w["text"] for w in words if w["bbox"][0] + w["bbox"][2] <= name_cutoff]
    if not name_words:
        return None
    # Keep dosage, route and frequency; deliberately omit the purpose column.
    value_words = [w for w in words if w["bbox"][0] >= right * 0.54]
    if not value_words:
        return None
    return "Tab " + " ".join(name_words + [w["text"] for w in value_words])


def extract(lines: list[dict]) -> tuple[list[dict], list[dict]]:
    """(medicine drafts, lines that were not interpreted)."""
    meds, unparsed = [], []
    table_mode = any("medication name" in l.get("text", "").lower()
                     and "dosage" in l.get("text", "").lower()
                     and "frequency" in l.get("text", "").lower() for l in lines)
    for line in lines:
        source_text = line["text"]
        parse_text = _table_medicine_text(line) if table_mode else None
        if table_mode and parse_text is None:
            # In a recognized medication table, headings, patient/doctor details,
            # and wrapped purpose cells are not failed medicine instructions.
            continue
        med = parse_line(parse_text or source_text, line["confidence"])
        if med and parse_text:
            # In a structured table, the dosage column is explicit evidence for the
            # prescribed amount (e.g. "500mg"), not a guessed conversion from strength.
            table_amount = re.search(r"(?<![\w.])(\d+(?:\.\d+)?)\s*(mcg|mg|g|ml)\b", parse_text, re.I)
            if table_amount:
                unit = table_amount.group(2).lower()
                med["prescribed_dose"] = {"amount": float(table_amount.group(1)), "unit": unit}
                med["strength"] = f"{table_amount.group(1)} {unit}"
                med["uncertain_fields"] = [f for f in med["uncertain_fields"]
                                           if f not in ("prescribed_dose", "strength")]
        if not med:
            if not table_mode:
                unparsed.append(line)
            continue
        evidence = field_evidence(line, med) if not parse_text else {}
        weak = [f for f, e in evidence.items() if e["confidence"] < LOW_CONFIDENCE]
        med["uncertain_fields"] = list(dict.fromkeys(med["uncertain_fields"] + weak))
        meds.append({**med, "source_text": source_text, "line_id": line["line_id"], "bbox": line["bbox"],
                     "field_evidence": evidence, "extraction_engine": "tesseract"})
    return meds, unparsed


def from_transcription(items: list[dict]) -> list[dict]:
    """Vision-model text goes through the same rules. Every field stays uncertain until a person confirms it."""
    meds = []
    for item in items:
        readable = item["legible"] and "[?]" not in item["text"]
        # the model was asked for medicine lines only, so never drop one just because the name is unknown
        med = parse_line(item["text"], 0.0) or parse_line("Tab " + item["text"], 0.0)
        if not med:  # blank line
            continue
        if not readable:  # keep only the text for the person to check against the image
            med.update(active_ingredients=[], mapping_source=None, match_type="unmapped", strength=None,
                       prescribed_dose=None, frequency=None, duration=None, food_instruction=None)
        med.update(confidence=None, source_text=item["text"], line_id=None, bbox=None, field_evidence={},
                   extraction_engine="vision", uncertain_fields=[
                       "brand_name", "active_ingredients", "strength", "prescribed_dose", "frequency", "duration"])
        meds.append(med)
    return meds

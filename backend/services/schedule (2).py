"""Hindi-English schedule built only from confirmed instructions. No clock times are invented."""
from datetime import timedelta

SLOTS = {"morning": "सुबह / Morning", "afternoon": "दोपहर / Afternoon",
         "evening": "शाम / Evening", "night": "रात / Night"}
FOOD = {"before_food": "खाने से पहले / Before food", "after_food": "खाने के बाद / After food"}
UNITS = {"tablet": "गोली / tablet", "capsule": "कैप्सूल / capsule", "mg": "मि.ग्रा. / mg", "g": "ग्राम / g", "mcg": "माइक्रोग्राम / mcg", "ml": "मि.ली. / ml"}


def build(records, start_date=None) -> dict:
    slots = {key: [] for key in SLOTS}
    unscheduled, as_needed, blocked = [], [], []
    for r in records:
        dose, freq = r["prescribed_dose"], r["frequency"]
        missing = [f for f, v in (("prescribed_dose", dose), ("frequency", freq)) if not v]
        if missing or r["conflicts"]:
            blocked.append({"medicine_id": r["medicine_id"], "brand_name": r["brand_name"],
                            "missing_fields": missing, "conflicts": r["conflicts"],
                            "message": "पुष्टि आवश्यक है / Confirmation required"})
            continue
        days = r["duration"]["days"] if r["duration"] else None
        item = {"medicine_id": r["medicine_id"], "brand_name": r["brand_name"],
                "dose": f"{dose['amount']:g} {UNITS[dose['unit']]}",
                "food_instruction": FOOD.get(r["food_instruction"]),
                "duration": f"{days} दिन / days" if days else "अवधि नहीं दी गई / Duration not given",
                "start_date": start_date.isoformat() if start_date else None,
                "end_date": (start_date + timedelta(days=days - 1)).isoformat() if start_date and days else None}
        times = freq["times_per_day"]
        if freq["as_needed"]:
            limit = f" (दिन में {times} बार / {times} times a day as written)" if times else ""
            as_needed.append({**item, "instruction": "ज़रूरत पड़ने पर / Only when needed" + limit})
        elif freq["timing"]:
            for slot in freq["timing"]:
                slots[slot].append(item)
        else:
            unscheduled.append({**item, "instruction": f"दिन में {times} बार / {times} time(s) a day; "
                                "समय नहीं लिखा / timing not specified"})
    return {"slots": [{"slot": k, "label": SLOTS[k], "medicines": v} for k, v in slots.items() if v],
            "timing_not_specified": unscheduled, "as_needed": as_needed, "needs_confirmation": blocked,
            "disclaimer": "यह सुरक्षा जाँच नहीं है। / This schedule is not a safety check. Follow your doctor's instructions."}

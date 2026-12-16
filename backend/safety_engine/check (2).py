"""Deterministic checks. Severity is never invented: our sources do not grade it."""
from itertools import combinations

from medicine_engine.catalog import load

ASK = "Show this to a doctor or pharmacist. Do not change or stop any prescribed medicine on your own."
CONFIRM = "Check the prescription and pack label, then confirm the medicine details again."


MASS_TO_MG = {"mg": 1, "g": 1000, "mcg": 0.001}


def finding(finding_type, medicines, explanation, source=None, action=ASK, severity="not_assessed"):
    return {"finding_type": finding_type, "severity": severity,
            "medicines_involved": [{"medicine_id": m["medicine_id"], "brand_name": m["brand_name"]} for m in medicines],
            "explanation": explanation, "evidence_source": source,
            "recommended_action": action, "requires_professional_review": True}


def by_ingredient(records):
    out = {}
    for r in records:
        for ing in r["active_ingredients"]:
            out.setdefault(ing["name"], []).append((r, ing["strength_mg"]))
    return out


def daily_mg(record, strength_mg):
    """(mg per day, None) or (None, reason)."""
    dose, freq = record["prescribed_dose"], record["frequency"]
    if record["conflicts"]:
        return None, "strength conflict"
    if not freq:
        return None, "frequency missing"
    if freq["as_needed"]:
        return None, "taken as needed; no fixed daily amount"
    if not dose:
        return None, "dose missing"
    if dose["unit"] in MASS_TO_MG:
        if len(record["active_ingredients"]) != 1:
            return None, "mg dose is ambiguous for a combination product"
        return dose["amount"] * MASS_TO_MG[dose["unit"]] * freq["times_per_day"], None
    if dose["unit"] == "ml":
        return None, "liquid concentration not available"
    if strength_mg is None:
        return None, "strength missing"
    return dose["amount"] * strength_mg * freq["times_per_day"], None


def product_limits(records, patient: dict) -> list[dict]:
    """Maximum units per day stated in a product's own prescribing information."""
    out, groups = [], {}
    for r in records:
        if r.get("max_units_per_day"):
            groups.setdefault(r["brand_name"], []).append(r)
    for brand, meds in groups.items():
        limit = meds[0]["max_units_per_day"]
        units = sum(m["prescribed_dose"]["amount"] * m["frequency"]["times_per_day"] for m in meds
                    if m["prescribed_dose"] and m["frequency"] and m["frequency"]["times_per_day"]
                    and m["prescribed_dose"]["unit"] in ("tablet", "capsule"))
        if units <= limit["value"]:
            continue
        age = patient.get("age_years")
        if age is None or age < limit["min_age_years"]:
            out.append(finding("product_limit_not_checked", meds, f"{brand}: {units:g} units a day was not compared "
                               "with the product limit because it is stated for adults.", meds[0]["mapping_source"]))
        else:
            out.append(finding("product_dose_above_reference", meds, f"{brand}: instructions allow {units:g} units a "
                               f"day; the product information states at most {limit['value']}.",
                               meds[0]["mapping_source"], severity="not_graded"))
    return out


def check(records, patient: dict, unconfirmed: list[dict] | None = None, unread_lines: int = 0) -> dict:
    findings, exposure = [], []
    for r in records:
        if not r["active_ingredients"]:
            findings.append(finding("unmapped_medicine", [r], f"'{r['brand_name']}' is not in the demonstration "
                                    "dataset, so it was not checked for duplicates, interactions or dose.", action=CONFIRM))
        elif r["match_type"] == "user_entered":
            findings.append(finding("unverified_ingredients", [r], "Ingredients were typed by the user and have not "
                                    "been verified against a source.", action=CONFIRM))
        for conflict in r["conflicts"]:
            findings.append(finding("strength_conflict", [r], conflict, r["mapping_source"], CONFIRM))

    for item in unconfirmed or []:
        findings.append(finding("unconfirmed_medicine", [item], f"'{item['brand_name']}' was read from an uploaded "
                                "prescription but is not part of this check.", action=CONFIRM))
    repeated = {}
    for r in records:
        if not r["active_ingredients"]:
            repeated.setdefault(r["brand_name"].lower(), []).append(r)
    for meds in repeated.values():
        if len(meds) > 1:
            findings.append(finding("repeated_unverified_brand", meds, f"'{meds[0]['brand_name']}' is listed "
                                    f"{len(meds)} times; its ingredients are unknown."))
    findings += product_limits(records, patient)

    ingredients = by_ingredient(records)
    for name, uses in ingredients.items():
        meds = list({r["medicine_id"]: r for r, _ in uses}.values())
        if len(meds) > 1:
            sources = list({str(m["mapping_source"]): m["mapping_source"] for m in meds}.values())
            findings.append(finding("duplicate_ingredient", meds, f"{name} appears in {len(meds)} medicines. "
                                    "This may be intentional; clinical significance is not assessed.", sources))

        parts, missing = [], []
        for r, strength in uses:
            mg, reason = daily_mg(r, strength)
            if reason:
                missing.append({"medicine_id": r["medicine_id"], "brand_name": r["brand_name"], "reason": reason})
            else:
                parts.append(mg)
        known = round(sum(parts), 3)
        row = {"ingredient": name, "complete": not missing, "total_mg_per_day": None if missing else known,
               "known_subtotal_mg_per_day": known, "missing": missing,
               "limit_check": "no_supported_limit", "limit": None}
        limit = next((l for l in load("dose_limits")["limits"] if l["ingredient"] == name), None)
        if limit:
            age, weight = patient.get("age_years"), patient.get("weight_kg")
            row["limit"] = limit
            if age is None or weight is None:
                row["limit_check"] = "needs_patient_age_and_weight"
            elif age < limit["min_age_years"] or weight < limit["min_weight_kg"]:
                row["limit_check"] = "limit_not_applicable_to_patient"
            elif known > limit["max_mg_per_day"]:
                row["limit_check"] = "above_reference_limit"
                findings.append(finding("daily_dose_above_reference", meds, f"Confirmed instructions give at least "
                                        f"{known:g} mg of {name} per day, above the {limit['max_mg_per_day']} mg "
                                        f"reference. {limit['scope_note']}", limit["source"], severity="not_graded"))
            else:
                row["limit_check"] = "incomplete_data" if missing else "not_above_reference_limit"
            if row["limit_check"] in ("needs_patient_age_and_weight", "limit_not_applicable_to_patient"):
                findings.append(finding("dose_limit_not_checked", meds, f"The daily {name} amount was not compared "
                                        f"with a limit ({row['limit_check']}). {limit['scope_note']}", limit["source"]))
        if missing:
            findings.append(finding("incomplete_dose_data", meds, f"Daily {name} total cannot be calculated: "
                                    + "; ".join(f"{m['brand_name']}: {m['reason']}" for m in missing), action=CONFIRM))
        exposure.append(row)

    rules = load("interactions")
    for rule in rules["interactions"]:
        a, b = rule["ingredients"]
        if a in ingredients and b in ingredients:
            meds = list({r["medicine_id"]: r for n in (a, b) for r, _ in ingredients[n]}.values())
            findings.append(finding("drug_interaction", meds, rule["explanation"], rule["source"], severity="not_graded"))

    supported = {frozenset(r["ingredients"]) for r in rules["interactions"]}
    unchecked = [list(p) for p in combinations(sorted(ingredients), 2) if frozenset(p) not in supported]
    not_assessed = [f"Interaction between {a} and {b}: no rule in this dataset" for a, b in unchecked]
    not_assessed += [f"Daily dose limit for {e['ingredient']}: no supported limit" for e in exposure
                     if e["limit_check"] == "no_supported_limit"]
    not_assessed += [f"{e['ingredient']}: daily amount is incomplete" for e in exposure if not e["complete"]]
    not_assessed += [f"{r['brand_name']}: ingredients unknown" for r in records if not r["active_ingredients"]]
    not_assessed += [f"{u['brand_name']}: not confirmed" for u in unconfirmed or []]
    if unread_lines:
        not_assessed.append(f"{unread_lines} line(s) of prescription text were not interpreted; check the image")
    status = "needs_review" if findings else "incomplete" if not_assessed else "no_supported_findings"
    return {
        "status": status,
        "assessment_complete": not not_assessed,
        "not_assessed": not_assessed,
        "findings": findings,
        "daily_exposure": exposure,
        "unchecked_ingredient_pairs": unchecked,
        "limitations": [load("medicines")["notice"], rules["notice"],
                        "Assumes all listed medicines are taken during the same period.",
                        "Allergies, pregnancy, kidney or liver disease and other conditions are not assessed."],
    }

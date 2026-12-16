from pathlib import Path

import pytest

from prescription_engine.ocr import ocr_status
from prescription_engine.parser import parse_line

SAMPLE = Path(__file__).parent / "fixtures" / "sample_prescription.png"


def med(brand, times=2, amount=1, unit="tablet", days=5, **extra):
    out = {"brand_name": brand, "prescribed_dose": {"amount": amount, "unit": unit},
           "frequency": {"times_per_day": times}, "duration": {"days": days}}
    return {**out, **extra}


def confirm(client, *meds):
    r = client.post("/api/v1/medicines/confirm", json={"confirmed": True, "medicines": list(meds)})
    assert r.status_code == 201, r.text
    return r.json()["data"]["medicines"]


def safety(client, records, **patient):
    r = client.post("/api/v1/safety/check", json={"medicines": records, "patient": patient})
    assert r.status_code == 200, r.text
    return r.json()["data"]


def types(report):
    return [f["finding_type"] for f in report["findings"]]


def test_health(client):
    assert client.get("/health").json()["data"]["status"] == "ok"


@pytest.mark.skipif("eng" not in ocr_status()["languages"], reason="Tesseract not installed")
def test_analyze_real_ocr(client):
    r = client.post("/api/v1/prescriptions/analyze", files={"file": ("rx.png", SAMPLE.read_bytes(), "image/png")})
    assert r.status_code == 200, r.text
    meds = r.json()["data"]["medicines"]
    assert [m["brand_name"] for m in meds] == ["Dolo 650", "Combiflam", "Ecosprin 75", "Zygorin 10"]
    assert all(m["confirmation_required"] for m in meds)
    assert meds[0]["frequency"]["timing"] == ["morning", "night"]
    assert meds[3]["active_ingredients"] == []


@pytest.mark.parametrize("payload,status", [(b"hello", 415), (b"\x89PNG\r\n\x1a\nbroken", 400),
                                            (b"\xff\xd8\xff" + b"0" * (8 * 1024 * 1024), 413)])
def test_bad_uploads(client, payload, status):
    r = client.post("/api/v1/prescriptions/analyze", files={"file": ("x.png", payload, "image/png")})
    assert r.status_code == status and r.json()["success"] is False


def test_missing_file_and_unknown_route_use_envelope(client):
    assert client.post("/api/v1/prescriptions/analyze").json()["error"]["code"] == "validation_error"
    assert client.get("/nope").json()["success"] is False


def test_confirmation_is_mandatory(client):
    r = client.post("/api/v1/medicines/confirm", json={"confirmed": False, "medicines": [med("Dolo 650")]})
    assert r.status_code == 422
    r = client.post("/api/v1/safety/check", json={"medicines": [{"medicine_id": "made-up"}]})
    assert r.status_code == 404


def test_parser_never_guesses():
    for text in ["Tab Dolo 6S0 1-0-1", "Tab Dolo 1-0-1", "Tab Combiflam Plus BD", "Syp Combiflam 5 ml BD"]:
        m = parse_line(text, 0.99)
        assert m["active_ingredients"] == [] and "active_ingredients" in m["uncertain_fields"], text
    assert parse_line("Tab Calpol 650 tablet BD", 0.9)["prescribed_dose"] is None
    assert parse_line("Tab Dolo 650 1-0-1 TDS", 0.9)["frequency"] is None  # contradictory
    assert parse_line("Patient: A B, Age 40", 0.9) is None


def test_duplicate_and_dose(client):
    report = safety(client, confirm(client, med("Dolo 650"), med("Combiflam")), age_years=30, weight_kg=60)
    assert "duplicate_ingredient" in types(report)
    para = next(e for e in report["daily_exposure"] if e["ingredient"] == "paracetamol")
    assert para["total_mg_per_day"] == 1950 and para["limit_check"] == "not_above_reference_limit"


def test_above_limit_and_patient_scope(client):
    records = confirm(client, med("Dolo 650", times=4, amount=2))
    assert "daily_dose_above_reference" in types(safety(client, records, age_years=30, weight_kg=60))
    child = safety(client, records, age_years=8, weight_kg=25)
    assert child["daily_exposure"][0]["limit_check"] == "limit_not_applicable_to_patient"
    assert "daily_dose_above_reference" not in types(child)
    assert safety(client, records)["daily_exposure"][0]["limit_check"] == "needs_patient_age_and_weight"


def test_missing_data_is_not_totalled(client):
    records = confirm(client, med("Dolo 650"), med("Calpol 500", frequency=None))
    row = safety(client, records, age_years=30, weight_kg=60)["daily_exposure"][0]
    assert row["total_mg_per_day"] is None and row["known_subtotal_mg_per_day"] == 1300
    assert row["limit_check"] == "incomplete_data"


def test_interaction_has_source(client):
    records = confirm(client, med("warfarin", times=1, strength="5 mg"), med("Combiflam"))
    found = [f for f in safety(client, records)["findings"] if f["finding_type"] == "drug_interaction"]
    assert len(found) == 2  # ibuprofen and paracetamol
    assert all(f["evidence_source"]["url"].startswith("https://www.nhs.uk/") for f in found)
    assert all(f["severity"] == "not_graded" for f in found)


def test_unknown_brand_and_strength_conflict(client):
    records = confirm(client, med("Zyqorin 10"), med("Dolo 650", strength="500 mg"))
    report = safety(client, records)
    assert {"unmapped_medicine", "strength_conflict"} <= set(types(report))
    assert report["status"] == "needs_review"
    assert records[1]["confirmation_required"] is True


def test_same_record_twice_is_not_duplicate(client):
    one = confirm(client, med("Dolo 650"))
    assert "duplicate_ingredient" not in types(safety(client, one + one))


def test_schedule(client):
    records = confirm(client,
                      med("Dolo 650", frequency={"times_per_day": 2, "timing": ["morning", "night"]},
                          food_instruction="after_food"),
                      med("Combiflam", times=3),
                      med("Calpol 500", frequency={"as_needed": True}),
                      med("Ecosprin 75", frequency=None))
    r = client.post("/api/v1/schedule/generate", json={"medicines": records, "start_date": "2026-12-16"})
    data = r.json()["data"]
    assert [s["slot"] for s in data["slots"]] == ["morning", "night"]
    assert data["slots"][0]["medicines"][0]["end_date"] == "2026-12-20"
    assert len(data["timing_not_specified"]) == len(data["as_needed"]) == len(data["needs_confirmation"]) == 1

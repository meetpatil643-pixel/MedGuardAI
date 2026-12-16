import json
import logging
from pathlib import Path

import cv2
import httpx
import numpy as np
import pytest

from api import responses as out
from database import store
from medicine_engine.catalog import load
from prescription_engine import ocr, vision
from prescription_engine.parser import extract, parse_line
from tests.test_api import confirm, med, safety, types

FIXTURES = Path(__file__).parent / "fixtures"
RX1 = (FIXTURES / "sample_prescription.png").read_bytes()
RX2 = (FIXTURES / "sample_prescription_2.png").read_bytes()
URL = "/api/v1/prescriptions/analyze"
needs_ocr = pytest.mark.skipif("eng" not in ocr.ocr_status()["languages"], reason="Tesseract not installed")


def upload(client, *images, **data):
    return client.post(URL, files=[("files", (f"rx{n}.png", img, "image/png")) for n, img in enumerate(images)], data=data)


def fields(draft):
    """What an Android client sends back after the user has checked a draft."""
    keep = ("brand_name", "strength", "prescribed_dose", "frequency", "duration", "food_instruction", "draft_id")
    return {k: draft[k] for k in keep}


def blank():
    return cv2.imencode(".png", np.full((400, 600), 255, np.uint8))[1].tobytes()


@needs_ocr
def test_two_prescriptions_end_to_end(client):
    r = upload(client, RX1, RX2)
    assert r.status_code == 200, r.text
    batch = out.Batch.model_validate(r.json()["data"])
    ids = [p.prescription_id for p in batch.prescriptions]
    assert len(set(ids)) == 2
    assert {m.source_prescription.prescription_id for m in batch.medicines} == set(ids)
    para = next(d for d in batch.duplicate_candidates if d["ingredient"] == "paracetamol")
    assert {m["prescription_id"] for m in para["medicines"]} == set(ids)

    drafts = r.json()["data"]["medicines"]
    c = client.post("/api/v1/medicines/confirm", json={"confirmed": True, "medicines": [fields(d) for d in drafts]})
    assert c.status_code == 201, c.text
    out.ConfirmResult.model_validate(c.json()["data"])
    records = c.json()["data"]["medicines"]
    report = safety(client, records, age_years=30, weight_kg=60)
    out.SafetyReport.model_validate(report)
    dup = next(f for f in report["findings"] if f["finding_type"] == "duplicate_ingredient")
    assert {"Dolo 650", "Combiflam", "Calpol 650"} <= {m["brand_name"] for m in dup["medicines_involved"]}
    assert "unconfirmed_medicine" not in types(report) and report["assessment_complete"] is False
    s = client.post("/api/v1/schedule/generate", json={"medicines": records})
    out.ScheduleOut.model_validate(s.json()["data"])


@needs_ocr
def test_four_prescriptions_and_count_limits(client):
    data = upload(client, RX1, RX2, RX1, RX2).json()["data"]
    assert len({p["prescription_id"] for p in data["prescriptions"]}) == 4
    for count in (1, 5):
        r = upload(client, *[RX1] * count)
        assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_image_count"


def test_one_bad_file_rejects_whole_batch(client):
    assert upload(client, RX1, b"not an image").status_code == 415
    assert upload(client, RX1, b"\x89PNG\r\n\x1a\ncorrupt").status_code == 400


@needs_ocr
def test_omitted_medicines_are_reported_and_can_be_rejected(client):
    drafts = upload(client, RX1, RX2).json()["data"]["medicines"]
    first = next(d for d in drafts if d["brand_name"] == "Dolo 650")
    records = client.post("/api/v1/medicines/confirm",
                          json={"confirmed": True, "medicines": [fields(first)]}).json()["data"]["medicines"]
    report = safety(client, records)
    assert types(report).count("unconfirmed_medicine") == len(drafts) - 1  # includes the other prescription
    rejected = [d["draft_id"] for d in drafts if d is not first]
    client.post("/api/v1/medicines/confirm", json={"confirmed": True, "rejected_draft_ids": rejected})
    assert "unconfirmed_medicine" not in types(safety(client, records))


@needs_ocr
def test_reconfirming_a_draft_replaces_it(client):
    draft = upload(client, RX1, RX2).json()["data"]["medicines"][0]
    body = {"confirmed": True, "medicines": [fields(draft)]}
    old = client.post("/api/v1/medicines/confirm", json=body).json()["data"]["medicines"]
    client.post("/api/v1/medicines/confirm", json=body)
    assert client.post("/api/v1/safety/check", json={"medicines": old}).status_code == 404


@needs_ocr
def test_crops_and_image(client):
    data = upload(client, RX1, RX2).json()["data"]
    draft = data["medicines"][0]
    x, y, w, h = draft["field_evidence"]["brand_name"]["bbox"]
    assert 0 <= x < x + w <= 1500 and 0 <= y < y + h <= 520
    crop = client.get(draft["crop_url"])
    assert crop.status_code == 200 and crop.headers["content-type"] == "image/png"
    assert ocr.decode(crop.content).shape[0] < 150
    assert client.get(data["prescriptions"][0]["image_url"]).content == RX1
    assert client.get(draft["crop_url"].rsplit("/", 1)[0] + "/L999").status_code == 404


@needs_ocr
def test_unreadable_image_is_not_guessed(client):
    data = upload(client, blank(), blank()).json()["data"]
    assert data["medicines"] == []
    assert any("hard to read" in w for w in data["prescriptions"][0]["warnings"])


def test_low_confidence_word_marks_its_field():
    words = [{"text": t, "confidence": c, "bbox": [i * 50, 0, 40, 20]} for i, (t, c) in
             enumerate([("Tab", .95), ("Dolo", .95), ("650", .95), ("1", .95), ("tab", .95), ("BD", .41)])]
    line = {"text": " ".join(w["text"] for w in words), "confidence": .86, "bbox": [0, 0, 290, 20],
            "words": words, "line_id": "L0"}
    draft = extract([line])[0][0]
    assert draft["uncertain_fields"].count("frequency") == 1
    assert draft["field_evidence"]["frequency"]["bbox"] == [250, 0, 40, 20]


@pytest.mark.parametrize("text", ["Tab Dolo 650 1 1/2 tab BD", "Tab Dolo 650 1-2 tab BD"])
def test_ambiguous_dose_is_not_read(text):
    assert parse_line(text, 0.99)["prescribed_dose"] is None


@pytest.mark.parametrize("text", ["Tab Dolo 650 1-0-1 alternate days", "Tab Dolo 650 OD once weekly",
                                  "Tab Dolo 650 every 8 hours"])
def test_non_daily_frequency_is_not_read_as_daily(text):
    assert parse_line(text, 0.99)["frequency"] is None


def test_unit_conversion_and_missing_dose(client):
    grams = confirm(client, med("paracetamol", times=2, amount=1, unit="g"))
    assert safety(client, grams)["daily_exposure"][0]["total_mg_per_day"] == 2000
    report = safety(client, confirm(client, med("Dolo 650", prescribed_dose=None)))
    assert report["daily_exposure"][0]["total_mg_per_day"] is None
    assert "incomplete_dose_data" in types(report)


def test_unsupported_interaction_is_not_reassurance(client):
    records = confirm(client, med("Ecosprin 75", times=1),
                      med("Metexample", active_ingredients=[{"name": "metformin", "strength_mg": 500}]))
    report = safety(client, records)
    assert ["aspirin", "metformin"] in report["unchecked_ingredient_pairs"]
    assert report["assessment_complete"] is False and report["status"] != "no_supported_findings"


def test_single_medicine_without_limit_is_incomplete_not_clear(client):
    report = safety(client, confirm(client, med("Ecosprin 75", times=1)))
    assert report["status"] == "incomplete" and report["findings"] == []


def test_combination_product_limit_and_applicability(client):
    records = confirm(client, med("Combiflam", times=4))
    assert "product_dose_above_reference" in types(safety(client, records, age_years=30, weight_kg=60))
    assert "product_limit_not_checked" in types(safety(client, records, age_years=10, weight_kg=30))


def test_catalog_entries_are_complete():
    for entry in load("medicines")["medicines"]:
        for key in ("generic_name", "dosage_form", "verification_status", "last_updated", "aliases"):
            assert key in entry
        assert entry["source"]["url"].startswith("https://")
        assert all(i["strength_mg"] > 0 for i in entry["ingredients"])


def test_auth_required_everywhere(client):
    client.headers.pop("Authorization")
    calls = [("post", URL), ("post", "/api/v1/medicines/confirm"), ("post", "/api/v1/safety/check"),
             ("post", "/api/v1/schedule/generate"), ("get", "/api/v1/prescriptions/x/image"),
             ("get", "/api/v1/prescriptions/x/crops/L0"), ("delete", "/api/v1/patients/me")]
    for method, url in calls:
        assert client.request(method, url, json={} if method == "post" else None).status_code in (401, 422), url
    for method, url in calls[4:]:
        assert client.request(method, url).status_code == 401
    assert client.get("/api/v1/prescriptions/x", headers={"Authorization": "Bearer wrong"}).status_code == 401


def test_signup_key(client, monkeypatch):
    monkeypatch.setenv("MEDIGUARD_SIGNUP_KEY", "demo-signup")
    assert client.post("/api/v1/patients").status_code == 401
    assert client.post("/api/v1/patients", headers={"X-Signup-Key": "demo-signup"}).status_code == 201


@needs_ocr
def test_other_patient_cannot_access(client):
    data = upload(client, RX1, RX2).json()["data"]
    records = confirm(client, med("Dolo 650"))
    pid, draft = data["prescriptions"][0]["prescription_id"], data["medicines"][0]
    other = {"Authorization": "Bearer " + client.post("/api/v1/patients").json()["data"]["token"]}
    for url in (f"/api/v1/prescriptions/{pid}", data["prescriptions"][0]["image_url"], draft["crop_url"]):
        assert client.get(url, headers=other).status_code == 404
    assert client.post("/api/v1/safety/check", json={"medicines": records}, headers=other).status_code == 404
    steal = client.post("/api/v1/medicines/confirm", json={"confirmed": True, "medicines": [fields(draft)]}, headers=other)
    assert steal.status_code == 404
    assert client.delete(f"/api/v1/prescriptions/{pid}", headers=other).status_code == 404


@needs_ocr
def test_deletion_and_encryption(client):
    data = upload(client, RX1, RX2).json()["data"]
    drafts = data["medicines"]
    records = client.post("/api/v1/medicines/confirm",
                          json={"confirmed": True, "medicines": [fields(d) for d in drafts]}).json()["data"]["medicines"]
    raw_db = store.db_path().read_bytes()
    assert b"Dolo" not in raw_db and RX1[:64] not in raw_db
    pid = data["prescriptions"][0]["prescription_id"]
    assert client.delete(f"/api/v1/prescriptions/{pid}").status_code == 200
    assert client.get(data["prescriptions"][0]["image_url"]).status_code == 404
    gone = next(r for r in records if r["source_prescription"]["prescription_id"] == pid)
    kept = next(r for r in records if r["source_prescription"]["prescription_id"] != pid)
    assert client.delete(f"/api/v1/medicines/{gone['medicine_id']}").status_code == 404
    assert client.delete(f"/api/v1/medicines/{kept['medicine_id']}").status_code == 200
    assert client.delete("/api/v1/patients/me").status_code == 200
    assert client.delete("/api/v1/patients/me").status_code == 401


def test_internal_errors_do_not_log_data(client, monkeypatch, caplog):
    def boom(*_):
        raise RuntimeError("SECRET-MEDICAL-DATA")
    monkeypatch.setattr("services.medicines.confirm", boom)
    with caplog.at_level(logging.ERROR):
        r = client.post("/api/v1/medicines/confirm", json={"confirmed": True, "medicines": [med("Dolo 650")]})
    assert r.status_code == 500 and r.json()["success"] is False
    assert "SECRET-MEDICAL-DATA" not in caplog.text + r.text


class Fake:
    name = "fake"

    def transcribe(self, image):
        return [{"text": "Tab Dolo 650 1 tab BD", "legible": True},
                {"text": "Tab Dolo [?] 1-0-1", "legible": False},
                {"text": "Unfamiliarol", "legible": True}]


@needs_ocr
def test_vision_results_stay_uncertain(client, monkeypatch):
    monkeypatch.setattr(vision, "get_provider", lambda: Fake())
    meds = upload(client, blank(), blank(), use_vision="true").json()["data"]["prescriptions"][0]["medicines"]
    assert len(meds) == 3 and all(m["confirmation_required"] and m["confidence"] is None for m in meds)
    assert "strength" in meds[0]["uncertain_fields"] and meds[0]["strength"] is None
    assert meds[1]["active_ingredients"] == [] and meds[1]["frequency"] is None


@needs_ocr
def test_missing_vision_credentials(client):
    r = upload(client, RX1, RX2, use_vision="true")
    assert r.status_code == 200
    assert any("not configured" in w for w in r.json()["data"]["prescriptions"][0]["warnings"])


def test_vision_provider_request_and_failures():
    seen = {}

    def reply(request):
        seen.update(json.loads(request.content))
        text = json.dumps({"lines": [{"text": "Tab X", "legible": True}]})
        return httpx.Response(200, json={"stop_reason": "end_turn", "content": [{"type": "text", "text": text}]})

    ok_provider = vision.AnthropicProvider("k", "m", httpx.MockTransport(reply))
    assert ok_provider.transcribe(RX1) == [{"text": "Tab X", "legible": True}]
    assert seen["output_config"]["format"]["type"] == "json_schema"
    bad = vision.AnthropicProvider("k", "m", httpx.MockTransport(lambda _: httpx.Response(401)))
    with pytest.raises(vision.VisionError):
        bad.transcribe(RX1)


def test_unknown_brand_strength_does_not_hide_dose():
    assert parse_line("Tab Zyqorin 10 1 tab HS", 0.99)["prescribed_dose"] == {"amount": 1.0, "unit": "tablet"}


@needs_ocr
def test_table_prescription_extracts_medicine_rows_and_dosage():
    raw = (FIXTURES / "sample_table_prescription.png").read_bytes()
    lines = ocr.read_lines(raw)
    for number, line in enumerate(lines):
        line["line_id"] = f"L{number}"
    drafts, unparsed = extract(lines)

    assert [m["brand_name"] for m in drafts] == [
        "Expectorant", "Paracetamol", "Anti-biotic", "Vitamin C", "Vitamin D"
    ]
    # Patient/doctor metadata and purpose-column text must not be presented as
    # unrecognized medicine instructions when the table is successfully detected.
    assert unparsed == []
    vitamin_c = next(m for m in drafts if m["brand_name"] == "Vitamin C")
    assert vitamin_c["prescribed_dose"] == {"amount": 500.0, "unit": "mg"}
    assert vitamin_c["frequency"]["times_per_day"] == 1
    vitamin_d = next(m for m in drafts if m["brand_name"] == "Vitamin D")
    assert vitamin_d["prescribed_dose"] == {"amount": 1.0, "unit": "tablet"}
    # "Every 4 hours" is deliberately not converted into a guessed daily frequency.
    paracetamol = next(m for m in drafts if m["brand_name"] == "Paracetamol")
    assert paracetamol["frequency"] is None
    assert "unsupported_frequency" in paracetamol["uncertain_fields"]

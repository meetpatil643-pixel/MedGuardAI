from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import Response

from api import responses as out
from api.auth import current_patient, register
from api.schemas import ConfirmRequest, SafetyRequest, ScheduleRequest
from database import store
from prescription_engine import ocr
from safety_engine import check
from services import medicines, prescriptions, schedule
from services.responses import ApiError, ok

router = APIRouter(prefix="/api/v1")
Patient = Depends(current_patient)


@router.post("/patients", status_code=201, responses=out.doc(out.Registration, 201))
def create_patient(registration: dict = Depends(register)):
    return ok(registration, status=201)


@router.delete("/patients/me")
def delete_me(owner: str = Patient):
    store.delete_patient(owner)
    return ok({"deleted": True})


@router.post("/prescriptions/analyze", responses=out.doc(out.Batch))
def analyze(owner: str = Patient, files: list[UploadFile] = File(default=[]),
            file: UploadFile | None = File(None), use_vision: bool = Form(False)):
    """Send 2-4 images as repeated `files`, or one image as `file` (returns a single Prescription)."""
    if file is None and not files:
        raise ApiError(422, "validation_error", "No image uploaded")
    if (file is None) == (not files) or (file is None and not 2 <= len(files) <= 4):
        raise ApiError(422, "invalid_image_count", "Send 2 to 4 images as 'files', or exactly one as 'file'")
    uploads = [file] if file else files
    loaded = [(u.filename, u.file.read(prescriptions.MAX_BYTES + 1)) for u in uploads]
    results = prescriptions.analyze(owner, loaded, use_vision)
    return ok(results[0] if file else prescriptions.consolidate(results))


@router.get("/prescriptions/{prescription_id}", responses=out.doc(out.Prescription))
def get_prescription(prescription_id: str, owner: str = Patient):
    return ok(medicines.get_prescription(owner, prescription_id))


def _image(owner: str, prescription_id: str) -> bytes:
    raw = store.get_bytes(owner, "image", prescription_id)
    if raw is None:
        raise ApiError(404, "prescription_not_found", "Unknown prescription_id")
    return raw


@router.get("/prescriptions/{prescription_id}/image", response_class=Response)
def original_image(prescription_id: str, owner: str = Patient):
    raw = _image(owner, prescription_id)
    return Response(raw, media_type="image/png" if raw.startswith(b"\x89PNG") else "image/jpeg")


@router.get("/prescriptions/{prescription_id}/crops/{line_id}", response_class=Response)
def crop(prescription_id: str, line_id: str, owner: str = Patient):
    record = medicines.get_prescription(owner, prescription_id)
    line = next((l for l in record["lines"] if l["line_id"] == line_id), None)
    if line is None:
        raise ApiError(404, "crop_not_found", "Unknown line_id")
    return Response(ocr.crop_png(_image(owner, prescription_id), line["bbox"]), media_type="image/png")


@router.delete("/prescriptions/{prescription_id}")
def delete_prescription(prescription_id: str, owner: str = Patient):
    prescriptions.delete_prescription(owner, prescription_id)
    return ok({"deleted": True})


@router.post("/medicines/confirm", status_code=201, responses=out.doc(out.ConfirmResult, 201))
def confirm(req: ConfirmRequest, owner: str = Patient):
    return ok({"medicines": medicines.confirm(owner, req)}, status=201)


@router.delete("/medicines/{medicine_id}")
def delete_medicine(medicine_id: str, owner: str = Patient):
    prescriptions.delete_medicine(owner, medicine_id)
    return ok({"deleted": True})


@router.post("/safety/check", responses=out.doc(out.SafetyReport))
def safety(req: SafetyRequest, owner: str = Patient):
    records = medicines.load_confirmed(owner, [m.medicine_id for m in req.medicines])
    unconfirmed, unread = medicines.coverage(owner, records, req.prescription_ids)
    return ok(check.check(records, req.patient.model_dump(), unconfirmed, unread))


@router.post("/schedule/generate", responses=out.doc(out.ScheduleOut))
def generate(req: ScheduleRequest, owner: str = Patient):
    records = medicines.load_confirmed(owner, [m.medicine_id for m in req.medicines])
    return ok(schedule.build(records, req.start_date))

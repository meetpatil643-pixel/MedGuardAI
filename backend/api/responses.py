"""Response shapes for Android. Used for the OpenAPI docs and validated in tests."""
from typing import Generic, Literal, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class Error(BaseModel):
    code: str
    message: str
    details: list[dict]


class Envelope(BaseModel, Generic[T]):
    success: bool
    data: T | None
    error: Error | None


class Source(BaseModel):
    title: str
    url: str | None


class IngredientOut(BaseModel):
    name: str
    strength_mg: float | None


class DoseOut(BaseModel):
    amount: float
    unit: str


class FrequencyOut(BaseModel):
    times_per_day: int | None
    timing: list[str]
    as_needed: bool


class DurationOut(BaseModel):
    days: int


class SourcePrescription(BaseModel):
    prescription_id: str | None
    filename: str | None


class Evidence(BaseModel):
    bbox: list[int]
    confidence: float


class MedicineBase(BaseModel):
    brand_name: str | None
    match_type: Literal["brand", "generic", "user_entered", "unmapped"]
    active_ingredients: list[IngredientOut]
    mapping_source: Source | None
    strength: str | None
    prescribed_dose: DoseOut | None
    frequency: FrequencyOut | None
    duration: DurationOut | None
    food_instruction: str | None
    confidence: float | None
    uncertain_fields: list[str]
    confirmation_required: bool
    source_prescription: SourcePrescription


class Draft(MedicineBase):
    draft_id: str
    source_text: str
    line_id: str | None
    bbox: list[int] | None
    field_evidence: dict[str, Evidence]
    extraction_engine: Literal["tesseract", "vision"]
    crop_url: str | None


class Confirmed(MedicineBase):
    medicine_id: str
    draft_id: str | None
    conflicts: list[str]
    generic_name: str | None = None
    dosage_form: str | None = None
    verification_status: str | None = None
    last_updated: str | None = None
    max_units_per_day: dict | None = None


class UnparsedLine(BaseModel):
    line_id: str
    text: str
    confidence: float
    bbox: list[int]
    crop_url: str


class Prescription(BaseModel):
    prescription_id: str
    batch_id: str
    filename: str
    image_url: str
    image_width: int
    image_height: int
    raw_text: list[str]
    medicines: list[Draft]
    unparsed_lines: list[UnparsedLine]
    warnings: list[str]


class Batch(BaseModel):
    batch_id: str
    prescriptions: list[Prescription]
    medicines: list[Draft]
    duplicate_candidates: list[dict]
    warnings: list[str]


class ConfirmResult(BaseModel):
    medicines: list[Confirmed]


class MedicineMention(BaseModel):
    medicine_id: str | None
    brand_name: str | None


class Finding(BaseModel):
    finding_type: str
    severity: Literal["not_assessed", "not_graded"]
    medicines_involved: list[MedicineMention]
    explanation: str
    evidence_source: Source | list[Source | None] | None
    recommended_action: str
    requires_professional_review: bool


class Exposure(BaseModel):
    ingredient: str
    complete: bool
    total_mg_per_day: float | None
    known_subtotal_mg_per_day: float
    missing: list[dict]
    limit_check: str
    limit: dict | None


class SafetyReport(BaseModel):
    status: Literal["needs_review", "incomplete", "no_supported_findings"]
    assessment_complete: bool
    not_assessed: list[str]
    findings: list[Finding]
    daily_exposure: list[Exposure]
    unchecked_ingredient_pairs: list[list[str]]
    limitations: list[str]


class ScheduleOut(BaseModel):
    slots: list[dict]
    timing_not_specified: list[dict]
    as_needed: list[dict]
    needs_confirmation: list[dict]
    disclaimer: str


class Registration(BaseModel):
    patient_id: str
    token: str


def doc(model, status: int = 200) -> dict:
    return {status: {"model": Envelope[model]}, 401: {"model": Envelope[None]}, 422: {"model": Envelope[None]}}

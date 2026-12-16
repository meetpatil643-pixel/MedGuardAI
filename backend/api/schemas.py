from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Slot = Literal["morning", "afternoon", "evening", "night"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)


class Dose(Strict):
    amount: float = Field(gt=0, le=10000)
    unit: Literal["tablet", "capsule", "mg", "g", "mcg", "ml"]


class Frequency(Strict):
    times_per_day: int | None = Field(None, ge=1, le=24)
    timing: list[Slot] = []
    as_needed: bool = False

    @model_validator(mode="after")
    def consistent(self):
        if self.times_per_day is None and not self.as_needed:
            raise ValueError("times_per_day is required unless as_needed is true")
        if len(set(self.timing)) != len(self.timing):
            raise ValueError("timing must not repeat a slot")
        if self.timing and len(self.timing) != self.times_per_day:
            raise ValueError("number of timing slots must equal times_per_day")
        return self


class Duration(Strict):
    days: int = Field(ge=1, le=3650)


class Ingredient(Strict):
    name: str = Field(min_length=2, max_length=80)
    strength_mg: float | None = Field(None, gt=0, le=10000)


class ConfirmMedicine(Strict):
    brand_name: str = Field(min_length=2, max_length=100)
    # Only used when the brand is not in the dataset; stored as unverified.
    active_ingredients: list[Ingredient] = Field(default=[], max_length=10)
    strength: str | None = Field(None, max_length=50)
    prescribed_dose: Dose | None = None
    frequency: Frequency | None = None
    duration: Duration | None = None
    food_instruction: Literal["before_food", "after_food"] | None = None
    prescription_id: str | None = Field(None, max_length=64)
    draft_id: str | None = Field(None, max_length=64)


class ConfirmRequest(Strict):
    confirmed: Literal[True]
    prescription_id: str | None = None
    medicines: list[ConfirmMedicine] = Field(default=[], max_length=60)
    rejected_draft_ids: list[str] = Field(default=[], max_length=100)

    @model_validator(mode="after")
    def something_to_do(self):
        if not self.medicines and not self.rejected_draft_ids:
            raise ValueError("provide medicines or rejected_draft_ids")
        return self


class MedicineRef(BaseModel):
    """Extra keys are ignored, so clients may post back whole records; the stored copy is used."""
    medicine_id: str


class Patient(Strict):
    age_years: float | None = Field(None, ge=0, le=130)
    weight_kg: float | None = Field(None, gt=0, le=500)


class SafetyRequest(Strict):
    medicines: list[MedicineRef] = Field(min_length=1, max_length=60)
    patient: Patient = Patient()
    prescription_ids: list[str] = Field(default=[], max_length=20)


class ScheduleRequest(Strict):
    medicines: list[MedicineRef] = Field(min_length=1, max_length=60)
    start_date: date | None = None

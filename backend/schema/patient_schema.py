# schema/patient_schema.py — Patient, Appointment, MedicalRecord, Vitals
from pydantic import BaseModel, ConfigDict, model_validator, field_serializer
from typing import Optional
from datetime import datetime, date as DateType
import uuid

from models.enums import (
    GenderEnum, BloodGroupEnum,
    AppointmentStatusEnum, AppointmentTypeEnum,
)
from models.models import Vital


# ── Patient ───────────────────────────────────────────────────────────────────
# hospital_id intentionally NOT here — comes from QueryScope in the route

class PatientCreate(BaseModel):
    name:              str
    date_of_birth:     Optional[DateType]       = None
    gender:            Optional[GenderEnum]     = None
    blood_group:       Optional[BloodGroupEnum] = None
    phone:             Optional[str]            = None
    emergency_contact: Optional[str]            = None
    address:           Optional[str]            = None
    allergies:         Optional[str]            = None
    notes:             Optional[str]            = None
    patient_code:      Optional[str]            = None   # set by server
    model_config = ConfigDict(from_attributes=True)


class PatientUpdate(BaseModel):
    name:              Optional[str]            = None
    date_of_birth:     Optional[DateType]       = None   # ← frontend sends this now
    gender:            Optional[GenderEnum]     = None
    blood_group:       Optional[BloodGroupEnum] = None
    phone:             Optional[str]            = None
    emergency_contact: Optional[str]            = None
    address:           Optional[str]            = None
    allergies:         Optional[str]            = None
    notes:             Optional[str]            = None
    is_active:         Optional[bool]           = None
    model_config = ConfigDict(from_attributes=True)


class PatientRead(BaseModel):
    id:                uuid.UUID
    hospital_id:       uuid.UUID
    patient_code:      Optional[str]            = None
    name:              str
    date_of_birth:     Optional[DateType]       = None
    age:               Optional[int]            = None
    gender:            Optional[str]            = None   # use str, not enum, for safe serialization
    blood_group:       Optional[str]            = None
    phone:             Optional[str]            = None
    emergency_contact: Optional[str]            = None
    address:           Optional[str]            = None
    allergies:         Optional[str]            = None
    notes:             Optional[str]            = None
    is_active:         bool
    model_config = ConfigDict(from_attributes=True)

    # ── Always serialize date as ISO string, never as Python date object ──
    @field_serializer("date_of_birth")
    def serialize_dob(self, v: Optional[DateType]) -> Optional[str]:
        return v.isoformat() if v else None

    @model_validator(mode="after")
    def compute_age(self) -> "PatientRead":
        if self.date_of_birth is not None:
            today = DateType.today()
            dob   = self.date_of_birth
            self.age = (
                today.year - dob.year
                - ((today.month, today.day) < (dob.month, dob.day))
            )
        return self


# ── Appointment ───────────────────────────────────────────────────────────────
# hospital_id intentionally NOT here — comes from QueryScope in the route
class AppointmentCreate(BaseModel):
    patient_id:         uuid.UUID
    doctor_id:          uuid.UUID
    scheduled_at:       datetime
    type:               AppointmentTypeEnum      = AppointmentTypeEnum.in_person
    reason:             Optional[str]            = None
    notes:              Optional[str]            = None
    duration_minutes:   Optional[int]            = None
    appointment_number: Optional[str]            = None   # set by server
    model_config = ConfigDict(from_attributes=True)

class AppointmentRead(BaseModel):
    id:                 uuid.UUID
    hospital_id:        uuid.UUID
    patient_id:         uuid.UUID
    doctor_id:          Optional[uuid.UUID]      = None
    scheduled_at:       datetime
    type:               AppointmentTypeEnum
    reason:             Optional[str]            = None
    notes:              Optional[str]            = None
    duration_minutes:   Optional[int]            = None
    appointment_number: Optional[str]            = None
    status:             AppointmentStatusEnum
    model_config = ConfigDict(from_attributes=True)


# ── Medical Record ────────────────────────────────────────────────────────────
class MedicalRecordCreate(BaseModel):
    patient_id:     uuid.UUID
    doctor_id:      Optional[uuid.UUID] = None
    appointment_id: Optional[uuid.UUID] = None
    diagnosis:      Optional[str]       = None
    treatment:      Optional[str]       = None
    notes:          Optional[str]       = None
    follow_up_date: Optional[DateType]  = None
    model_config = ConfigDict(from_attributes=True)

class MedicalRecordRead(BaseModel):
    id:             uuid.UUID
    hospital_id:    uuid.UUID
    patient_id:     uuid.UUID
    doctor_id:      Optional[uuid.UUID] = None
    appointment_id: Optional[uuid.UUID] = None
    diagnosis:      Optional[str]       = None
    treatment:      Optional[str]       = None
    notes:          Optional[str]       = None
    follow_up_date: Optional[DateType]  = None
    created_at:     Optional[datetime]  = None
    model_config = ConfigDict(from_attributes=True)


# ── Vitals ────────────────────────────────────────────────────────────────────
class VitalCreate(BaseModel):
    appointment_id:    Optional[uuid.UUID] = None
    measured_at:       str                  # ISO "YYYY-MM-DDTHH:MM:SS"
    blood_pressure:    Optional[str]        = None
    temperature:       Optional[float]      = None
    heart_rate:        Optional[float]      = None
    oxygen_saturation: Optional[float]      = None
    weight:            Optional[float]      = None
    height:            Optional[float]      = None
    bmi:               Optional[float]      = None
    notes:             Optional[str]        = None

class VitalUpdate(BaseModel):
    appointment_id:    Optional[uuid.UUID] = None
    measured_at:       Optional[str]        = None
    blood_pressure:    Optional[str]        = None
    temperature:       Optional[float]      = None
    heart_rate:        Optional[float]      = None
    oxygen_saturation: Optional[float]      = None
    weight:            Optional[float]      = None
    height:            Optional[float]      = None
    bmi:               Optional[float]      = None
    notes:             Optional[str]        = None


def _serialize_vital(v: Vital) -> dict:
    return {
        "id":                str(v.id),
        "patient_id":        str(v.patient_id),
        "hospital_id":       str(v.hospital_id),
        "appointment_id":    str(v.appointment_id) if v.appointment_id else None,
        "measured_at":       v.measured_at.isoformat() if v.measured_at else None,
        "blood_pressure":    v.blood_pressure,
        "temperature":       v.temperature,
        "heart_rate":        v.heart_rate,
        "oxygen_saturation": v.oxygen_saturation,
        "weight":            v.weight,
        "height":            v.height,
        "bmi":               v.bmi,
        "notes":             v.notes,
        "created_at":        v.created_at.isoformat() if v.created_at else None,
    }
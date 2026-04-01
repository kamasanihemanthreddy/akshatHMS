# schema/lab_records.py
from pydantic import BaseModel, ConfigDict
from typing import Optional
from datetime import datetime
import uuid

from models.enums import LabTestTypeEnum


class LabRecordCreate(BaseModel):
    patient_id:     uuid.UUID
    test_type:      LabTestTypeEnum
    collected_at:   datetime
    result:         Optional[str]       = None
    doctor_id:      Optional[uuid.UUID] = None
    appointment_id: Optional[uuid.UUID] = None
    # hospital_id comes from QueryScope — not sent by client


class LabRecordUpdate(BaseModel):
    test_type:      Optional[LabTestTypeEnum] = None
    collected_at:   Optional[datetime]        = None
    result:         Optional[str]             = None
    doctor_id:      Optional[uuid.UUID]       = None
    appointment_id: Optional[uuid.UUID]       = None


class LabRecordOut(BaseModel):
    id:             uuid.UUID
    hospital_id:    uuid.UUID              # ← added
    patient_id:     uuid.UUID
    doctor_id:      Optional[uuid.UUID]    = None
    appointment_id: Optional[uuid.UUID]    = None
    test_type:      LabTestTypeEnum
    result:         Optional[str]          = None
    report_url:     Optional[str]          = None
    file_name:      Optional[str]          = None
    mime_type:      Optional[str]          = None
    file_size:      Optional[int]          = None
    collected_at:   Optional[datetime]     = None
    reported_at:    Optional[datetime]     = None
    created_at:     Optional[datetime]     = None
    updated_at:     Optional[datetime]     = None

    model_config = ConfigDict(from_attributes=True)
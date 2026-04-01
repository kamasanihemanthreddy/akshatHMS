# schema/doctor_schema.py — Doctor, DoctorSchedule
from pydantic import BaseModel, ConfigDict, field_serializer
from typing import Optional
from datetime import time
import uuid

from models.models import DoctorSchedule


# ── Doctor ────────────────────────────────────────────────────────────────────
# hospital_id intentionally NOT here — comes from QueryScope in the route
class DoctorCreate(BaseModel):
    name:             str
    specialization:   Optional[str]       = None
    qualification:    Optional[str]       = None
    department_id:    Optional[uuid.UUID] = None
    phone:            Optional[str]       = None
    email:            Optional[str]       = None
    consultation_fee: Optional[float]     = None
    doctor_code:      Optional[str]       = None   # set by server
    model_config = ConfigDict(from_attributes=True)

class DoctorUpdate(BaseModel):
    name:             Optional[str]       = None
    specialization:   Optional[str]       = None
    qualification:    Optional[str]       = None
    department_id:    Optional[uuid.UUID] = None
    phone:            Optional[str]       = None
    email:            Optional[str]       = None
    consultation_fee: Optional[float]     = None
    is_active:        Optional[bool]      = None
    model_config = ConfigDict(from_attributes=True)

class DoctorRead(BaseModel):
    id:               uuid.UUID
    hospital_id:      uuid.UUID
    doctor_code:      Optional[str]       = None
    name:             str
    specialization:   Optional[str]       = None
    qualification:    Optional[str]       = None
    department_id:    Optional[uuid.UUID] = None
    department_name:  Optional[str]       = None   # populated manually in route
    phone:            Optional[str]       = None
    email:            Optional[str]       = None
    consultation_fee: Optional[float]     = None
    is_active:        bool
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


# ── DoctorSchedule ────────────────────────────────────────────────────────────
class DoctorScheduleCreate(BaseModel):
    doctor_id:        uuid.UUID
    day_of_week:      int               # 0=Mon … 6=Sun
    start_time:       Optional[time]    = None
    end_time:         Optional[time]    = None
    break_start:      Optional[time]    = None
    break_end:        Optional[time]    = None
    interval_minutes: Optional[int]     = 15
    max_patients:     Optional[int]     = None
    model_config = ConfigDict(from_attributes=True)

    @field_serializer("start_time", "end_time", "break_start", "break_end")
    def serialize_time(self, v: time | None):
        return v.isoformat() if v else None


class ScheduleCreate(BaseModel):
    doctor_id:        uuid.UUID
    day_of_week:      int
    start_time:       str               # "HH:MM"
    end_time:         str               # "HH:MM"
    break_start:      Optional[str]     = None
    break_end:        Optional[str]     = None
    interval_minutes: int               = 15
    max_patients:     Optional[int]     = None
    is_active:        bool              = True

class ScheduleUpdate(BaseModel):
    day_of_week:      Optional[int]     = None
    start_time:       Optional[str]     = None
    end_time:         Optional[str]     = None
    break_start:      Optional[str]     = None
    break_end:        Optional[str]     = None
    interval_minutes: Optional[int]     = None
    max_patients:     Optional[int]     = None
    is_active:        Optional[bool]    = None

class ScheduleRead(BaseModel):
    id:               uuid.UUID
    hospital_id:      uuid.UUID
    doctor_id:        uuid.UUID
    doctor_name:      Optional[str]     = None
    day_of_week:      int
    start_time:       Optional[str]     = None
    end_time:         Optional[str]     = None
    break_start:      Optional[str]     = None
    break_end:        Optional[str]     = None
    interval_minutes: int
    max_patients:     Optional[int]     = None
    is_active:        bool

    model_config = ConfigDict(from_attributes=True)

    @classmethod
    def from_orm_with_doctor(cls, obj: DoctorSchedule) -> dict:
        return {
            "id":               str(obj.id),
            "hospital_id":      str(obj.hospital_id),
            "doctor_id":        str(obj.doctor_id),
            "doctor_name":      obj.doctor.name if obj.doctor else None,
            "day_of_week":      obj.day_of_week,
            "start_time":       obj.start_time.strftime("%H:%M")  if obj.start_time  else None,
            "end_time":         obj.end_time.strftime("%H:%M")    if obj.end_time    else None,
            "break_start":      obj.break_start.strftime("%H:%M") if obj.break_start else None,
            "break_end":        obj.break_end.strftime("%H:%M")   if obj.break_end   else None,
            "interval_minutes": obj.interval_minutes,
            "max_patients":     obj.max_patients,
            "is_active":        obj.is_active,
        }
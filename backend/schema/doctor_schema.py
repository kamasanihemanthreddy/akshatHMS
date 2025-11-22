from pydantic import BaseModel, ConfigDict, field_serializer
from typing import Optional
from enum import Enum
from dataclasses import dataclass
from datetime import datetime, time 
import uuid


class DoctorCreate(BaseModel):

    name:str
    specialization:str
    department_id:uuid.UUID
    phone:str
    email:str
    doctor_code:str

    model_config = ConfigDict(from_attributes=True)

class DoctorRead(BaseModel):
    id:uuid.UUID
    name:str
    specialization:Optional[str]
    department_id:Optional[uuid.UUID]
    phone:Optional[str]
    email:Optional[str]
    doctor_code:str

    model_config = ConfigDict(from_attributes=True)

class DoctorScheduleCreate(BaseModel):
    doctor_id:uuid.UUID
    day_of_week:str
    start_time:Optional[time]
    end_time:Optional[time]
    break_start:Optional[time]
    break_end:Optional[time]

    model_config = ConfigDict(from_attributes=True)

    @field_serializer('start_time', 'end_time','break_start','break_end')
    def serialize_time_to_iso(self, dt: time):
        """Converts a datetime.time object to an ISO 8601 formatted string."""
        return dt.isoformat()
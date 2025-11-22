from pydantic import BaseModel, ConfigDict
from typing import Optional
from enum import Enum
from dataclasses import dataclass
from datetime import datetime
import uuid






class PatientRead(BaseModel):
    id: uuid.UUID
    patient_code: Optional[str]
    name: str
    blood_group:Optional[str]
    gender: str
    phone: str
    address: str
    emergency_contact:str

    model_config = ConfigDict(from_attributes=True)

class PatientCreate(BaseModel):
    name: str
    blood_group:Optional[str]
    gender: str
    phone: str
    address: str
    emergency_contact:str
    patient_code: str | None = None

    model_config = ConfigDict(from_attributes=True)

class AppointmentCreate(BaseModel):
    patient_id:uuid.UUID
    doctor_id:uuid.UUID
    reason:str
    scheduled_at:datetime
    appointment_number :str | None = None

class AppointmentRead(BaseModel):
    patient_id:uuid.UUID
    doctor_id:uuid.UUID
    reason:str
    scheduled_at:datetime

    model_config = ConfigDict(from_attributes=True)


class MedicalRecordCreate(BaseModel):

    patient_id: uuid.UUID
    doctor_id: uuid.UUID
    appointment_id: uuid.UUID
    diagnosis: Optional[str] 
    treatment: Optional[str]
    blood_pressure: Optional[str]
    temperature: Optional[float]
    heart_rate: Optional[int]
    oxygen_saturation: Optional[int]
    weight: Optional[float]
    height: Optional[float]
    
    model_config = ConfigDict(from_attributes=True)

class MedicalRecordRead(BaseModel):

    patient_id: uuid.UUID
    doctor_id: uuid.UUID
    appointment_id: uuid.UUID
    diagnosis: Optional[str] 
    treatment: Optional[str]
    blood_pressure: Optional[str]
    temperature: Optional[float]
    heart_rate: Optional[int]
    oxygen_saturation: Optional[int]
    weight: Optional[float]
    height: Optional[float]
    
    model_config = ConfigDict(from_attributes=True)
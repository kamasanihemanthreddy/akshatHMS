# utils/serializer.py
from models.models import Staff, Patient


def get_staff_user(staff: Staff) -> dict:
    return {
        "id":            str(staff.id),
        "hospital_id":   str(staff.hospital_id) if staff.hospital_id else None,
        "staff_code":    staff.staff_code,
        "name":          staff.name,
        "designation":   staff.designation,
        "phone":         staff.phone,
        "email":         staff.email,
        "shift":         staff.shift.value if staff.shift else None,
        "joined_at":     staff.joined_at.isoformat() if staff.joined_at else None,
        "is_active":     staff.is_active,
    }


def get_patient_user(patient: Patient) -> dict:
    return {
        "id":                str(patient.id),
        "hospital_id":       str(patient.hospital_id) if patient.hospital_id else None,
        "patient_code":      patient.patient_code,
        "name":              patient.name,
        "date_of_birth":     patient.date_of_birth.isoformat() if patient.date_of_birth else None,
        "gender":            patient.gender.value      if patient.gender      else None,
        "blood_group":       patient.blood_group.value if patient.blood_group else None,
        "phone":             patient.phone,
        "emergency_contact": patient.emergency_contact,
        "address":           patient.address,
        "allergies":         patient.allergies,
        "is_active":         patient.is_active,
    }
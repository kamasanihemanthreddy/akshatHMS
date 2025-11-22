from models.models import User,Staff, Patient

def get_staff_user(user: Staff):
    return {
        "full_name": user.full_name,
        "staff_id": user.staff_id,
        "phone_number": user.phone_number,
        "address": user.address,
        "status": user.status,
        "date_of_exit": user.date_of_exit.isoformat() if user.date_of_exit else None,
        "id": user.id
    }


def get_patient_user(user: Patient):
    return {
        "full_name": user.full_name,
        "staff_id": user.patient_id,
        "phone_number": user.phone_number,
        "bloog_group":user.blood_group,
        'gender':user.gender,
        "address": user.address,
        "status": user.status,
        "date_of_birth": user.date_of_birth.isoformat() if user.date_of_birth else None,
        "id": user.id
    }



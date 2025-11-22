# seed_data.py
import uuid
from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session

from database.database import SessionLocal, engine, Base
from models.models import (
    User, Role, Permission, UserRole, RolePermission,
    Patient, Doctor, Appointment, Vital,
    MedicalRecord, Prescription, LabRecord,
    Billing, Feedback
)
from models.enums import AppointmentStatusEnum, BillingStatusEnum   
from argon2 import PasswordHasher
ph = PasswordHasher()
# WARNING: drops all tables then recreates. Remove in production.
# Base.metadata.drop_all(bind=engine)
# Base.metadata.create_all(bind=engine)


def seed_data():
    db: Session = SessionLocal()
    now = datetime.now()

    try:
        # --------------------
        # Roles
        # --------------------
        roles_data = {
            "admin": {"id": uuid.uuid4(), "name": "Admin"},
            "doctor": {"id": uuid.uuid4(), "name": "Doctor"},
            "nurse": {"id": uuid.uuid4(), "name": "Nurse"},
            "receptionist": {"id": uuid.uuid4(), "name": "Receptionist"},
            "lab_technician": {"id": uuid.uuid4(), "name": "Lab Technician"},
        }
        roles = {}
        for key, r in roles_data.items():
            role = Role(id=r["id"], name=r["name"])
            db.add(role)
            roles[key] = role
        db.flush()  # populate role ids

        # --------------------
        # Permissions
        # --------------------
        perms_data = {
            "view_patient": {"id": uuid.uuid4(), "page": "patient", "action": "view"},
            "edit_patient": {"id": uuid.uuid4(), "page": "patient", "action": "edit"},
            "book_appointment": {"id": uuid.uuid4(), "page": "appointment", "action": "create"},
            "add_vital": {"id": uuid.uuid4(), "page": "vital", "action": "create"},
            "create_record": {"id": uuid.uuid4(), "page": "medical_record", "action": "create"},
            "view_lab": {"id": uuid.uuid4(), "page": "lab", "action": "view"},
            "manage_billing": {"id": uuid.uuid4(), "page": "billing", "action": "manage"},
        }
        permissions = {}
        for key, p in perms_data.items():
            perm = Permission(id=p["id"], page=p["page"], action=p["action"])
            db.add(perm)
            permissions[key] = perm
        db.flush()

        # --------------------
        # Map Role -> Permission (use RolePermission model)
        # --------------------
        role_permission_map = {
            "admin": list(permissions.values()),
            "doctor": [permissions["view_patient"], permissions["add_vital"], permissions["create_record"], permissions["view_lab"]],
            "nurse": [permissions["view_patient"], permissions["add_vital"]],
            "receptionist": [permissions["view_patient"], permissions["book_appointment"], permissions["manage_billing"]],
            "lab_technician": [permissions["view_lab"]],
        }
        for role_key, perms in role_permission_map.items():
            role = roles[role_key]
            for perm in perms:
                rp = RolePermission(id=uuid.uuid4(), role_id=role.id, permission_id=perm.id)
                db.add(rp)
        db.flush()

        # --------------------
        # Users
        # --------------------
        # NOTE: use password_hash field if your User model uses that; change if your model uses `password`
        users_data = {
            "admin": {"id": uuid.uuid4(), "username": "admin1", "password_hash": "hashed_admin", "is_active": True},
            "doc1": {"id": uuid.uuid4(), "username": "dr_john", "password_hash": "hashed_pw", "is_active": True},
            "nurse1": {"id": uuid.uuid4(), "username": "nurse_amy", "password_hash": "hashed_pw", "is_active": True},
            "recept1": {"id": uuid.uuid4(), "username": "recept_mark", "password_hash": "hashed_pw", "is_active": True},
            "labtech1": {"id": uuid.uuid4(), "username": "lab_sam", "password_hash": "hashed_pw", "is_active": True},
        }
        users = {}
        for key, u in users_data.items():
            password = ph.hash(u['password_hash'])
            user = User(id=u["id"], username=u["username"], password_hash= password, is_active=u["is_active"])
            db.add(user)
            users[key] = user
        db.flush()

        # --------------------
        # Map User -> Role (use UserRole model)
        # --------------------
        user_role_map = {
            "admin": ["admin"],
            "doc1": ["doctor"],
            "nurse1": ["nurse"],
            "recept1": ["receptionist"],
            "labtech1": ["lab_technician"],
        }
        for uname, role_names in user_role_map.items():
            user = users[uname]
            for role_name in role_names:
                ur = UserRole(id=uuid.uuid4(), user_id=user.id, role_id=roles[role_name].id)
                db.add(ur)
        db.flush()

        # --------------------
        # Doctors & Patients
        # --------------------
        doctor1 = Doctor(id=uuid.uuid4(), user_id=users["doc1"].id, name="Dr John Doe", specialization="Cardiology", is_active=True)
        patient1 = Patient(id=uuid.uuid4(), name="Alice Smith", phone="9876500001", gender="F", is_active=True)
        patient2 = Patient(id=uuid.uuid4(), name="Bob Brown", phone="9876500002", gender="M", is_active=True)
        db.add_all([doctor1, patient1, patient2])
        db.flush()

        # --------------------
        # Appointment -> Vitals -> MedicalRecord -> Prescription -> Lab -> Billing -> Feedback
        # --------------------
        appt1 = Appointment(
            id=uuid.uuid4(),
            patient_id=patient1.id,
            doctor_id=doctor1.id,
            scheduled_at=now + timedelta(days=1),
            appointment_number="APT-1001",
            reason="Chest pain",
            status=AppointmentStatusEnum.scheduled if 'AppointmentStatusEnum' in globals() else "scheduled"
        )
        db.add(appt1)
        db.flush()

        vital1 = Vital(
            id=uuid.uuid4(),
            appointment_id=appt1.id,
            blood_pressure="120/80",
            temperature=98.6,
            heart_rate=72,
            oxygen_saturation=98,
            weight=65.0,
            height=165.0
        )
        db.add(vital1)

        record1 = MedicalRecord(
            id=uuid.uuid4(),
            patient_id=patient1.id,
            doctor_id=doctor1.id,
            appointment_id=appt1.id,
            diagnosis="Angina",
            treatment="Rest and medication",
            notes="Initial consult"
        )
        db.add(record1)
        db.flush()

        presc1 = Prescription(
            id=uuid.uuid4(),
            medical_record_id=record1.id,
            prescription_details="Aspirin 75mg daily"
        )
        db.add(presc1)

        lab1 = LabRecord(
            id=uuid.uuid4(),
            patient_id=patient1.id,
            doctor_id=doctor1.id,
            appointment_id=appt1.id,
            test_type="ECG",
            result="Normal",
            report_url="/reports/ecg_1001.pdf",
            collected_at=now
        )
        db.add(lab1)

        bill1 = Billing(
            id=uuid.uuid4(),
            patient_id=patient1.id,
            appointment_id=appt1.id,
            total_amount=2000.0,
            paid_amount=0.0,
            status=BillingStatusEnum.pending if 'BillingStatusEnum' in globals() else "pending"
        )
        db.add(bill1)

        feedback1 = Feedback(
            id=uuid.uuid4(),
            appointment_id=appt1.id,
            rating=5,
            comments="Great consultation, very detailed."
        )
        db.add(feedback1)

        db.commit()
        print("✅ Seed data inserted successfully!")

    except Exception as e:
        db.rollback()
        print("❌ Error seeding data:", e)
        raise

    finally:
        db.close()


if __name__ == "__main__":
    seed_data()

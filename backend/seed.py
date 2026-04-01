# backend/seed.py
# Run once:  python seed.py
# Safe to re-run — skips anything that already exists.
#
# Creates:
#   - 1 Organization, 2 Hospital branches
#   - Departments per hospital
#   - All roles + permissions
#   - Demo users with profiles (Doctor / Staff / Patient) linked
#   - Doctor schedules (Mon–Fri)
#   - Sample patients, appointments, vitals, medical records,
#     prescriptions, lab records, billing
#
# Test credentials printed at the end.

import uuid
from argon2 import PasswordHasher
from datetime import datetime, timezone, date, timedelta, time as time_type

from database.database import SessionLocal
from models.models import (
    Organization, Hospital, Department,
    User, UserHospital, UserRole,
    Role, Permission, RolePermission,
    Doctor, DoctorSchedule,
    Staff, Patient,
    Appointment, MedicalRecord, Prescription,
    Vital, LabRecord, Billing,
)
from models.enums import (
    ActionEnum, HospitalTypeEnum, ShiftEnum,
    GenderEnum, BloodGroupEnum,
    AppointmentStatusEnum, AppointmentTypeEnum,
    BillingStatusEnum, PaymentMethodEnum,
    LabTestTypeEnum,
)

ph = PasswordHasher()

# ─────────────────────────────────────────────────────────────────────────────
# Action shorthands
# ─────────────────────────────────────────────────────────────────────────────
ALL = [ActionEnum.view, ActionEnum.create, ActionEnum.edit, ActionEnum.delete]
V   = [ActionEnum.view]
VCE = [ActionEnum.view, ActionEnum.create, ActionEnum.edit]
VE  = [ActionEnum.view, ActionEnum.edit]
VD  = [ActionEnum.view, ActionEnum.delete]

# ─────────────────────────────────────────────────────────────────────────────
# All permissions
# ─────────────────────────────────────────────────────────────────────────────
PAGES: list[tuple[str, list[ActionEnum]]] = [
    ("dashboard_hms",         V),
    ("dashboard_appointment", V),
    ("dashboard_doctor",      V),
    ("dashboard_billing",     V),
    ("dashboard_pharmacy",    V),
    ("users",                 ALL),
    ("role",                  ALL),
    ("permission",            ALL),
    ("role_permission",       ALL),
    ("department",            ALL),
    ("patient",               ALL),
    ("doctor",                ALL),
    ("staff",                 ALL),
    ("schedule",              ALL),
    ("appointment",           ALL),
    ("vitals",                ALL),
    ("consultation",          ALL),
    ("lab",                   ALL),
    ("lab_record",            ALL),
    ("prescription",          ALL),
    ("billing",               ALL),
    ("appointment_notes",     ALL),
    ("medical_record",        ALL),
    ("rooms",                 ALL),
    ("beds",                  ALL),
    ("inventory",             ALL),
    ("orders",                ALL),
    ("medicine",              ALL),
    ("notification",          ALL),
    ("feedback",              ALL),
    ("billing_reports",       V),
    ("invoices",              ALL),
    ("payments",              ALL),
    ("reports",               V),
    ("insurance",             ALL),
    ("support_ticket",        ALL),
    ("audit_log",             VD),
    ("user_activity",         V),
    ("hospital",              ALL),
    ("organization",          ALL),
]

# ─────────────────────────────────────────────────────────────────────────────
# Role definitions
# ─────────────────────────────────────────────────────────────────────────────
ROLES: list[tuple[str, str, list[tuple[str, list[ActionEnum]]]]] = [

    ("super_admin", "Full access to everything", PAGES),

    ("admin", "Hospital branch administrator", [
        ("dashboard_hms",     V),
        ("users",             ALL),
        ("role",              VCE),
        ("department",        ALL),
        ("doctor",            ALL),
        ("staff",             ALL),
        ("patient",           ALL),
        ("schedule",          ALL),
        ("appointment",       ALL),
        ("vitals",            ALL),
        ("medical_record",    ALL),
        ("lab",               ALL),
        ("lab_record",        ALL),
        ("prescription",      ALL),
        ("billing",           ALL),
        ("invoices",          ALL),
        ("payments",          ALL),
        ("billing_reports",   V),
        ("rooms",             ALL),
        ("beds",              ALL),
        ("medicine",          ALL),
        ("inventory",         ALL),
        ("feedback",          ALL),
        ("notification",      ALL),
        ("audit_log",         VD),
        ("user_activity",     V),
        ("support_ticket",    ALL),
        ("reports",           V),
        ("organization",      V),
        ("hospital",          V),
    ]),

    ("doctor", "Doctor — clinical access", [
        ("dashboard_doctor",  V),
        ("appointment",       VCE),
        ("patient",           VCE),
        ("schedule",          ALL),
        ("medical_record",    VCE),
        ("vitals",            VCE),
        ("prescription",      VCE),
        ("lab",               V),
        ("lab_record",        V),
        ("consultation",      VCE),
        ("appointment_notes", ALL),
        ("feedback",          V),
        ("notification",      ALL),
    ]),

    ("nurse", "Nurse — bedside care", [
        ("dashboard_hms",     V),
        ("patient",           VCE),
        ("appointment",       V),
        ("vitals",            ALL),
        ("rooms",             VE),
        ("beds",              VE),
        ("medical_record",    V),
        ("lab",               V),
        ("lab_record",        V),
        ("notification",      ALL),
    ]),

    ("receptionist", "Receptionist — front desk", [
        ("dashboard_appointment", V),
        ("patient",           ALL),
        ("appointment",       ALL),
        ("billing",           VCE),
        ("invoices",          VCE),
        ("feedback",          V),
        ("notification",      ALL),
    ]),

    ("lab_tech", "Laboratory technician", [
        ("dashboard_hms",     V),
        ("lab",               ALL),
        ("lab_record",        ALL),
        ("patient",           V),
        ("appointment",       V),
        ("notification",      ALL),
    ]),

    ("pharmacist", "Pharmacist", [
        ("dashboard_pharmacy", V),
        ("prescription",      VCE),
        ("medicine",          ALL),
        ("inventory",         ALL),
        ("orders",            ALL),
        ("patient",           V),
        ("notification",      ALL),
    ]),

    ("billing_staff", "Billing staff", [
        ("dashboard_billing", V),
        ("billing",           ALL),
        ("invoices",          ALL),
        ("payments",          ALL),
        ("billing_reports",   V),
        ("patient",           V),
        ("appointment",       V),
        ("notification",      ALL),
    ]),
]

# ─────────────────────────────────────────────────────────────────────────────
# Org / Hospitals / Departments
# ─────────────────────────────────────────────────────────────────────────────
ORG_NAME = "Demo Healthcare Group"

HOSPITALS = [
    {
        "name":  "City General Hospital",
        "type":  HospitalTypeEnum.general,
        "city":  "Mumbai",
        "state": "Maharashtra",
        "phone": "+91 22 1234 5678",
        "email": "citygeneral@demohealthcare.com",
    },
    {
        "name":  "North Clinic",
        "type":  HospitalTypeEnum.clinic,
        "city":  "Pune",
        "state": "Maharashtra",
        "phone": "+91 20 9876 5432",
        "email": "northclinic@demohealthcare.com",
    },
]

DEPARTMENTS = [
    "General Medicine", "Cardiology", "Orthopedics",
    "Pediatrics", "Radiology", "Pathology / Lab",
    "Pharmacy", "Emergency",
]

# ─────────────────────────────────────────────────────────────────────────────
# Demo users
# (username, password, role_name, full_name, email, hosp_idx)
# hosp_idx: 0=City General, 1=North Clinic, None=no hospital (super_admin)
# ─────────────────────────────────────────────────────────────────────────────
DEMO_USERS: list[tuple[str, str, str, str, str, int | None]] = [
    ("superadmin",  "Admin@12345",   "super_admin",  "Super Administrator", "superadmin@demo.com",  None),
    ("admin1",      "Admin@12345",   "admin",        "Hospital Admin",      "admin1@demo.com",      0),
    ("doctor1",     "Doctor@12345",  "doctor",       "Dr. John Smith",      "doctor1@demo.com",     0),
    ("doctor2",     "Doctor@12345",  "doctor",       "Dr. Sarah Lane",      "doctor2@demo.com",     0),
    ("nurse1",      "Nurse@12345",   "nurse",        "Nurse Mary John",     "nurse1@demo.com",      0),
    ("nurse2",      "Nurse@12345",   "nurse",        "Nurse Alex Roy",      "nurse2@demo.com",      0),
    ("reception1",  "Recept@12345",  "receptionist", "Reception Desk",      "reception1@demo.com",  0),
    ("lab1",        "Lab@12345",     "lab_tech",     "Lab Tech One",        "lab1@demo.com",        0),
    ("pharmacist1", "Pharma@12345",  "pharmacist",   "Pharmacist One",      "pharmacist1@demo.com", 0),
    ("billing1",    "Billing@12345", "billing_staff","Billing Staff One",   "billing1@demo.com",    0),
    ("admin2",      "Admin@12345",   "admin",        "North Clinic Admin",  "admin2@demo.com",      1),
    ("doctor3",     "Doctor@12345",  "doctor",       "Dr. Priya Nair",      "doctor3@demo.com",     1),
    # Patient user — gets a Patient profile
    ("patient1",    "Patient@12345", "receptionist", "Rahul Kumar",         "patient1@demo.com",    0),
]

# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _get_or_create(db, model, filter_kwargs: dict, create_kwargs: dict = None):
    obj = db.query(model).filter_by(**filter_kwargs).first()
    created = False
    if not obj:
        obj = model(**(filter_kwargs | (create_kwargs or {})))
        db.add(obj)
        db.flush()
        created = True
    return obj, created


def _get_user(db, username: str) -> User | None:
    return db.query(User).filter(User.username == username).first()


def _get_role(db, name: str) -> Role | None:
    return db.query(Role).filter(Role.name == name).first()


def _next_seq(db, seq) -> int:
    return db.execute(seq.next_value()).scalar()


# ─────────────────────────────────────────────────────────────────────────────
# Main seed
# ─────────────────────────────────────────────────────────────────────────────

def seed():
    from models.models import (
        patient_seq, doctor_seq, staff_seq, appt_seq,
    )

    db = SessionLocal()
    try:
        print()
        print("── Seeding HMS ─────────────────────────────────────────────")

        # ── 1. Permissions ────────────────────────────────────────────────
        print("  [1/8] Syncing permissions…")
        perm_created = 0
        for page, actions in PAGES:
            for action in actions:
                p = db.query(Permission).filter_by(page=page, action=action).first()
                if not p:
                    db.add(Permission(page=page, action=action))
                    perm_created += 1
        db.flush()
        print(f"        {perm_created} new permissions created")

        # ── 2. Roles + assignments ────────────────────────────────────────
        print("  [2/8] Syncing roles…")
        for role_name, role_desc, role_pages in ROLES:
            role, _ = _get_or_create(db, Role, {"name": role_name}, {"description": role_desc})
            assigned = 0
            for page, actions in role_pages:
                for action in actions:
                    perm = db.query(Permission).filter_by(page=page, action=action).first()
                    if not perm:
                        continue
                    exists = db.query(RolePermission).filter_by(
                        role_id=role.id, permission_id=perm.id
                    ).first()
                    if not exists:
                        db.add(RolePermission(role_id=role.id, permission_id=perm.id))
                        assigned += 1
            if assigned:
                print(f"        + {assigned} permissions → {role_name}")
        db.flush()

        # ── 3. Organization ───────────────────────────────────────────────
        print("  [3/8] Organization…")
        org, org_created = _get_or_create(
            db, Organization,
            {"name": ORG_NAME},
            {"is_active": True},
        )
        print(f"        {'✓ Created' if org_created else '· Exists '}: {ORG_NAME}")

        # ── 4. Hospitals + departments ────────────────────────────────────
        print("  [4/8] Hospitals + departments…")
        hospital_objects: list[Hospital] = []
        dept_map: dict[str, dict[str, Department]] = {}  # hosp_id → {dept_name → dept}

        for h_data in HOSPITALS:
            h, h_created = _get_or_create(
                db, Hospital,
                {"name": h_data["name"], "organization_id": org.id},
                {**{k: v for k, v in h_data.items() if k != "name"}, "is_active": True},
            )
            hospital_objects.append(h)
            dept_map[str(h.id)] = {}
            print(f"        {'✓' if h_created else '·'} {h_data['name']}")

            for dept_name in DEPARTMENTS:
                d, _ = _get_or_create(
                    db, Department,
                    {"hospital_id": h.id, "name": dept_name},
                    {"is_active": True},
                )
                dept_map[str(h.id)][dept_name] = d
        db.flush()

        h0 = hospital_objects[0]   # City General
        h1 = hospital_objects[1]   # North Clinic

        # ── 5. Users ──────────────────────────────────────────────────────
        print("  [5/8] Demo users…")
        for username, password, role_name, full_name, email, hosp_idx in DEMO_USERS:
            u, created = _get_or_create(
                db, User,
                {"username": username},
                {
                    "full_name":     full_name,
                    "email":         email,
                    "password_hash": ph.hash(password),
                    "is_active":     True,
                },
            )
            print(f"        {'✓' if created else '·'} {username:<16} role={role_name}")

            role = _get_role(db, role_name)
            if role:
                ur_exists = db.query(UserRole).filter_by(
                    user_id=u.id, role_id=role.id
                ).first()
                if not ur_exists:
                    db.add(UserRole(user_id=u.id, role_id=role.id))
                    db.flush()

            if hosp_idx is not None:
                hosp = hospital_objects[hosp_idx]
                uh_exists = db.query(UserHospital).filter_by(
                    user_id=u.id, hospital_id=hosp.id
                ).first()
                if not uh_exists:
                    db.add(UserHospital(
                        user_id=u.id, hospital_id=hosp.id,
                        role_id=role.id if role else None,
                        is_active=True,
                    ))
                    db.flush()
        db.flush()

        # ── 6. Clinical profiles ──────────────────────────────────────────
        print("  [6/8] Clinical profiles (Doctor / Staff / Patient)…")

        cardio_dept = dept_map[str(h0.id)]["Cardiology"]
        gen_dept    = dept_map[str(h0.id)]["General Medicine"]
        lab_dept    = dept_map[str(h0.id)]["Pathology / Lab"]
        pharma_dept = dept_map[str(h0.id)]["Pharmacy"]
        h1_gen_dept = dept_map[str(h1.id)]["General Medicine"]

        # ── Doctors ──────────────────────────────────────────────────────
        doctors_cfg = [
            # (username, hosp, department, name, specialization, qualification, fee)
            ("doctor1", h0, cardio_dept, "Dr. John Smith",  "Cardiology",      "MBBS, MD (Cardiology)", 800),
            ("doctor2", h0, gen_dept,    "Dr. Sarah Lane",  "General Medicine","MBBS, DNB",             500),
            ("doctor3", h1, h1_gen_dept, "Dr. Priya Nair",  "General Medicine","MBBS, MD",              600),
        ]
        doctor_objects: dict[str, Doctor] = {}  # username → Doctor

        for uname, hosp, dept, name, spec, qual, fee in doctors_cfg:
            u = _get_user(db, uname)
            if not u:
                continue
            doc = db.query(Doctor).filter_by(user_id=u.id).first()
            if not doc:
                doc_code = f"DOC{_next_seq(db, doctor_seq):07d}"
                doc = Doctor(
                    hospital_id      = hosp.id,
                    user_id          = u.id,
                    name             = name,
                    specialization   = spec,
                    qualification    = qual,
                    doctor_code      = doc_code,
                    consultation_fee = fee,
                    department_id    = dept.id,
                    phone            = "+91 9000000001",
                    is_active        = True,
                )
                db.add(doc)
                db.flush()
                print(f"        ✓ Doctor profile: {uname} ({doc_code})")
            else:
                print(f"        · Doctor profile: {uname} (exists)")
            doctor_objects[uname] = doc

        # ── Doctor schedules (Mon=0 … Fri=4) ─────────────────────────────
        for uname, doc in doctor_objects.items():
            for day in range(5):   # Mon–Fri
                exists = db.query(DoctorSchedule).filter_by(
                    doctor_id=doc.id, day_of_week=day, is_deleted=False
                ).first()
                if not exists:
                    db.add(DoctorSchedule(
                        hospital_id      = doc.hospital_id,
                        doctor_id        = doc.id,
                        day_of_week      = day,
                        start_time       = time_type(9, 0),
                        end_time         = time_type(17, 0),
                        break_start      = time_type(13, 0),
                        break_end        = time_type(14, 0),
                        interval_minutes = 15,
                        max_patients     = 24,
                        is_active        = True,
                    ))
        db.flush()
        print("        ✓ Schedules: Mon–Fri 09:00–17:00 (break 13–14)")

        # ── Staff ─────────────────────────────────────────────────────────
        staff_cfg = [
            # (username, hosp, dept, name, designation, shift)
            ("nurse1",      h0, gen_dept,    "Mary John",    "Head Nurse",    ShiftEnum.morning),
            ("nurse2",      h0, gen_dept,    "Alex Roy",     "Nurse",         ShiftEnum.afternoon),
            ("reception1",  h0, gen_dept,    "Reception Desk","Receptionist", ShiftEnum.morning),
            ("lab1",        h0, lab_dept,    "Lab Tech One", "Lab Technician",ShiftEnum.morning),
            ("pharmacist1", h0, pharma_dept, "Pharma One",   "Pharmacist",    ShiftEnum.morning),
            ("billing1",    h0, gen_dept,    "Billing One",  "Billing Staff", ShiftEnum.morning),
        ]
        for uname, hosp, dept, name, desig, shift in staff_cfg:
            u = _get_user(db, uname)
            if not u:
                continue
            s = db.query(Staff).filter_by(user_id=u.id).first()
            if not s:
                sc = f"STF{_next_seq(db, staff_seq):07d}"
                db.add(Staff(
                    hospital_id   = hosp.id,
                    user_id       = u.id,
                    name          = name,
                    designation   = desig,
                    staff_code    = sc,
                    department_id = dept.id,
                    shift         = shift,
                    is_active     = True,
                ))
                db.flush()
                print(f"        ✓ Staff profile:  {uname} ({sc})")
            else:
                print(f"        · Staff profile:  {uname} (exists)")
        db.flush()

        # ── Patients ──────────────────────────────────────────────────────
        # patient1 user gets a linked patient profile
        # Plus 4 standalone patients for testing the patient list / appointments
        patient_user = _get_user(db, "patient1")
        patients_cfg = [
            # (user_or_None, name, dob, gender, blood_group, phone)
            (patient_user,  "Rahul Kumar",    date(1990, 5, 15), GenderEnum.male,   BloodGroupEnum.B_pos, "+91 9111111111"),
            (None,          "Priya Sharma",   date(1985, 8, 22), GenderEnum.female, BloodGroupEnum.O_pos, "+91 9222222222"),
            (None,          "Amit Patel",     date(1975, 3, 10), GenderEnum.male,   BloodGroupEnum.A_pos, "+91 9333333333"),
            (None,          "Sunita Verma",   date(2000, 11, 5), GenderEnum.female, BloodGroupEnum.AB_pos,"+91 9444444444"),
            (None,          "Rohan Mehta",    date(1968, 7, 30), GenderEnum.male,   BloodGroupEnum.O_neg, "+91 9555555555"),
        ]
        patient_objects: list[Patient] = []

        for p_user, p_name, p_dob, p_gender, p_bg, p_phone in patients_cfg:
            uid = p_user.id if p_user else None
            existing = None
            if uid:
                existing = db.query(Patient).filter_by(user_id=uid, hospital_id=h0.id).first()
            if not existing:
                existing = db.query(Patient).filter_by(name=p_name, hospital_id=h0.id, is_deleted=False).first()

            if not existing:
                pc = f"PAT{_next_seq(db, patient_seq):07d}"
                existing = Patient(
                    hospital_id   = h0.id,
                    user_id       = uid,
                    patient_code  = pc,
                    name          = p_name,
                    date_of_birth = p_dob,
                    gender        = p_gender,
                    blood_group   = p_bg,
                    phone         = p_phone,
                    allergies     = "Penicillin" if p_name == "Rahul Kumar" else None,
                    is_active     = True,
                )
                db.add(existing)
                db.flush()
                print(f"        ✓ Patient: {p_name} ({existing.patient_code})")
            else:
                print(f"        · Patient: {p_name} (exists)")
            patient_objects.append(existing)
        db.flush()

        # ── 7. Appointments + clinical data ───────────────────────────────
        print("  [7/8] Appointments + clinical data…")

        doc1  = doctor_objects.get("doctor1")
        doc2  = doctor_objects.get("doctor2")
        pat0  = patient_objects[0]   # Rahul Kumar (linked user)
        pat1  = patient_objects[1]   # Priya Sharma
        pat2  = patient_objects[2]   # Amit Patel
        pat3  = patient_objects[3]   # Sunita Verma

        now     = datetime.now(timezone.utc)
        today_9 = now.replace(hour=9,  minute=0,  second=0, microsecond=0)
        today_10= now.replace(hour=10, minute=0,  second=0, microsecond=0)
        today_11= now.replace(hour=11, minute=0,  second=0, microsecond=0)
        tomorrow_9 = today_9  + timedelta(days=1)
        yesterday  = today_9  - timedelta(days=1)

        appt_configs = [
            # (patient, doctor, scheduled_at, status, reason)
            (pat0, doc1, today_9,     AppointmentStatusEnum.completed,  "Chest pain follow-up"),
            (pat1, doc1, today_10,    AppointmentStatusEnum.inprogress, "Shortness of breath"),
            (pat2, doc2, today_11,    AppointmentStatusEnum.waiting,    "Routine check-up"),
            (pat3, doc2, tomorrow_9,  AppointmentStatusEnum.scheduled,  "Diabetes management"),
            (pat0, doc2, yesterday,   AppointmentStatusEnum.completed,  "General consultation"),
        ]
        appt_objects: list[Appointment] = []

        for pat, doc, sched_at, status, reason in appt_configs:
            if not doc:
                appt_objects.append(None)
                continue
            existing = db.query(Appointment).filter_by(
                patient_id=pat.id, doctor_id=doc.id,
                scheduled_at=sched_at, is_deleted=False,
            ).first()
            if not existing:
                appt_num = f"APT{sched_at.strftime('%d%m%Y')}{_next_seq(db, appt_seq):07d}"
                existing = Appointment(
                    hospital_id        = h0.id,
                    patient_id         = pat.id,
                    doctor_id          = doc.id,
                    scheduled_at       = sched_at,
                    status             = status,
                    type               = AppointmentTypeEnum.in_person,
                    reason             = reason,
                    appointment_number = appt_num,
                )
                db.add(existing)
                db.flush()
                print(f"        ✓ Appt: {pat.name} → Dr.{doc.name} [{status.value}]")
            else:
                print(f"        · Appt: {pat.name} → Dr.{doc.name} (exists)")
            appt_objects.append(existing)
        db.flush()

        # Completed appointment 0 — full clinical data
        completed_appt = appt_objects[0]   # Rahul, doc1, completed
        past_appt      = appt_objects[4]   # Rahul, doc2, completed (yesterday)

        for appt in [completed_appt, past_appt]:
            if not appt:
                continue

            # Vitals
            v_exists = db.query(Vital).filter_by(
                appointment_id=appt.id, is_deleted=False
            ).first()
            if not v_exists:
                db.add(Vital(
                    hospital_id       = h0.id,
                    patient_id        = appt.patient_id,
                    appointment_id    = appt.id,
                    measured_at       = appt.scheduled_at,
                    blood_pressure    = "130/85",
                    temperature       = 98.6,
                    heart_rate        = 78.0,
                    oxygen_saturation = 97.0,
                    weight            = 72.0,
                    height            = 175.0,
                    bmi               = 23.5,
                    notes             = "Patient alert and oriented",
                ))
                db.flush()

            # Medical record + prescriptions
            mr_exists = db.query(MedicalRecord).filter_by(
                appointment_id=appt.id
            ).first()
            if not mr_exists:
                mr = MedicalRecord(
                    hospital_id    = h0.id,
                    patient_id     = appt.patient_id,
                    doctor_id      = appt.doctor_id,
                    appointment_id = appt.id,
                    diagnosis      = "Hypertension Stage 1",
                    treatment      = "Lifestyle modification + medication",
                    notes          = "Patient counselled on low-sodium diet and regular exercise",
                    follow_up_date = date.today() + timedelta(days=30),
                )
                db.add(mr)
                db.flush()

                # Prescriptions
                for rx_data in [
                    ("Amlodipine",   "5mg once daily",  30, "Take after breakfast"),
                    ("Aspirin",      "75mg once daily", 30, "Take after dinner"),
                ]:
                    db.add(Prescription(
                        hospital_id       = h0.id,
                        medical_record_id = mr.id,
                        medication_name   = rx_data[0],
                        dosage            = rx_data[1],
                        duration_days     = rx_data[2],
                        prescription_details = rx_data[3],
                        issued_at         = appt.scheduled_at,
                    ))
                db.flush()

            # Billing
            b_exists = db.query(Billing).filter_by(
                appointment_id=appt.id
            ).first()
            if not b_exists:
                db.add(Billing(
                    hospital_id    = h0.id,
                    patient_id     = appt.patient_id,
                    appointment_id = appt.id,
                    total_amount   = 800,
                    paid_amount    = 800,
                    discount       = 0,
                    tax            = 0,
                    payment_method = PaymentMethodEnum.cash,
                    status         = BillingStatusEnum.paid,
                    paid_at        = appt.scheduled_at,
                ))
                db.flush()

        # Lab record for completed appt
        lr_exists = db.query(LabRecord).filter_by(
            appointment_id=completed_appt.id, is_deleted=False
        ).first() if completed_appt else None

        if completed_appt and not lr_exists:
            db.add(LabRecord(
                hospital_id    = h0.id,
                patient_id     = completed_appt.patient_id,
                doctor_id      = completed_appt.doctor_id,
                appointment_id = completed_appt.id,
                test_type      = LabTestTypeEnum.blood_report,
                result         = "Hb: 13.2 g/dL, WBC: 7200/µL, Platelets: 2.1 L/µL — Normal",
                collected_at   = completed_appt.scheduled_at,
            ))
            db.flush()
            print("        ✓ Lab record seeded (no file — upload manually to test file flow)")

        # ── 8. Commit ─────────────────────────────────────────────────────
        print("  [8/8] Committing…")
        db.commit()

        # ── Summary ───────────────────────────────────────────────────────
        print()
        print("── Done ─────────────────────────────────────────────────────────────────")
        print()
        print(f"  {'Username':<16} {'Password':<16} {'Role':<16} {'Hospital':<26} {'Profile'}")
        print(f"  {'-'*90}")
        profile_note = {
            "doctor1": "Doctor (Cardiology, City General)",
            "doctor2": "Doctor (General Med, City General)",
            "doctor3": "Doctor (General Med, North Clinic)",
            "nurse1":  "Staff (Nurse)",
            "nurse2":  "Staff (Nurse)",
            "reception1": "Staff (Receptionist)",
            "lab1":    "Staff (Lab Tech)",
            "pharmacist1": "Staff (Pharmacist)",
            "billing1": "Staff (Billing)",
            "patient1": "Patient (Rahul Kumar)",
        }
        for username, password, role_name, _, _, hosp_idx in DEMO_USERS:
            hosp = HOSPITALS[hosp_idx]["name"] if hosp_idx is not None else "— global"
            note = profile_note.get(username, "—")
            print(f"  {username:<16} {password:<16} {role_name:<16} {hosp:<26} {note}")
        print()
        print("  Sample data at City General:")
        print("    Patients    : Rahul Kumar, Priya Sharma, Amit Patel, Sunita Verma, Rohan Mehta")
        print("    Appointments: 2 completed (with vitals/records/billing), 1 in-progress,")
        print("                  1 waiting, 1 upcoming")
        print("    Lab record  : 1 blood report (no file — test upload manually)")
        print()
        print("  NOTE: doctor1/doctor2/doctor3 logins will now have profile_id in JWT.")
        print("────────────────────────────────────────────────────────────────────────")

    except Exception as e:
        db.rollback()
        print(f"\n  ✗ Seed failed: {e}")
        import traceback; traceback.print_exc()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed()
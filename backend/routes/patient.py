# routes/patient.py
from datetime import datetime, timezone, date, timedelta
from typing import Optional, List
import uuid
import pytz
import traceback

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy import or_, func, Date, cast, distinct
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from auth.auth import get_current_user, has_permission, get_scope, QueryScope
from database.database import get_db
from models.enums import AppointmentStatusEnum, NotificationTypeEnum
from models.models import Appointment, Doctor, LabRecord, MedicalRecord, Patient, User, Vital
from schema.patient_schema import (
    AppointmentCreate, PatientCreate, PatientUpdate,
    VitalCreate, VitalUpdate, _serialize_vital,
)
from storage.base import Storage
from utils.helpers import (
    generate_sequential_appointment_number, generate_unique_id, get_storage,
    _get_booked_times, _generate_time_slots, _get_schedule_for_doctor,
    validate_appointment_booking,
)
from routes.notifications import create_notification
from utils.activity import log_activity
from utils.logger import setup_logger
from config.config import settings

logger = setup_logger()
router = APIRouter()


def storage_dep() -> Storage:
    return get_storage()


# ─────────────────────────────────────────────────────────────────────────────
# Serializer
# ─────────────────────────────────────────────────────────────────────────────

def _calc_age(dob) -> int | None:
    if not dob:
        return None
    today = date.today()
    age   = today.year - dob.year
    if (today.month, today.day) < (dob.month, dob.day):
        age -= 1
    return age

def _serialize_patient(p) -> dict:
    return {
        "id":                str(p.id),
        "hospital_id":       str(p.hospital_id) if p.hospital_id else None,
        "patient_code":      p.patient_code,
        "name":              p.name,
        "date_of_birth":     p.date_of_birth.isoformat() if p.date_of_birth else None,  # ← fix
        "age":               _calc_age(p.date_of_birth),
        "gender":            p.gender.value      if p.gender      else None,
        "blood_group":       p.blood_group.value if p.blood_group else None,
        "phone":             p.phone,
        "emergency_contact": p.emergency_contact,
        "address":           p.address,
        "allergies":         p.allergies,
        "notes":             p.notes,
        "is_active":         p.is_active,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Patients
# ─────────────────────────────────────────────────────────────────────────────

@router.get("/api/patients/list", status_code=status.HTTP_200_OK)
async def get_patients(
    db:       Session       = Depends(get_db),
    _:        None          = Depends(has_permission(page="patient", action="view")),
    scope:    QueryScope    = Depends(get_scope),
    page:     int           = Query(1, ge=1),
    per_page: int           = Query(30, ge=1),
    search:   Optional[str] = Query(None),
):
    try:
        offset = (page - 1) * per_page
        base_q = db.query(Patient).filter(
            Patient.hospital_id == scope.hospital_id,
            Patient.is_deleted  == False,
        )

        if not scope.is_admin:
            base_q = base_q.filter(Patient.is_active == True)

        if scope.is_doctor and scope.profile_id:
            treated = (
                db.query(Appointment.patient_id)
                .filter(
                    Appointment.doctor_id  == scope.profile_id,
                    Appointment.is_deleted == False,
                )
                .distinct().subquery()
            )
            base_q = base_q.filter(Patient.id.in_(treated))

        if search and search.strip():
            q = f"%{search.strip().lower()}%"
            base_q = base_q.filter(
                func.lower(Patient.name).like(q)
                | func.lower(func.coalesce(Patient.phone, "")).like(q)
                | func.lower(func.coalesce(Patient.patient_code, "")).like(q)
            )

        total    = base_q.count()
        patients = base_q.order_by(Patient.name).offset(offset).limit(per_page).all()
        return JSONResponse({
            "result":      [_serialize_patient(p) for p in patients],
            "total_count": total,
        })
    except SQLAlchemyError as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/api/patient", status_code=status.HTTP_201_CREATED)
async def create_patient(
    patient: PatientCreate,
    request: Request,
    _:       None        = Depends(has_permission("patient", "create")),
    scope:   QueryScope  = Depends(get_scope),
    db:      Session     = Depends(get_db),
    user:    User        = Depends(get_current_user),
):
    try:
        generated_id, ok = generate_unique_id(db, Patient, "patient")
        if not ok:
            return JSONResponse(status_code=412, content={"error": "Patient ID generation failed"})

        existing = db.query(Patient).filter(
            Patient.hospital_id == scope.hospital_id,
            Patient.phone       == patient.phone,
            Patient.name        == patient.name,
            Patient.is_deleted  == False,
        ).first()
        if existing:
            return JSONResponse(status_code=409, content={"error": "Patient already exists"})

        patient_data = patient.model_dump()
        patient_data["patient_code"] = generated_id
        patient_data.pop("hospital_id", None)

        new_patient = Patient(**patient_data)
        new_patient.hospital_id = scope.hospital_id

        db.add(new_patient)
        db.commit()
        db.refresh(new_patient)
        if new_patient.user_id:
            await create_notification(
                db, new_patient.user_id,
                NotificationTypeEnum.system,
                "Welcome! You're registered 👋",
                f"Hi {new_patient.name}, your patient ID is {generated_id}. "
                f"You can now book appointments and track your health records.",
                hospital_id=scope.hospital_id,
            )
        log_activity(db, user.id, "create_patient",
                     f"Created patient '{new_patient.name}' ({generated_id})", request)
        return JSONResponse(
            status_code=201,
            content={
                "success": "Patient created successfully",
                "id":      str(new_patient.id),
                "result":  _serialize_patient(new_patient),
            },
        )
    except Exception as e:
        db.rollback()
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/api/patient/{patient_id}", status_code=status.HTTP_200_OK)
async def update_patient(
    patient_id: str,
    patient:    PatientUpdate,
    request:    Request,
    _:          None       = Depends(has_permission("patient", "edit")),
    scope:      QueryScope = Depends(get_scope),
    db:         Session    = Depends(get_db),
    user:       User       = Depends(get_current_user),
):
    try:
        obj = db.query(Patient).filter(
            Patient.id          == patient_id,
            Patient.hospital_id == scope.hospital_id,
            Patient.is_deleted  == False,
        ).first()
        if not obj:
            raise HTTPException(status_code=404, detail="Patient not found")

        for key, value in patient.model_dump(exclude_unset=True).items():
            if key == "hospital_id":
                continue
            setattr(obj, key, value)

        db.commit()
        db.refresh(obj)
        log_activity(db, user.id, "update_patient",
                     f"Updated patient '{obj.name}' ({patient_id})", request)
        return JSONResponse(content={
            "success": "Patient updated successfully",
            "result":  _serialize_patient(obj),
        })
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/api/patient/{patient_id}", status_code=200)
async def get_patient(
    patient_id: str,
    scope:      QueryScope = Depends(get_scope),
    db:         Session    = Depends(get_db),
):
    q = db.query(Patient).filter(
        Patient.id          == patient_id,
        Patient.hospital_id == scope.hospital_id,
        Patient.is_deleted  == False,
    )
    if scope.is_doctor and scope.profile_id:
        treated = (
            db.query(Appointment.patient_id)
            .filter(Appointment.doctor_id == scope.profile_id)
            .subquery()
        )
        q = q.filter(Patient.id.in_(treated))
    patient = q.first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    return JSONResponse({"result": _serialize_patient(patient)})


@router.delete("/api/patient/{patient_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_patient(
    patient_id: str,
    request:    Request,
    _:          None       = Depends(has_permission("patient", "delete")),
    scope:      QueryScope = Depends(get_scope),
    db:         Session    = Depends(get_db),
    user:       User       = Depends(get_current_user),
):
    try:
        obj = db.query(Patient).filter(
            Patient.id          == patient_id,
            Patient.hospital_id == scope.hospital_id,
            Patient.is_deleted  == False,
        ).first()
        if not obj:
            raise HTTPException(status_code=404, detail="Patient not found")
        name = obj.name
        db.delete(obj)
        db.commit()
        log_activity(db, user.id, "delete_patient",
                     f"Deleted patient '{name}' ({patient_id})", request)
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/api/patients/search", status_code=status.HTTP_200_OK)
async def search_patient(
    q:     str,
    scope: QueryScope = Depends(get_scope),
    db:    Session    = Depends(get_db),
):
    try:
        results = (
            db.query(Patient)
            .filter(
                Patient.hospital_id == scope.hospital_id,
                Patient.is_deleted  == False,
                Patient.is_active   == True,
            )
            .filter(
                Patient.name.ilike(f"%{q}%")
                | Patient.phone.ilike(f"%{q}%")
                | Patient.patient_code.ilike(f"%{q}%")
            )
            .limit(10).all()
        )
        return [_serialize_patient(p) for p in results]
    except Exception:
        return []


@router.get("/api/patients/search/org", status_code=200)
async def search_patient_org_wide(
    q:     str,
    scope: QueryScope = Depends(get_scope),
    db:    Session    = Depends(get_db),
):
    from models.models import Hospital

    current_hospital = db.query(Hospital).filter(
        Hospital.id == scope.hospital_id
    ).first()
    if not current_hospital:
        return []

    org_hospital_ids = db.query(Hospital.id).filter(
        Hospital.organization_id == current_hospital.organization_id,
        Hospital.is_active        == True,
        Hospital.is_deleted       == False,
    ).subquery()

    results = (
        db.query(Patient)
        .filter(
            Patient.hospital_id.in_(org_hospital_ids),
            Patient.is_deleted == False,
            Patient.is_active  == True,
        )
        .filter(
            Patient.name.ilike(f"%{q}%")
            | Patient.phone.ilike(f"%{q}%")
            | Patient.patient_code.ilike(f"%{q}%")
        )
        .limit(10).all()
    )

    return [
        {**_serialize_patient(p), "home_branch": p.hospital_id != scope.hospital_id}
        for p in results
    ]


# ─────────────────────────────────────────────────────────────────────────────
# Appointments
# ─────────────────────────────────────────────────────────────────────────────

@router.post("/api/bookappointment", status_code=status.HTTP_201_CREATED)
async def book_appointment(
    booking: AppointmentCreate,
    request: Request,
    scope:   QueryScope = Depends(get_scope),
    db:      Session    = Depends(get_db),
    user:    User       = Depends(get_current_user),
):
    try:
        scheduled_at = booking.scheduled_at
        if isinstance(scheduled_at, str):
            scheduled_at = datetime.fromisoformat(scheduled_at.replace("Z", "+00:00"))
        if scheduled_at.tzinfo is None:
            scheduled_at = scheduled_at.replace(tzinfo=timezone.utc)
        else:
            scheduled_at = scheduled_at.astimezone(timezone.utc)

        error = validate_appointment_booking(db, booking, scheduled_at)
        if error:
            return error

        appt_number = generate_sequential_appointment_number(db, booking)

        appt_data = booking.model_dump()
        appt_data["scheduled_at"]       = scheduled_at
        appt_data["appointment_number"] = appt_number
        appt_data.pop("hospital_id", None)

        new_appt = Appointment(**appt_data)
        new_appt.hospital_id = scope.hospital_id

        db.add(new_appt)
        db.commit()

        patient_user_id = new_appt.patient.user_id if new_appt.patient else None
        if patient_user_id:
            ist      = pytz.timezone(settings.APP_TIME_ZONE)
            appt_ist = new_appt.scheduled_at.astimezone(ist)
            is_today = appt_ist.date() == date.today()
            date_str = (
                "today"
                if is_today
                else appt_ist.strftime("%d %b %Y")    # e.g. "25 Mar 2026"
            )
            time_str = appt_ist.strftime("%I:%M %p").lstrip("0")  # e.g. "2:30 PM"
            doc_name = (
                new_appt.doctor.name
                if new_appt.doctor
                else None
            )
            body = (
                f"Your appointment is confirmed for {date_str} at {time_str}"
                + (f" with Dr. {doc_name}." if doc_name else ".")
                + f" Appointment ID: {appt_number}."
            )
            await create_notification(
                db, patient_user_id,
                NotificationTypeEnum.appointment,
                "Appointment confirmed ✅",
                body,
                hospital_id=scope.hospital_id,
            )
        db.refresh(new_appt)
        log_activity(db, user.id, "book_appointment",
                     f"Booked {appt_number} for patient {new_appt.patient_id}", request)
        return JSONResponse(
            content={"success": f"Appointment booked — {new_appt.patient.name} · {appt_number}"}
        )
    except Exception as e:
        db.rollback()
        logger.error(str(e))
        return JSONResponse(status_code=500, content={"error": str(e)})


@router.get("/api/booking", status_code=status.HTTP_200_OK)
async def get_appointments(
    booking_type: str,
    page:         int           = Query(1, ge=1),
    page_size:    int           = Query(10, ge=1),
    search:       Optional[str] = Query(None),
    doctor_id:    Optional[str] = Query(None),
    scope:        QueryScope    = Depends(get_scope),
    db:           Session       = Depends(get_db),
):
    try:
        page      = max(1, page)
        page_size = max(1, min(200, page_size))
        offset    = (page - 1) * page_size

        base_q = db.query(Appointment).filter(
            Appointment.hospital_id == scope.hospital_id,
            Appointment.is_deleted  == False,
        )

        if booking_type == "today":
            base_q = base_q.filter(cast(Appointment.scheduled_at, Date) == date.today())
        elif booking_type == "upcoming":
            base_q = base_q.filter(Appointment.scheduled_at > datetime.now(timezone.utc))
        elif booking_type == "past":
            base_q = base_q.filter(cast(Appointment.scheduled_at, Date) < date.today())

        if scope.is_doctor and scope.profile_id:
            base_q = base_q.filter(Appointment.doctor_id == scope.profile_id)
        elif doctor_id:
            try:
                base_q = base_q.filter(Appointment.doctor_id == uuid.UUID(doctor_id))
            except ValueError:
                return JSONResponse(status_code=400, content={"error": "Invalid doctor_id"})

        if search:
            q_lower = search.strip().lower()
            base_q = (
                base_q
                .join(Patient, Patient.id == Appointment.patient_id)
                .filter(Patient.is_deleted == False)
                .filter(or_(
                    func.lower(Patient.name).like(f"%{q_lower}%"),
                    func.lower(func.coalesce(Patient.phone, "")).like(f"%{q_lower}%"),
                    func.lower(func.coalesce(Patient.patient_code, "")).like(f"%{q_lower}%"),
                ))
            )

        total_count = base_q.with_entities(func.count(distinct(Appointment.id))).scalar()

        sort_order = (
            Appointment.scheduled_at.asc()
            if scope.is_doctor
            else Appointment.scheduled_at.desc()
        )

        appointments = (
            base_q
            .options(joinedload(Appointment.patient), joinedload(Appointment.doctor))
            .order_by(sort_order)
            .offset(offset).limit(page_size).all()
        )

        result = [
            {
                "id":                 str(a.id),
                "patient_id":         str(a.patient_id)  if a.patient_id  else None,
                "doctor_id":          str(a.doctor_id)   if a.doctor_id   else None,
                "appointment_number": a.appointment_number,
                "scheduled_at":       a.scheduled_at.isoformat() if a.scheduled_at else None,
                "ended_at":           a.ended_at.isoformat()     if a.ended_at     else None,
                "status":             a.status.value if a.status else None,
                "reason":             a.reason,
                "notes":              a.notes,
                "duration_minutes":   a.duration_minutes,
                "created_at":         a.created_at.isoformat() if a.created_at else None,
                "patient_name":       a.patient.name         if a.patient else None,
                "patient_code":       a.patient.patient_code if a.patient else None,
                "patient_phone":      a.patient.phone        if a.patient else None,
                "doctor_name":        a.doctor.name          if a.doctor  else None,
            }
            for a in appointments
        ]
        return {"total_count": total_count, "page": page, "page_size": page_size, "result": result}

    except Exception as e:
        db.rollback()
        logger.error(str(e))
        return JSONResponse(status_code=500, content={"error": str(e)})


@router.patch("/api/appointments/{appointment_id}/status", status_code=status.HTTP_200_OK)
async def update_appointment_status(
    appointment_id: str,
    payload:        dict,
    request:        Request,
    scope:          QueryScope = Depends(get_scope),
    db:             Session    = Depends(get_db),
    user:           User       = Depends(get_current_user),
):
    try:
        new_status  = AppointmentStatusEnum(payload["status"])
        appointment = db.query(Appointment).filter(
            Appointment.id          == appointment_id,
            Appointment.hospital_id == scope.hospital_id,
            Appointment.is_deleted  == False,
        ).first()
        if not appointment:
            raise HTTPException(status_code=404, detail="Appointment not found")

        old_status         = appointment.status.value
        appointment.status = new_status
        db.commit()
        log_activity(db, user.id, "update_appointment_status",
                     f"Appointment {appointment_id}: {old_status} → {new_status.value}", request)

        patient = db.query(Patient).filter(Patient.id == appointment.patient_id).first()
        if patient and patient.user_id:
            ist      = pytz.timezone(settings.APP_TIME_ZONE)
            appt_ist = appointment.scheduled_at.astimezone(ist) if appointment.scheduled_at else None
            time_str = appt_ist.strftime("%I:%M %p").lstrip("0") if appt_ist else ""
            doc_name = (
                appointment.doctor.name
                if appointment.doctor
                else None
            )
            doc_str = f" with Dr. {doc_name}" if doc_name else ""

            msgs = {
                "confirmed":  (
                    "Appointment confirmed ✅",
                    f"Your appointment{doc_str} at {time_str} has been confirmed. Please arrive 10 minutes early.",
                ),
                "waiting": (
                    "You're next 🏥",
                    f"Please head to the consultation room — you're in the waiting queue{doc_str}.",
                ),
                "inprogress": (
                    "Consultation started 🩺",
                    f"Dr. {doc_name} is ready to see you now." if doc_name
                    else "Your consultation has started.",
                ),
                "completed": (
                    "Consultation complete 🎉",
                    "Your consultation is complete. We hope you feel better soon! "
                    "Check your profile for prescriptions and lab reports.",
                ),
                "cancelled": (
                    "Appointment cancelled ❌",
                    f"Your appointment{doc_str} at {time_str} has been cancelled. "
                    "Please contact us to reschedule.",
                ),
                "no_show": (
                    "Missed appointment",
                    f"You were marked as a no-show for your appointment{doc_str} at {time_str}. "
                    "Please call us to book again.",
                ),
            }
            entry = msgs.get(new_status.value)
            if entry:
                title, body = entry
                await create_notification(
                    db, patient.user_id,
                    NotificationTypeEnum.appointment,
                    title, body,
                    hospital_id=scope.hospital_id,
                )
        return {"success": True}
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid status: {payload.get('status')}")
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/api/patients/unlinked", status_code=status.HTTP_200_OK)
async def unlinked_patients(
    scope:    QueryScope    = Depends(get_scope),
    db:       Session       = Depends(get_db),
    user:     User          = Depends(get_current_user),
    search:   Optional[str] = Query(None),
    page:     int           = Query(1, ge=1),
    per_page: int           = Query(20, ge=1, le=100),
):
    try:
        q = db.query(Patient).filter(
            Patient.is_deleted == False,
            Patient.is_active  == True,
            Patient.user_id.is_(None),
        )

        roles = getattr(user, "_roles", [])
        if "super_admin" not in roles:
            q = q.filter(Patient.hospital_id == scope.hospital_id)

        if search and search.strip():
            s = f"%{search.strip().lower()}%"
            q = q.filter(
                Patient.name.ilike(s)
                | func.lower(func.coalesce(Patient.phone, "")).like(s)
                | func.lower(func.coalesce(Patient.patient_code, "")).like(s)
            )

        total    = q.count()
        patients = q.order_by(Patient.name).offset((page-1)*per_page).limit(per_page).all()

        return JSONResponse({
            "result": [
                {
                    "id":           str(p.id),
                    "name":         p.name,
                    "patient_code": p.patient_code,
                    "phone":        p.phone,
                    "gender":       p.gender.value     if p.gender      else None,
                    "blood_group":  p.blood_group.value if p.blood_group else None,
                    "hospital_id":  str(p.hospital_id),
                }
                for p in patients
            ],
            "total_count": total,
        })
    except Exception as e:
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))


patient_routes = router
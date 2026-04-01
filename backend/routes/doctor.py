# routes/doctor.py
from datetime import datetime, timezone, date, timedelta, time as time_type
from typing import Optional
import uuid
import pytz

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from auth.auth import get_current_user, has_permission, get_scope, QueryScope
from database.database import get_db
from models.models import Appointment, Doctor, DoctorSchedule, User
from models.enums import AppointmentStatusEnum
from schema.doctor_schema import *
from utils.helpers import (
    generate_unique_id, _get_schedule_for_doctor,
    _generate_time_slots, _get_booked_times,
)
from utils.activity import log_activity
from config.config import settings
from utils.logger import setup_logger

logger = setup_logger()
router = APIRouter()


# ─────────────────────────────────────────────────────────────────────────────
# Doctors
# ─────────────────────────────────────────────────────────────────────────────

@router.post("/api/doctor", status_code=status.HTTP_201_CREATED)
async def create_doctor(
    doctor:  DoctorCreate,
    request: Request,
    scope:   QueryScope = Depends(get_scope),
    db:      Session    = Depends(get_db),
    user:    User       = Depends(get_current_user),
):
    try:
        generated_id, ok = generate_unique_id(db, Doctor, "doctor")
        if not ok:
            return JSONResponse(status_code=412, content={"error": "Doctor ID generation failed"})

        existing = db.query(Doctor).filter(
            Doctor.hospital_id == scope.hospital_id,
            Doctor.phone       == doctor.phone,
            Doctor.name        == doctor.name,
            Doctor.is_deleted  == False,
        ).first()
        if existing:
            return JSONResponse(status_code=409, content={"error": "Doctor already exists"})

        doctor_data = doctor.model_dump()
        doctor_data["doctor_code"] = generated_id
        doctor_data.pop("hospital_id", None)

        new_doctor = Doctor(**doctor_data)
        new_doctor.hospital_id = scope.hospital_id   # set explicitly

        db.add(new_doctor)
        db.commit()
        db.refresh(new_doctor)
        log_activity(db, user.id, "create_doctor",
                     f"Created doctor '{new_doctor.name}' ({generated_id})", request)
        return JSONResponse(status_code=201, content={"success": "Doctor created successfully"})
    except Exception as e:
        db.rollback()
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/api/doctor/list", status_code=status.HTTP_200_OK)
async def list_doctors(
    scope:    QueryScope    = Depends(get_scope),
    db:       Session       = Depends(get_db),
    page:     int           = Query(1, ge=1),
    per_page: int           = Query(30, ge=1),
    search:   Optional[str] = Query(None),
):
    try:
        offset = (page - 1) * per_page
        base_q = (
            db.query(Doctor)
            .options(joinedload(Doctor.department))   # ← ADD this join
            .filter(
                Doctor.hospital_id == scope.hospital_id,
                Doctor.is_deleted  == False,
            )
        )

        if scope.is_doctor and scope.profile_id:
            base_q = base_q.filter(Doctor.id == scope.profile_id)
        elif not scope.is_admin:
            base_q = base_q.filter(Doctor.is_active == True)

        if search and search.strip():
            q = f"%{search.strip().lower()}%"
            base_q = base_q.filter(
                func.lower(Doctor.name).like(q)
                | func.lower(func.coalesce(Doctor.specialization, "")).like(q)
                | func.lower(func.coalesce(Doctor.doctor_code, "")).like(q)
            )

        total   = base_q.count()
        doctors = base_q.order_by(Doctor.name).offset(offset).limit(per_page).all()

        # Build response manually so department_name is populated from the joined relation
        data = []
        for d in doctors:
            data.append({
                "id":               str(d.id),
                "hospital_id":      str(d.hospital_id),
                "doctor_code":      d.doctor_code,
                "name":             d.name,
                "specialization":   d.specialization,
                "qualification":    d.qualification,
                "department_id":    str(d.department_id) if d.department_id else None,
                "department_name":  d.department.name   if d.department    else None,  # ← populated
                "phone":            d.phone,
                "email":            d.email,
                "consultation_fee": float(d.consultation_fee) if d.consultation_fee is not None else None,
                "is_active":        d.is_active,
            })

        return JSONResponse({"result": data, "total_count": total})
    except Exception as e:
        db.rollback()
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/api/doctor/{doctor_id}", status_code=status.HTTP_200_OK)
async def update_doctor(
    doctor_id: str,
    doctor:    DoctorUpdate,
    request:   Request,
    scope:     QueryScope = Depends(get_scope),
    db:        Session    = Depends(get_db),
    user:      User       = Depends(get_current_user),
):
    try:
        obj = db.query(Doctor).filter(
            Doctor.id          == doctor_id,
            Doctor.hospital_id == scope.hospital_id,
            Doctor.is_deleted  == False,
        ).first()
        if not obj:
            raise HTTPException(status_code=404, detail="Doctor not found")
        for key, value in doctor.model_dump(exclude_unset=True).items():
            if key == "hospital_id":
                continue
            setattr(obj, key, value)
        db.commit()
        db.refresh(obj)
        log_activity(db, user.id, "update_doctor",
                     f"Updated doctor '{obj.name}' ({doctor_id})", request)
        return JSONResponse(content={"success": "Doctor updated successfully"})
    except Exception as e:
        db.rollback()
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/api/doctor/{doctor_id}", status_code=status.HTTP_200_OK)
async def delete_doctor(
    doctor_id: str,
    request:   Request,
    scope:     QueryScope = Depends(get_scope),
    db:        Session    = Depends(get_db),
    user:      User       = Depends(get_current_user),
):
    try:
        obj = db.query(Doctor).filter(
            Doctor.id          == doctor_id,
            Doctor.hospital_id == scope.hospital_id,
            Doctor.is_deleted  == False,
        ).first()
        if not obj:
            raise HTTPException(status_code=404, detail="Doctor not found")
        name = obj.name
        db.delete(obj)
        db.commit()
        log_activity(db, user.id, "delete_doctor",
                     f"Deleted doctor '{name}' ({doctor_id})", request)
        return JSONResponse(content={"success": "Doctor deleted successfully"})
    except Exception as e:
        db.rollback()
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/api/doctor-department/search", status_code=status.HTTP_200_OK)
async def search_doctor(
    q:     str,
    scope: QueryScope = Depends(get_scope),
    db:    Session    = Depends(get_db),
):
    try:
        doctors = (
            db.query(Doctor)
            .options(joinedload(Doctor.department))
            .filter(
                Doctor.hospital_id == scope.hospital_id,
                Doctor.name.ilike(f"%{q}%"),
                Doctor.is_active   == True,
                Doctor.is_deleted  == False,
            ).all()
        )
        return [
            {
                "doctor_id":       str(d.id),
                "doctor_name":     d.name,
                "specialization":  d.specialization,
                "department_id":   str(d.department.id)   if d.department else None,
                "department_name": d.department.name      if d.department else None,
                "phone":           d.phone,
                "email":           d.email,
            }
            for d in doctors
        ]
    except Exception as e:
        logger.error(str(e))
        return []


@router.get("/api/doctor/options", status_code=status.HTTP_200_OK)
async def doctor_options(
    scope: QueryScope = Depends(get_scope),
    db:    Session    = Depends(get_db),
):
    try:
        doctors = (
            db.query(Doctor.id, Doctor.name)
            .filter(
                Doctor.hospital_id == scope.hospital_id,
                Doctor.is_active   == True,
                Doctor.is_deleted  == False,
            )
            .order_by(Doctor.name).all()
        )
        return JSONResponse({"result": [{"id": str(d.id), "name": d.name} for d in doctors]})
    except Exception as e:
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))


# ─────────────────────────────────────────────────────────────────────────────
# Doctor Schedule
# ─────────────────────────────────────────────────────────────────────────────

@router.post("/api/doctor/schedule", status_code=status.HTTP_201_CREATED)
async def create_doctor_schedule(
    schedule: DoctorScheduleCreate,
    request:  Request,
    scope:    QueryScope = Depends(get_scope),
    db:       Session    = Depends(get_db),
    user:     User       = Depends(get_current_user),
):
    try:
        doctor = db.query(Doctor).filter(
            Doctor.id          == schedule.doctor_id,
            Doctor.hospital_id == scope.hospital_id,
            Doctor.is_deleted  == False,
        ).first()
        if not doctor:
            return JSONResponse(status_code=404, content={"error": "Doctor not found"})

        existing = db.query(DoctorSchedule).filter(
            DoctorSchedule.doctor_id   == schedule.doctor_id,
            DoctorSchedule.day_of_week == schedule.day_of_week,
            DoctorSchedule.is_deleted  == False,
        ).first()
        if existing:
            return JSONResponse(status_code=409, content={"error": "Schedule already exists for this day"})

        sched_data = schedule.model_dump()
        sched_data.pop("hospital_id", None)

        new_schedule = DoctorSchedule(**sched_data)
        new_schedule.hospital_id = scope.hospital_id

        db.add(new_schedule)
        db.commit()
        db.refresh(new_schedule)
        log_activity(db, user.id, "create_doctor_schedule",
                     f"Created schedule for '{doctor.name}' day={schedule.day_of_week}", request)
        return JSONResponse(status_code=201, content={"success": "Schedule created successfully"})
    except Exception as e:
        db.rollback()
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/api/available-slots", status_code=status.HTTP_200_OK)
async def get_available_slots(
    doctor_id: uuid.UUID,
    date:      date,
    scope:     QueryScope = Depends(get_scope),
    db:        Session    = Depends(get_db),
):
    schedule = _get_schedule_for_doctor(doctor_id, date, db)
    if not schedule:
        return {"slots": []}

    all_slots = _generate_time_slots(schedule, date)
    booked    = _get_booked_times(doctor_id, date, db)
    available = [s for s in all_slots if s not in booked]

    ist_zone  = pytz.timezone(settings.APP_TIME_ZONE)
    now_local = datetime.now(ist_zone)
    print(now_local, date, "--------------------------------------------")
    if date == now_local.date():
        def is_future(slot: str) -> bool:
            h, m    = map(int, slot.split(":"))
            slot_dt = now_local.replace(hour=h, minute=m, second=0, microsecond=0)
            return (slot_dt - now_local).total_seconds() / 60 >= 5
        available = [s for s in available if is_future(s)]
    print(available,"-----------------**********888")
    return {"slots": available}


@router.post("/api/schedule", status_code=status.HTTP_201_CREATED)
async def create_schedule(
    schedule: ScheduleCreate,
    request:  Request,
    scope:    QueryScope = Depends(get_scope),
    db:       Session    = Depends(get_db),
    user:     User       = Depends(get_current_user),
):
    try:
        doctor = db.query(Doctor).filter(
            Doctor.id          == schedule.doctor_id,
            Doctor.hospital_id == scope.hospital_id,
            Doctor.is_deleted  == False,
        ).first()
        if not doctor:
            return JSONResponse(status_code=404, content={"error": "Doctor not found"})

        existing = db.query(DoctorSchedule).filter(
            DoctorSchedule.doctor_id   == schedule.doctor_id,
            DoctorSchedule.day_of_week == schedule.day_of_week,
            DoctorSchedule.is_deleted  == False,
        ).first()
        if existing:
            return JSONResponse(status_code=409,
                content={"error": "Schedule already exists for this doctor on this day"})

        TIME_FIELDS = {"start_time", "end_time", "break_start", "break_end"}
        data = schedule.model_dump()
        data.pop("hospital_id", None)

        for field in TIME_FIELDS:
            val = data.get(field)
            if isinstance(val, str) and val:
                h, m        = val.split(":")
                data[field] = time_type(int(h), int(m))

        new_schedule = DoctorSchedule(**data)
        new_schedule.hospital_id = scope.hospital_id

        db.add(new_schedule)
        db.commit()
        db.refresh(new_schedule)
        log_activity(db, user.id, "create_schedule",
                     f"Created schedule for '{doctor.name}' day={schedule.day_of_week}", request)
        return JSONResponse(status_code=201, content={"success": "Schedule created successfully"})
    except Exception as e:
        db.rollback()
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/api/schedule/list", status_code=status.HTTP_200_OK)
async def list_schedules(
    scope:     QueryScope    = Depends(get_scope),
    db:        Session       = Depends(get_db),
    page:      int           = Query(1, ge=1),
    per_page:  int           = Query(30, ge=1),
    doctor_id: Optional[str] = Query(None),
):
    try:
        base_q = (
            db.query(DoctorSchedule)
            .options(joinedload(DoctorSchedule.doctor))
            .filter(
                DoctorSchedule.hospital_id == scope.hospital_id,
                DoctorSchedule.is_deleted  == False,
                DoctorSchedule.is_active   == True,
            )
        )
        if scope.is_doctor and scope.profile_id:
            base_q = base_q.filter(DoctorSchedule.doctor_id == scope.profile_id)
        elif doctor_id:
            base_q = base_q.filter(DoctorSchedule.doctor_id == doctor_id)

        total     = base_q.count()
        schedules = base_q.offset((page - 1) * per_page).limit(per_page).all()
        data      = [ScheduleRead.from_orm_with_doctor(s) for s in schedules]
        return JSONResponse({"result": data, "total_count": total})
    except Exception as e:
        db.rollback()
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/api/schedule/{schedule_id}", status_code=status.HTTP_200_OK)
async def get_schedule(
    schedule_id: str,
    scope:       QueryScope = Depends(get_scope),
    db:          Session    = Depends(get_db),
):
    try:
        obj = (
            db.query(DoctorSchedule)
            .options(joinedload(DoctorSchedule.doctor))
            .filter(
                DoctorSchedule.id          == schedule_id,
                DoctorSchedule.hospital_id == scope.hospital_id,
                DoctorSchedule.is_deleted  == False,
            ).first()
        )
        if not obj:
            raise HTTPException(status_code=404, detail="Schedule not found")
        return JSONResponse({"result": ScheduleRead.from_orm_with_doctor(obj)})
    except Exception as e:
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/api/schedule/{schedule_id}", status_code=status.HTTP_200_OK)
async def update_schedule(
    schedule_id: str,
    schedule:    ScheduleUpdate,
    request:     Request,
    scope:       QueryScope = Depends(get_scope),
    db:          Session    = Depends(get_db),
    user:        User       = Depends(get_current_user),
):
    try:
        obj = db.query(DoctorSchedule).filter(
            DoctorSchedule.id          == schedule_id,
            DoctorSchedule.hospital_id == scope.hospital_id,
            DoctorSchedule.is_deleted  == False,
        ).first()
        if not obj:
            raise HTTPException(status_code=404, detail="Schedule not found")

        update_data = schedule.model_dump(exclude_unset=True)
        new_day = update_data.get("day_of_week")
        if new_day is not None and new_day != obj.day_of_week:
            conflict = db.query(DoctorSchedule).filter(
                DoctorSchedule.doctor_id   == obj.doctor_id,
                DoctorSchedule.day_of_week == new_day,
                DoctorSchedule.id          != obj.id,
                DoctorSchedule.is_deleted  == False,
            ).first()
            if conflict:
                return JSONResponse(status_code=409,
                    content={"error": "Schedule already exists for this doctor on that day"})

        TIME_FIELDS = {"start_time", "end_time", "break_start", "break_end"}
        for key, value in update_data.items():
            if key == "hospital_id":
                continue
            if key in TIME_FIELDS and isinstance(value, str) and value:
                h, m  = value.split(":")
                value = time_type(int(h), int(m))
            setattr(obj, key, value)

        db.commit()
        log_activity(db, user.id, "update_schedule",
                     f"Updated schedule {schedule_id}", request)
        return JSONResponse(content={"success": "Schedule updated successfully"})
    except Exception as e:
        db.rollback()
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/api/schedule/{schedule_id}", status_code=status.HTTP_200_OK)
async def delete_schedule(
    schedule_id: str,
    request:     Request,
    scope:       QueryScope = Depends(get_scope),
    db:          Session    = Depends(get_db),
    user:        User       = Depends(get_current_user),
):
    try:
        obj = db.query(DoctorSchedule).filter(
            DoctorSchedule.id          == schedule_id,
            DoctorSchedule.hospital_id == scope.hospital_id,
            DoctorSchedule.is_deleted  == False,
        ).first()
        if not obj:
            raise HTTPException(status_code=404, detail="Schedule not found")
        db.delete(obj)
        db.commit()
        log_activity(db, user.id, "delete_schedule",
                     f"Deleted schedule {schedule_id}", request)
        return JSONResponse(content={"success": "Schedule deleted successfully"})
    except Exception as e:
        db.rollback()
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/api/doctors/unlinked", status_code=status.HTTP_200_OK)
async def unlinked_doctors(
    scope:  QueryScope    = Depends(get_scope),
    db:     Session       = Depends(get_db),
    user:   User          = Depends(get_current_user),
    search: Optional[str] = Query(None),
    page:   int           = Query(1, ge=1),
    per_page: int         = Query(20, ge=1, le=100),
):
    """
    Returns doctors that have NO user account linked yet (user_id IS NULL).
    Super admin sees all branches.
    Admin sees only their assigned hospital.
    Used by the Create User wizard — Link existing doctor flow.
    """
    print("___________--")
    try:
        q = (
            db.query(Doctor)
            .options(joinedload(Doctor.department))
            .filter(
                Doctor.is_deleted == False,
                Doctor.is_active  == True,
                Doctor.user_id.is_(None),   # ← only unlinked
            )
        )

        # Super admin sees all branches, others scoped to their hospital
        roles = getattr(user, "_roles", [])
        if "super_admin" not in roles:
            q = q.filter(Doctor.hospital_id == scope.hospital_id)

        if search and search.strip():
            s = f"%{search.strip().lower()}%"
            q = q.filter(
                func.lower(Doctor.name).like(s)
                | func.lower(func.coalesce(Doctor.specialization, "")).like(s)
                | func.lower(func.coalesce(Doctor.doctor_code, "")).like(s)
            )

        total   = q.count()
        doctors = q.order_by(Doctor.name).offset((page-1)*per_page).limit(per_page).all()

        return JSONResponse({
            "result": [
                {
                    "id":              str(d.id),
                    "name":            d.name,
                    "doctor_code":     d.doctor_code,
                    "specialization":  d.specialization,
                    "department_name": d.department.name if d.department else None,
                    "phone":           d.phone,
                    "hospital_id":     str(d.hospital_id),
                }
                for d in doctors
            ],
            "total_count": total,
        })
    except Exception as e:
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))


doctor_routes = router
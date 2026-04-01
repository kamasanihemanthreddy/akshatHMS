# routes/feedback.py
from typing import Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func

from auth.auth import get_current_user, get_scope, QueryScope
from database.database import get_db
from models.models import Appointment, Doctor, Feedback, Patient, User
from models.enums import AppointmentStatusEnum
from utils.activity import log_activity
from utils.logger import setup_logger

logger = setup_logger()
router = APIRouter()


def _serialize(f: Feedback) -> dict:
    appt = f.appointment
    return {
        "id":                 str(f.id),
        "appointment_id":     str(f.appointment_id),
        "rating":             f.rating,
        "comments":           f.comments,
        "created_at":         f.created_at.isoformat() if f.created_at else None,
        "patient_name":       appt.patient.name            if appt and appt.patient  else None,
        "patient_code":       appt.patient.patient_code    if appt and appt.patient  else None,
        "doctor_name":        appt.doctor.name             if appt and appt.doctor   else None,
        "doctor_id":          str(appt.doctor_id)          if appt and appt.doctor_id else None,
        "scheduled_at":       appt.scheduled_at.isoformat() if appt and appt.scheduled_at else None,
        "appointment_number": appt.appointment_number       if appt else None,
    }


@router.post("/api/feedback", status_code=201)
async def submit_feedback(
    data:    dict,
    request: Request,
    scope:   QueryScope = Depends(get_scope),
    db:      Session    = Depends(get_db),
    user:    User       = Depends(get_current_user),
):
    appointment_id = data.get("appointment_id")
    rating         = data.get("rating")

    if not appointment_id:
        return JSONResponse(status_code=400, content={"error": "appointment_id is required"})
    if rating is None or not (1 <= int(rating) <= 5):
        return JSONResponse(status_code=400, content={"error": "rating must be 1–5"})

    appt = db.query(Appointment).filter(
        Appointment.id          == appointment_id,
        Appointment.hospital_id == scope.hospital_id,
        Appointment.is_deleted  == False,
    ).first()
    if not appt:
        raise HTTPException(404, "Appointment not found")
    if appt.status != AppointmentStatusEnum.completed:
        return JSONResponse(status_code=400,
            content={"error": "Feedback can only be submitted for completed appointments"})

    existing = db.query(Feedback).filter(Feedback.appointment_id == appointment_id).first()
    if existing:
        return JSONResponse(status_code=409,
            content={"error": "Feedback already submitted for this appointment"})

    fb = Feedback(
        hospital_id    = scope.hospital_id,
        appointment_id = uuid.UUID(str(appointment_id)),
        rating         = int(rating),
        comments       = data.get("comments") or None,
    )
    db.add(fb)
    db.commit()
    db.refresh(fb)
    log_activity(db, user.id, "submit_feedback",
                 f"Feedback submitted for appointment {appointment_id}", request)
    return JSONResponse(status_code=201, content={"success": "Feedback submitted", "id": str(fb.id)})


@router.get("/api/feedback", status_code=200)
async def list_feedback(
    scope:     QueryScope    = Depends(get_scope),
    db:        Session       = Depends(get_db),
    page:      int           = Query(1, ge=1),
    per_page:  int           = Query(20, ge=1, le=100),
    doctor_id: Optional[str] = Query(None),
    rating:    Optional[int] = Query(None, ge=1, le=5),
    user:      User          = Depends(get_current_user),
):
    base_q = (
        db.query(Feedback)
        .join(Appointment, Appointment.id == Feedback.appointment_id)
        .options(
            joinedload(Feedback.appointment).joinedload(Appointment.patient),
            joinedload(Feedback.appointment).joinedload(Appointment.doctor),
        )
        .filter(
            Feedback.hospital_id    == scope.hospital_id,
            Appointment.is_deleted  == False,
        )
    )
    # Doctor only sees their own feedback
    if scope.is_doctor and scope.profile_id:
        base_q = base_q.filter(Appointment.doctor_id == scope.profile_id)
    elif doctor_id:
        base_q = base_q.filter(Appointment.doctor_id == doctor_id)

    if rating:
        base_q = base_q.filter(Feedback.rating == rating)

    total = base_q.count()
    items = base_q.order_by(Feedback.created_at.desc()).offset((page-1)*per_page).limit(per_page).all()
    return JSONResponse({"result": [_serialize(f) for f in items], "total_count": total})


@router.get("/api/feedback/stats", status_code=200)
async def feedback_stats(
    scope: QueryScope = Depends(get_scope),
    db:    Session    = Depends(get_db),
    user:  User       = Depends(get_current_user),
):
    rows = (
        db.query(
            Doctor.id,
            Doctor.name,
            func.round(func.avg(Feedback.rating), 1).label("avg_rating"),
            func.count(Feedback.id).label("total_reviews"),
            func.count(Feedback.id).filter(Feedback.rating == 5).label("five_star"),
        )
        .join(Appointment, Appointment.doctor_id == Doctor.id)
        .join(Feedback, Feedback.appointment_id == Appointment.id)
        .filter(
            Doctor.hospital_id    == scope.hospital_id,
            Doctor.is_deleted     == False,
            Doctor.is_active      == True,
        )
        .group_by(Doctor.id, Doctor.name)
        .order_by(func.avg(Feedback.rating).desc())
        .all()
    )
    overall_avg = db.query(
        func.round(func.avg(Feedback.rating), 1)
    ).join(Appointment, Appointment.id == Feedback.appointment_id).filter(
        Appointment.hospital_id == scope.hospital_id
    ).scalar() or 0
    total = db.query(func.count(Feedback.id)).filter(
        Feedback.hospital_id == scope.hospital_id
    ).scalar() or 0

    return JSONResponse({
        "result": [
            {
                "doctor_id":     str(r.id),
                "doctor_name":   r.name,
                "avg_rating":    float(r.avg_rating or 0),
                "total_reviews": r.total_reviews,
                "five_star":     r.five_star,
            }
            for r in rows
        ],
        "overall_avg":   float(overall_avg),
        "total_reviews": total,
    })


@router.get("/api/feedback/appointment/{appointment_id}", status_code=200)
async def get_feedback_by_appointment(
    appointment_id: str,
    scope:          QueryScope = Depends(get_scope),
    db:             Session    = Depends(get_db),
):
    fb = (
        db.query(Feedback)
        .options(
            joinedload(Feedback.appointment).joinedload(Appointment.patient),
            joinedload(Feedback.appointment).joinedload(Appointment.doctor),
        )
        .filter(
            Feedback.appointment_id == appointment_id,
            Feedback.hospital_id    == scope.hospital_id,
        ).first()
    )
    return JSONResponse({"result": _serialize(fb) if fb else None})


@router.delete("/api/feedback/{feedback_id}", status_code=200)
async def delete_feedback(
    feedback_id: str,
    request:     Request,
    scope:       QueryScope = Depends(get_scope),
    db:          Session    = Depends(get_db),
    user:        User       = Depends(get_current_user),
):
    fb = db.query(Feedback).filter(
        Feedback.id          == feedback_id,
        Feedback.hospital_id == scope.hospital_id,
    ).first()
    if not fb:
        raise HTTPException(404, "Feedback not found")
    db.delete(fb)
    db.commit()
    log_activity(db, user.id, "delete_feedback", f"Deleted feedback {feedback_id}", request)
    return JSONResponse({"success": "Feedback deleted"})


feedback_routes = router
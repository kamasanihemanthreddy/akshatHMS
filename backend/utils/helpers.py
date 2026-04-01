# utils/helpers.py
from functools import lru_cache
from typing import Optional

from fastapi import status
from fastapi.responses import JSONResponse
from argon2 import PasswordHasher
import argon2.exceptions
import pytz
import uuid

from sqlalchemy import func, Date, cast
from sqlalchemy.orm import Session

from config.config import settings
from models.models import Appointment, DoctorSchedule, patient_seq, doctor_seq, staff_seq, appt_seq
from models.enums import AppointmentStatusEnum
from storage.base import Storage
from storage.local import LocalStorage
from utils.logger import setup_logger

from datetime import datetime, timezone, date, timedelta

logger = setup_logger()
ph     = PasswordHasher()

SEQ_MAP = {
    "patient": (patient_seq, settings.PATIENTID_PREFIX),
    "doctor":  (doctor_seq,  settings.DOCTOR_PREFIX),
    "staff":   (staff_seq,   settings.STAFF_PREFIX),
}


# ─────────────────────────────────────────────────────────────────────────────
# Password
# ─────────────────────────────────────────────────────────────────────────────

async def hash_password(password: str) -> str:
    return ph.hash(password)


async def verify_hashed_password(password: str, hashed_password: str) -> bool:
    try:
        return ph.verify(hashed_password, password)
    except argon2.exceptions.VerifyMismatchError:
        return False


# ─────────────────────────────────────────────────────────────────────────────
# Timezone helpers
# ─────────────────────────────────────────────────────────────────────────────

def ist_to_utc(ist_str: str) -> datetime:
    ist = pytz.timezone("Asia/Kolkata")
    utc = pytz.utc
    return ist.localize(datetime.fromisoformat(ist_str)).astimezone(utc)


def utc_to_ist(utc_time: datetime) -> str:
    utc_zone = pytz.utc
    ist_zone = pytz.timezone("Asia/Kolkata")
    if utc_time.tzinfo is None:
        utc_time = utc_zone.localize(utc_time)
    return utc_time.astimezone(ist_zone).strftime("%d %b %Y, %I:%M %p")


# ─────────────────────────────────────────────────────────────────────────────
# Sequential ID generation
# ─────────────────────────────────────────────────────────────────────────────

def generate_unique_id(db: Session, model, user_type: str) -> tuple[str, bool]:
    """
    Atomically fetch the next value from the appropriate PostgreSQL sequence.
    Thread-safe — no race condition possible.
    """
    try:
        user_type = user_type.lower()
        if user_type not in SEQ_MAP:
            raise ValueError(f"Unsupported user type: {user_type}")
        seq, prefix = SEQ_MAP[user_type]
        next_val    = db.execute(seq.next_value()).scalar()
        return f"{prefix}{next_val:07d}", True
    except Exception as e:
        logger.error(f"generate_unique_id failed: {e}")
        return "", False


def generate_sequential_appointment_number(db: Session, booking) -> str:
    """
    Format: APT{DDMMYYYY}{NNNNNNN}
    Example: APT220320260000001
    PostgreSQL sequence — atomic, no collision under concurrency.
    """
    ist_zone = pytz.timezone(settings.APP_TIME_ZONE)
    date_str = booking.scheduled_at.astimezone(ist_zone).strftime("%d%m%Y")
    next_val = db.execute(appt_seq.next_value()).scalar()
    return f"{settings.APPOINTMENT_NUMBER_PREFIX}{date_str}{str(next_val).zfill(7)}"


# ─────────────────────────────────────────────────────────────────────────────
# Appointment booking guards
# ─────────────────────────────────────────────────────────────────────────────

def validate_appointment_booking(
    db:           Session,
    booking,
    scheduled_at: datetime,
) -> Optional[JSONResponse]:
    """
    Runs all pre-booking guards in order.
    Returns a JSONResponse error if any guard fails, None if all pass.

    Guards:
      1. Reject past bookings (5-min buffer)
      2. Slot must exist in the doctor's active schedule
      3. Doctor has not exceeded max_patients for the day
    """
    ist_zone = pytz.timezone(settings.APP_TIME_ZONE)

    # Guard 1 — reject past bookings
    if scheduled_at < datetime.now(timezone.utc) - timedelta(minutes=5):
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "Cannot book an appointment in the past."},
        )

    if not booking.doctor_id:
        return None

    slot_date = scheduled_at.astimezone(ist_zone).date()
    requested = scheduled_at.astimezone(ist_zone).strftime("%H:%M")
    schedule  = _get_schedule_for_doctor(booking.doctor_id, slot_date, db)

    if schedule:
        # Guard 2 — slot must be in schedule
        valid_slots = _generate_time_slots(schedule, slot_date)
        if valid_slots and requested not in valid_slots:
            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content={"error": f"Time slot {requested} is not available for this doctor."},
            )

        # Guard 3 — max patients per day
        if schedule.max_patients:
            booked_count = (
                db.query(func.count(Appointment.id))
                .filter(
                    Appointment.doctor_id  == booking.doctor_id,
                    Appointment.is_deleted == False,
                    Appointment.status.notin_([AppointmentStatusEnum.cancelled]),
                    cast(Appointment.scheduled_at, Date) == slot_date,
                )
                .scalar() or 0
            )
            if booked_count >= schedule.max_patients:
                return JSONResponse(
                    status_code=status.HTTP_409_CONFLICT,
                    content={
                        "error": (
                            f"This doctor is fully booked for {slot_date}. "
                            f"Maximum {schedule.max_patients} patients per day."
                        )
                    },
                )

    return None


# ─────────────────────────────────────────────────────────────────────────────
# Storage
# ─────────────────────────────────────────────────────────────────────────────

@lru_cache
def get_storage() -> Storage:
    provider = settings.FILE_STORAGE_TYPE.lower()
    if provider == "s3":
        # from storage.s3 import S3Storage; return S3Storage()
        return None
    return LocalStorage()


# ─────────────────────────────────────────────────────────────────────────────
# Schedule helpers
# ─────────────────────────────────────────────────────────────────────────────

def _get_schedule_for_doctor(
    doctor_id:   uuid.UUID,
    target_date: date,
    db:          Session,
) -> Optional[DoctorSchedule]:
    """
    Returns the active schedule for a doctor on the given date's weekday.
    Returns None if no active schedule exists — caller treats as no slots.
    """
    day_int = target_date.weekday()   # 0=Mon … 6=Sun
    print(day_int,"------------")
    return (
        db.query(DoctorSchedule)
        .filter(
            DoctorSchedule.doctor_id   == doctor_id,
            DoctorSchedule.day_of_week == day_int,
            DoctorSchedule.is_active   == True,
            DoctorSchedule.is_deleted  == False,   # ← was missing
        )
        .first()
    )


def _get_booked_times(
    doctor_id:   uuid.UUID,
    target_date: date,
    db:          Session,
) -> list:
    """Returns list of datetime.time objects already booked for this doctor on this date."""
    start = datetime.combine(target_date, datetime.min.time())
    end   = datetime.combine(target_date, datetime.max.time())
    appts = (
        db.query(Appointment)
        .filter(
            Appointment.doctor_id    == doctor_id,
            Appointment.scheduled_at >= start,
            Appointment.scheduled_at <= end,
            Appointment.is_deleted   == False,
            Appointment.status       != AppointmentStatusEnum.cancelled,
        )
        .all()
    )
    return [a.scheduled_at.time() for a in appts if a.scheduled_at]


def _generate_time_slots(
    schedule:    DoctorSchedule,
    target_date: date,
) -> list[str]:
    """Generates all HH:MM slot strings for a schedule on a given date, excluding breaks."""
    if not schedule.start_time or not schedule.end_time:
        return []

    start       = datetime.combine(target_date, schedule.start_time)
    end         = datetime.combine(target_date, schedule.end_time)
    break_start = datetime.combine(target_date, schedule.break_start) if schedule.break_start else None
    break_end   = datetime.combine(target_date, schedule.break_end)   if schedule.break_end   else None
    interval    = timedelta(minutes=schedule.interval_minutes or 15)

    slots, cur = [], start
    while cur < end:
        if break_start and break_end and break_start <= cur < break_end:
            cur = break_end
            continue
        slots.append(cur.strftime("%H:%M"))
        cur += interval

    return slots
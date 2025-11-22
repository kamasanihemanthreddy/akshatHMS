from fastapi import status, HTTPException, APIRouter, Depends, Query, Body
from fastapi.responses import JSONResponse
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from database.database import SessionLocal
from models.models import User, Patient, Doctor, Department, DoctorSchedule
from schema.doctor_schema import *
from datetime import datetime, timezone, date
from auth.auth import *
from sqlalchemy import or_
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import joinedload, selectinload
from typing import List
from config.config import settings
# from auth.auth import get_user_from_token, decode_access_token, decode_refresh_token
from utils.helpers import hash_password, verify_hashed_password
from typing import Any, Dict
from utils.helpers import *
from utils.serializer import get_staff_user
from utils.logger import setup_logger
import sys,  os
import uuid
#create logger in the location 
logger = setup_logger()

# Create a database session
db = SessionLocal()

# Create an API router
router = APIRouter()

# Define the OAuth2 password bearer scheme
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/login")

@router.post('/api/doctor/',status_code=status.HTTP_201_CREATED)
async def CreateDoctor(doctor: DoctorCreate, db:Session=Depends(get_db)):
    try:
        generated_id, d_status = generate_unique_id(db,Doctor, 'doctor')
        doctor_id_exists = db.query(Doctor).filter(Doctor.doctor_code == generated_id).all()
        if doctor_id_exists:
            logger.info("Doctor ID already taken, contact admin !!!")
            return JSONResponse(status_code=status.HTTP_226_IM_USED, content={"error":"Doctor ID already taken, contact Admin !!!"})
        if d_status:
            doctor_exists = db.query(Doctor).filter(Doctor.phone == doctor.phone and Doctor.name == doctor.name).all()
            if doctor_exists:
                logger.info("Doctor with the details already exists")
                return JSONResponse(status_code=status.HTTP_226_IM_USED, content={"error":"Doctor Already exists"})
                    
            updated_doctor = doctor.model_copy(update={"doctor_code": generated_id})
            new_doctor = Doctor(**updated_doctor.model_dump())
            db.add(new_doctor)
            db.commit()
            db.refresh(new_doctor)
            logger.info("Doctor created successfully !!!!")
            return JSONResponse(status_code=status.HTTP_201_CREATED, content={"success":"Doctor Created Successfully"})
        else:
            logger.warning("Doctor ID generation Failed")
            return JSONResponse(status_code=status.HTTP_412_PRECONDITION_FAILED, content={"error":"Doctor ID generation Failed"})
    except Exception as e:
        exc_type, exc_obj, exc_tb = sys.exc_info()
        fname = os.path.split(exc_tb.tb_frame.f_code.co_filename)[1]
        logger.error(exc_type, fname, exc_tb.tb_lineno)
        logger.error(str(e))
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,detail=str(e))

#_:None= Depends(has_permission(page="doctor", action="view")),
@router.get('/api/doctor/list',status_code=status.HTTP_200_OK)
async def DoctorList(db: Session = Depends(get_db),
       page: int = Query(1, ge=1), per_page: int = Query(30, ge=1)):
    try:
        offset = (page - 1) * per_page
        doctor = db.query(Doctor).offset(offset).limit(per_page).all()
        total_count = db.query(Doctor).count()
        data = [DoctorRead.model_validate(p).model_dump(mode="json") for p in doctor]
        return JSONResponse({'result':data,'total_count':total_count})
    except Exception as e:
        exc_type, exc_obj, exc_tb = sys.exc_info()
        fname = os.path.split(exc_tb.tb_frame.f_code.co_filename)[1]
        logger.error(exc_type, fname, exc_tb.tb_lineno)
        logger.error(str(e))


@router.post('/api/doctor/schedule',status_code=status.HTTP_201_CREATED)
async def create_doctor_schedule(schedule: DoctorScheduleCreate, db: Session = Depends(get_db)):
    try:
        # Check if the doctor exists
        doctor = db.query(Doctor).filter(Doctor.id == schedule.doctor_id).first()
        if not doctor:
            return JSONResponse(status_code=status.HTTP_404_NOT_FOUND, content={"error": "Doctor not found"})

        # Check if a schedule already exists for the doctor on the specified day
        existing_schedule = db.query(DoctorSchedule).filter(
            DoctorSchedule.doctor_id == schedule.doctor_id,
            DoctorSchedule.day_of_week == schedule.day_of_week
        ).first()
        if existing_schedule:
            return JSONResponse(status_code=status.HTTP_409_CONFLICT, content={"error": "Schedule already exists for this day"})

        new_schedule = DoctorSchedule(**schedule.model_dump())
        db.add(new_schedule)
        db.commit()
        db.refresh(new_schedule)
        return JSONResponse(status_code=status.HTTP_201_CREATED, content={"success": "Schedule created successfully"})
    except Exception as e:
        exc_type, exc_obj, exc_tb = sys.exc_info()
        fname = os.path.split(exc_tb.tb_frame.f_code.co_filename)[1]
        logger.error(exc_type, fname, exc_tb.tb_lineno)
        logger.error(str(e))
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))

@router.get('/api/doctor-department/search',status_code=status.HTTP_200_OK)
async def search_doctor_department(q:str, db:Session= Depends(get_db)):
    try:
        results = db.query(Doctor).options(joinedload(Doctor.department)).filter(
                Doctor.name.ilike(f'%{q}%')
            ).all() #if not doctor has been assigned to the department then it will not return any value
        print(results,"----------------")
        final_result =  [
            {
                "doctor_id": str(doctor.id),
                "doctor_name": doctor.name,
                "specialization": doctor.specialization,
                "department_id": str(doctor.department.id) if doctor.department else None,
                "department_name": doctor.department.name if doctor.department else None,
                "phone": doctor.phone,
                "email": doctor.email,
            }
            for doctor in results
        ]
        return final_result
    except Exception as e:
        print(e)
        return []



@router.get("/api/available-slots",status_code=status.HTTP_200_OK)
async def get_available_slots(doctor_id, date: date, db: Session = Depends(get_db)):
    schedule = get_schedule_for_doctor(doctor_id, date, db)
    if not schedule:
        return {"slots": []}
    
    all_slots = generate_time_slots(schedule, date)

    # Exclude booked ones
    booked = get_booked_times(doctor_id, date, db)
    available = [slot for slot in all_slots if slot not in booked]

    return {"slots": available}


def get_booked_times(doctor_id, date, db: Session):
    start_of_day = datetime.combine(date, datetime.min.time())
    end_of_day = datetime.combine(date, datetime.max.time())

    appointments = (
        db.query(Appointment)
        .filter(
            Appointment.doctor_id == doctor_id,
            Appointment.scheduled_at >= start_of_day,
            Appointment.scheduled_at <= end_of_day,
            Appointment.status != "Cancelled"  # Optional: exclude cancelled
        )
        .all()
    )

    return [appt.scheduled_at.time() for appt in appointments if appt.scheduled_at]

def generate_time_slots(schedule: DoctorSchedule, date: date) -> list[str]:
    if not schedule or not schedule.start_time or not schedule.end_time:
        return []  # Doctor off that day

    slots = []
    start = datetime.combine(date, schedule.start_time)
    end = datetime.combine(date, schedule.end_time)
    break_start = datetime.combine(date, schedule.break_start) if schedule.break_start else None
    break_end = datetime.combine(date, schedule.break_end) if schedule.break_end else None
    interval = timedelta(minutes=schedule.interval_minutes or 15)

    current = start
    while current < end:
        if break_start and break_start <= current < break_end:
            current = break_end
            continue
        slots.append(current.time().strftime('%H:%M'))
        current += interval

    return slots


def get_schedule_for_doctor(doctor_id: uuid.UUID, target_date: date, db: Session):
    day_name = target_date.strftime('%A')  # e.g., 'Monday'
    schedule = (
        db.query(DoctorSchedule)
        .filter_by(doctor_id=doctor_id, day_of_week=day_name)
        .first()
    )

    return schedule

doctor_routes = router
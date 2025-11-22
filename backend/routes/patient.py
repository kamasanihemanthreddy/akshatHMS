from fastapi import status, HTTPException, APIRouter, Depends, Query, Body
from fastapi.responses import JSONResponse
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from database.database import SessionLocal
from models.models import User, Patient, Doctor, Department, Appointment
from schema.schema import *
from datetime import datetime, timezone, date
from auth.auth import *
from sqlalchemy import or_, func, Date, cast, and_
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import joinedload, selectinload
from schema.patient_schema import * 
from typing import List
from config.config import settings
# from auth.auth import get_user_from_token, decode_access_token, decode_refresh_token
from utils.helpers import hash_password, verify_hashed_password
from typing import Any, Dict
from utils.helpers import *
from utils.serializer import get_staff_user
from utils.logger import setup_logger
import os, sys
from models.enums import *



logger = setup_logger()


# Create an API router
router = APIRouter()

# Define the OAuth2 password bearer scheme
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/login")

@router.get("/api/patients/list", response_model=List[PatientRead],
            status_code=status.HTTP_200_OK)
async def get_patients(
    db: Session = Depends(get_db),
    request: Request = None,
    _:None= Depends(has_permission(page="patient", action="view")),
   page: int = Query(1, ge=1), per_page: int = Query(30, ge=1)
):
    """
    Get a list of patients with pagination.
    """
    try:
        offset = (page - 1) * per_page
        patients = db.query(Patient).offset(offset).limit(per_page).all()
        total_count = db.query(Patient).count()
        data = [PatientRead.model_validate(p).model_dump(mode="json") for p in patients]
        return JSONResponse({'result':data,'total_count':total_count})
    except SQLAlchemyError as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    

#_:None= Depends(has_permission('patient','create')),
@router.post('/api/patient',status_code=status.HTTP_201_CREATED)
async def create_patient(patient: PatientCreate,
                         _:None= Depends(has_permission('patient','create')),
                         db: Session = Depends(get_db)
                         ):
    try:
        generated_id, p_status = generate_unique_id(db,Patient, 'patient')
        patient_id_exists = db.query(Patient).filter(Patient.patient_code == generated_id).all()
        if patient_id_exists:
            return JSONResponse(content={"error":"Patient ID already taken contact Admin !!!"})
        if p_status:
            patients_exists = db.query(Patient).filter(Patient.phone == patient.phone and Patient.name == patient.name).all()
            if patients_exists:
                return JSONResponse(content={"error":"Patient Already exists"})
                    
            updated_patient = patient.model_copy(update={"patient_code": generated_id})
            new_patient = Patient(**updated_patient.model_dump())
            db.add(new_patient)
            db.commit()
            db.refresh(new_patient)
            return JSONResponse(status_code=status.HTTP_201_CREATED, content={"success":"Patient Created Successfully"})
        else:
            return JSONResponse(status_code=status.HTTP_412_PRECONDITION_FAILED, content={"error":"Patient ID generation Failed"})
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,detail=str(e))
    

@router.put('/api/patient/{patient_id}',status_code=status.HTTP_201_CREATED)
async def create_patient(patient_id: str, patient: PatientCreate,
                         _:None= Depends(has_permission('patient','update')),
                         db: Session = Depends(get_db)
                         ):
    try:
        patient_id_exists = db.query(Patient).filter(Patient.id == patient_id).first()
        if not patient_id_exists:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role not found")
    
        update_data = patient.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(patient_id_exists,key,value)

        db.commit()
        db.refresh(patient_id_exists)
        return JSONResponse(status_code=status.HTTP_201_CREATED, content={"success":"Patient Updated Successfully"})
        
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,detail=str(e))
    
@router.delete('/api/patient/{patient_id}', status_code=status.HTTP_204_NO_CONTENT)
async def delete_patient(patient_id:str, _:None= Depends(has_permission('patient','delete')), db:Session = Depends(get_db)):
    try:
        patient_id_obj = db.query(Patient).filter(Patient.id == patient_id).first()
        if not patient_id_obj:
            return JSONResponse(status_code=status.HTTP_404_NOT_FOUND, content={"error":"Patient ID not Found"})

        db.delete(patient_id_obj)
        db.commit()
        return JSONResponse(status_code=status.HTTP_201_CREATED, content={"success":"Patient deleted Successfully"})
    except Exception as e:
        print(e)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,detail=str(e))

@router.post('/api/bookappointment')
async def book_appointment(booking: AppointmentCreate, db: Session = Depends(get_db)):
    try:
        appointment_number =  generate_sequential_appointment_number(db)
        updated_appointment = booking.model_copy(update={"appointment_number": appointment_number})
        new_appointment = Appointment(**updated_appointment.model_dump())
        db.add(new_appointment)
        db.commit()
        db.refresh(new_appointment)
        return JSONResponse(content={"success":f"Appointment Booked successfully - {appointment_number}"})
    except Exception as e:
        exc_type, exc_obj, exc_tb = sys.exc_info()
        fname = os.path.split(exc_tb.tb_frame.f_code.co_filename)[1]
        logger.error(exc_type, fname, exc_tb.tb_lineno)
        logger.error(str(e))
        return JSONResponse(content={"error":str(e)})

@router.get('/api/booking',status_code=status.HTTP_200_OK)
async def appointment_booking_today(booking_type:BookingTypeEnum, 
                                    page: int = Query(1, ge=1),
                                    page_size: int = Query(10, ge=1),
                                    db: Session = Depends(get_db)):
    context ={}
    try:
        if booking_type =='today':
           query = db.query(Appointment)\
           .options(joinedload(Appointment.patient), joinedload(Appointment.doctor))\
           .filter(cast(Appointment.created_at, Date) ==date.today())
           appointments = query.order_by(Appointment.created_at.asc()).all()
           context['total_count'] = len(appointments)
           context['result'] =  [
                    {
                        "id": str(appt.id),  # UUID to string
                        "appointment_number": appt.appointment_number,
                        "scheduled_at": appt.scheduled_at.isoformat() if appt.scheduled_at else None,
                        "status": appt.status,
                        "reason": appt.reason,
                        "created_at": appt.created_at.isoformat(),
                        "patient_code": str(appt.patient.patient_code) if appt.patient.patient_code else None,
                        "patient_name": appt.patient.name if appt.patient else None,
                        "doctor_id": str(appt.doctor_id) if appt.doctor_id else None,
                        "doctor_name": appt.doctor.name if appt.doctor else None,
                    }
                    for appt in appointments
                ]
           return JSONResponse(status_code=status.HTTP_200_OK,content={'context':context})
        if booking_type =='all':
            offset = (page - 1) * page_size
            query = db.query(Appointment)\
            .options(joinedload(Appointment.patient), joinedload(Appointment.doctor))
            context['total_count'] = query.order_by(None).count()
            appointments = query.order_by(Appointment.created_at.desc()).offset(offset).limit(page_size).all()
            
            context['result'] =  [
                    {
                        "id": str(appt.id),  # UUID to string
                        "scheduled_at": appt.scheduled_at.isoformat() if appt.scheduled_at else None,
                        "status": appt.status,
                        "reason": appt.reason,
                        "created_at": appt.created_at.isoformat(),
                        "scheduled_at":appt.scheduled_at.isoformat(),
                        "patient_id": str(appt.patient_id) if appt.patient_id else None,
                        "patient_code": appt.patient.patient_code if appt.patient.patient_code else None,
                        "patient_name": appt.patient.name if appt.patient else None,
                        "doctor_id": str(appt.doctor_id) if appt.doctor_id else None,
                        "doctor_name": appt.doctor.name if appt.doctor else None,
                    }
                    for appt in appointments
                ]
            return JSONResponse(status_code=status.HTTP_200_OK,content={'context':context})
    except Exception as e:
        exc_type, exc_obj, exc_tb = sys.exc_info()
        fname = os.path.split(exc_tb.tb_frame.f_code.co_filename)[1]
        logger.error(exc_type, fname, exc_tb.tb_lineno)
        logger.error(str(e))
        return JSONResponse(content={"error":str(e)})


@router.get('/api/patients/search', status_code=status.HTTP_200_OK)
async def search_patient(q: str, db: Session = Depends(get_db)):
    try:
        results = db.query(Patient).filter(
                Patient.name.ilike(f"%{q}%") | Patient.phone.ilike(f"%{q}%") | Patient.patient_code.ilike(f"%{q}%")
            ).limit(10).all()
        return  results
    except Exception as e:
        return list()

@router.post('/api/patient/medicalrecords', status_code=status.HTTP_200_OK, response_model=None)
async def medicalRecords(medical_records: MedicalRecordCreate, db: Session = Depends(get_db)):
    try:
        medical_create =  MedicalRecord(**medical_records.model_dump())
        db.add(medical_create)
        db.commit()
        db.refresh(medical_create)
        logger.info(f"Medical Record for {str(medical_create.id)} has been created")
        return JSONResponse(content={"success":"Records updated successfully"}) 
    except Exception as e:
        exc_type, exc_obj, exc_tb = sys.exc_info()
        fname = os.path.split(exc_tb.tb_frame.f_code.co_filename)[1]
        logger.error(exc_type, fname, exc_tb.tb_lineno)
        logger.error(str(e))
        return JSONResponse(content={"error":str(e)})

@router.get('/api/patient/appointment/medicalrecords/{apt_id}', status_code=status.HTTP_200_OK)
async def getAppointmentMedicalRecords(apt_id: str, db: Session = Depends(get_db)):
    try:
        result_obj =  db.query(MedicalRecord).filter(MedicalRecord.appointment_id == apt_id).all()
        data = [MedicalRecordRead.model_validate(p).model_dump(mode="json") for p in result_obj]
        return JSONResponse(content={'result':data})
    except Exception as e:
        exc_type, exc_obj, exc_tb = sys.exc_info()
        fname = os.path.split(exc_tb.tb_frame.f_code.co_filename)[1]
        logger.error(exc_type, fname, exc_tb.tb_lineno)
        logger.error(str(e))
        return JSONResponse(content={"error":str(e)})

patient_routes = router 
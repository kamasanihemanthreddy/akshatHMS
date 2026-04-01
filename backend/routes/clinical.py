# routes/clinical.py
from datetime import datetime, timezone, date
from typing import Optional
import uuid

from fastapi import (
    APIRouter, Depends, File, Form, HTTPException,
    Query, Request, UploadFile, status,
)
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func

from auth.auth import get_current_user, get_scope, QueryScope
from database.database import get_db
from models.enums import (
    AppointmentStatusEnum, BillingStatusEnum,
    LabTestTypeEnum, NotificationTypeEnum,
)
from models.models import (
    Appointment, AppointmentNote, Billing, Doctor,
    LabRecord, MedicalRecord, Patient, Prescription,
    User, Vital,
)
from routes.notifications import create_notification
from schema.lab_records import LabRecordOut
from schema.patient_schema import VitalCreate, VitalUpdate, _serialize_vital
from storage.base import Storage
from utils.activity import log_activity
from utils.logger import setup_logger

logger = setup_logger()
router = APIRouter()

ACCEPTED_MIME = {
    "application/pdf",
    "image/jpeg", "image/png", "image/webp",
    "image/gif", "image/tiff", "image/bmp",
}


def storage_dep() -> Storage:
    from utils.helpers import get_storage
    return get_storage()


# ─────────────────────────────────────────────────────────────────────────────
# Serialisers
# ─────────────────────────────────────────────────────────────────────────────

def _serialize_prescription(p: Prescription) -> dict:
    return {
        "id":                   str(p.id),
        "medical_record_id":    str(p.medical_record_id),
        "medication_name":      p.medication_name,
        "dosage":               p.dosage,
        "frequency":            p.frequency,
        "duration_days":        p.duration_days,
        "instructions":         p.instructions,
        "prescription_details": p.prescription_details,
        "issued_at":            p.issued_at.isoformat()  if p.issued_at  else None,
        "created_at":           p.created_at.isoformat() if p.created_at else None,
    }


def _serialize_medical_record(r: MedicalRecord, include_prescriptions: bool = True) -> dict:
    data = {
        "id":             str(r.id),
        "patient_id":     str(r.patient_id),
        "doctor_id":      str(r.doctor_id)      if r.doctor_id      else None,
        "appointment_id": str(r.appointment_id) if r.appointment_id else None,
        "diagnosis":      r.diagnosis,
        "treatment":      r.treatment,
        "notes":          r.notes,
        "follow_up_date": r.follow_up_date.isoformat() if r.follow_up_date else None,
        "created_at":     r.created_at.isoformat()     if r.created_at     else None,
        "updated_at":     r.updated_at.isoformat()     if r.updated_at     else None,
    }
    if include_prescriptions:
        data["prescriptions"] = [_serialize_prescription(p) for p in (r.prescriptions or [])]
    return data


def _serialize_note(n: AppointmentNote) -> dict:
    return {
        "id":          str(n.id),
        "note":        n.note,
        "step":        n.step,
        "ref_table":   n.ref_table,
        "ref_id":      str(n.ref_id) if n.ref_id else None,
        "created_at":  n.created_at.isoformat() if n.created_at else None,
        "created_by":  str(n.created_by)        if n.created_by else None,
        "author_name": (n.creator.full_name or n.creator.username) if n.creator else None,
    }


def _serialize_billing(b: Billing) -> dict:
    return {
        "id":             str(b.id),
        "patient_id":     str(b.patient_id),
        "appointment_id": str(b.appointment_id) if b.appointment_id else None,
        "invoice_number": b.invoice_number,
        "total_amount":   float(b.total_amount)  if b.total_amount  is not None else None,
        "paid_amount":    float(b.paid_amount)   if b.paid_amount   is not None else None,
        "discount":       float(b.discount)      if b.discount      is not None else None,
        "tax":            float(b.tax)            if b.tax           is not None else None,
        "due_date":       b.due_date.isoformat()  if b.due_date      else None,
        "paid_at":        b.paid_at.isoformat()   if b.paid_at       else None,
        "payment_method": b.payment_method.value  if b.payment_method else None,
        "notes":          b.notes,
        "status":         b.status.value          if b.status        else None,
        "created_at":     b.created_at.isoformat() if b.created_at  else None,
        "updated_at":     b.updated_at.isoformat() if b.updated_at  else None,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Medical Records
# ─────────────────────────────────────────────────────────────────────────────

@router.post("/api/patient/medicalrecords", status_code=status.HTTP_201_CREATED)
async def create_medical_record(
    data:    dict,
    request: Request,
    scope:   QueryScope = Depends(get_scope),
    db:      Session    = Depends(get_db),
    user:    User       = Depends(get_current_user),
):
    try:
        patient_id     = data.get("patient_id")
        appointment_id = data.get("appointment_id")
        if not patient_id:
            return JSONResponse(status_code=400, content={"error": "patient_id is required"})

        patient = db.query(Patient).filter(
            Patient.id          == patient_id,
            Patient.hospital_id == scope.hospital_id,
            Patient.is_deleted  == False,
        ).first()
        if not patient:
            return JSONResponse(status_code=404, content={"error": "Patient not found"})

        if appointment_id:
            existing = db.query(MedicalRecord).filter(
                MedicalRecord.appointment_id == appointment_id
            ).first()
            if existing:
                return JSONResponse(status_code=409,
                    content={"error": "Medical record already exists for this appointment",
                             "id": str(existing.id)})

        follow_up = data.get("follow_up_date")
        record = MedicalRecord(
            hospital_id    = scope.hospital_id,
            patient_id     = uuid.UUID(str(patient_id)),
            doctor_id      = uuid.UUID(str(data["doctor_id"])) if data.get("doctor_id") else None,
            appointment_id = uuid.UUID(str(appointment_id))    if appointment_id         else None,
            diagnosis      = data.get("diagnosis")  or None,
            treatment      = data.get("treatment")  or None,
            notes          = data.get("notes")       or None,
            follow_up_date = date.fromisoformat(follow_up) if follow_up else None,
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        patient = db.query(Patient).filter(Patient.id == patient_id).first()
        if patient and patient.user_id:
            _d = date.today()
            date_str = f"{_d.day} {_d.strftime('%b %Y')}"
            await create_notification(
                db, patient.user_id,
                NotificationTypeEnum.appointment,
                "Clinical notes added 📋",
                f"Your doctor has added clinical notes from your visit on {date_str}. "
                f"You can view your diagnosis and treatment plan in your profile.",
                hospital_id=scope.hospital_id,
            )
        log_activity(db, user.id, "create_medical_record",
                     f"Created medical record for patient {patient_id}", request)
        return JSONResponse(status_code=201,
            content={"success": "Medical record created",
                     "result": _serialize_medical_record(record)})
    except Exception as e:
        db.rollback()
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/api/patient/appointment/medicalrecords/{appointment_id}", status_code=200)
async def get_medical_records_by_appointment(
    appointment_id: str,
    scope:          QueryScope = Depends(get_scope),
    db:             Session    = Depends(get_db),
):
    try:
        records = (
            db.query(MedicalRecord)
            .options(joinedload(MedicalRecord.prescriptions))
            .filter(
                MedicalRecord.appointment_id == appointment_id,
                MedicalRecord.hospital_id    == scope.hospital_id,
            )
            .order_by(MedicalRecord.created_at.desc()).all()
        )
        return JSONResponse(content={"result": [_serialize_medical_record(r) for r in records]})
    except Exception as e:
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/api/patient/{patient_id}/medicalrecords", status_code=200)
async def get_patient_medical_records(
    patient_id: str,
    scope:      QueryScope = Depends(get_scope),
    page:       int        = Query(1, ge=1),
    per_page:   int        = Query(10, ge=1),
    db:         Session    = Depends(get_db),
):
    try:
        query = (
            db.query(MedicalRecord)
            .options(joinedload(MedicalRecord.prescriptions))
            .filter(
                MedicalRecord.patient_id  == patient_id,
                MedicalRecord.hospital_id == scope.hospital_id,
            )
            .order_by(MedicalRecord.created_at.desc())
        )
        total   = query.count()
        records = query.offset((page - 1) * per_page).limit(per_page).all()
        return JSONResponse(content={
            "result":      [_serialize_medical_record(r) for r in records],
            "total_count": total,
        })
    except Exception as e:
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/api/medical-record/{record_id}", status_code=200)
async def update_medical_record(
    record_id: str,
    data:      dict,
    request:   Request,
    scope:     QueryScope = Depends(get_scope),
    db:        Session    = Depends(get_db),
    user:      User       = Depends(get_current_user),
):
    try:
        record = (
            db.query(MedicalRecord)
            .options(joinedload(MedicalRecord.prescriptions))
            .filter(
                MedicalRecord.id          == record_id,
                MedicalRecord.hospital_id == scope.hospital_id,
            ).first()
        )
        if not record:
            raise HTTPException(status_code=404, detail="Medical record not found")

        if "diagnosis"      in data: record.diagnosis  = data["diagnosis"]  or None
        if "treatment"      in data: record.treatment  = data["treatment"]  or None
        if "notes"          in data: record.notes      = data["notes"]      or None
        if "doctor_id"      in data:
            record.doctor_id = uuid.UUID(str(data["doctor_id"])) if data["doctor_id"] else None
        if "follow_up_date" in data:
            record.follow_up_date = (
                date.fromisoformat(data["follow_up_date"]) if data["follow_up_date"] else None
            )
        db.commit()
        db.refresh(record)
        log_activity(db, user.id, "update_medical_record",
                     f"Updated medical record {record_id}", request)
        return JSONResponse(content={"success": "Medical record updated",
                                     "result": _serialize_medical_record(record)})
    except Exception as e:
        db.rollback()
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/api/medical-record/{record_id}", status_code=200)
async def delete_medical_record(
    record_id: str,
    request:   Request,
    scope:     QueryScope = Depends(get_scope),
    db:        Session    = Depends(get_db),
    user:      User       = Depends(get_current_user),
):
    try:
        record = db.query(MedicalRecord).filter(
            MedicalRecord.id          == record_id,
            MedicalRecord.hospital_id == scope.hospital_id,
        ).first()
        if not record:
            raise HTTPException(status_code=404, detail="Medical record not found")
        db.delete(record)
        db.commit()
        log_activity(db, user.id, "delete_medical_record",
                     f"Deleted medical record {record_id}", request)
        return JSONResponse(content={"success": "Medical record deleted"})
    except Exception as e:
        db.rollback()
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))


# ─────────────────────────────────────────────────────────────────────────────
# Prescriptions
# ─────────────────────────────────────────────────────────────────────────────

@router.post("/api/medical-record/{record_id}/prescription", status_code=201)
async def add_prescription(
    record_id: str,
    data:      dict,
    request:   Request,
    scope:     QueryScope = Depends(get_scope),
    db:        Session    = Depends(get_db),
    user:      User       = Depends(get_current_user),
):
    try:
        record = db.query(MedicalRecord).filter(
            MedicalRecord.id          == record_id,
            MedicalRecord.hospital_id == scope.hospital_id,
        ).first()
        if not record:
            raise HTTPException(status_code=404, detail="Medical record not found")
        if not data.get("medication_name"):
            return JSONResponse(status_code=400, content={"error": "medication_name is required"})

        rx = Prescription(
            hospital_id          = scope.hospital_id,
            medical_record_id    = record.id,
            medication_name      = data.get("medication_name"),
            dosage               = data.get("dosage")               or None,
            frequency            = data.get("frequency")            or None,
            duration_days        = data.get("duration_days"),
            instructions         = data.get("instructions")         or None,
            prescription_details = data.get("prescription_details") or None,
            issued_at            = datetime.now(timezone.utc),
        )
        db.add(rx)
        db.commit()
        db.refresh(rx)
        med_record = db.query(MedicalRecord).filter(
            MedicalRecord.id == record_id
        ).first()
        if med_record:
            patient = db.query(Patient).filter(Patient.id == med_record.patient_id).first()
            if patient and patient.user_id:
                # Count total prescriptions on this record for a richer message
                total_rx = len(med_record.prescriptions or [])
                extra    = f" and {total_rx - 1} more" if total_rx > 1 else ""
                await create_notification(
                    db, patient.user_id,
                    NotificationTypeEnum.appointment,
                    "Prescription ready 💊",
                    f"Your prescription has been added: {rx.medication_name}{extra}. "
                    f"Please collect your medicines from the pharmacy.",
                    hospital_id=scope.hospital_id,
                )
        log_activity(db, user.id, "add_prescription",
                     f"Added prescription '{rx.medication_name}' to record {record_id}", request)
        return JSONResponse(status_code=201,
            content={"success": "Prescription added", "result": _serialize_prescription(rx)})
    except Exception as e:
        db.rollback()
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/api/prescription/{prescription_id}", status_code=200)
async def update_prescription(
    prescription_id: str,
    data:            dict,
    request:         Request,
    scope:           QueryScope = Depends(get_scope),
    db:              Session    = Depends(get_db),
    user:            User       = Depends(get_current_user),
):
    try:
        rx = db.query(Prescription).filter(
            Prescription.id          == prescription_id,
            Prescription.hospital_id == scope.hospital_id,
        ).first()
        if not rx:
            raise HTTPException(status_code=404, detail="Prescription not found")
        if "medication_name"      in data: rx.medication_name      = data["medication_name"]      or None
        if "dosage"               in data: rx.dosage               = data["dosage"]               or None
        if "frequency"            in data: rx.frequency            = data["frequency"]            or None
        if "duration_days"        in data: rx.duration_days        = data["duration_days"]
        if "instructions"         in data: rx.instructions         = data["instructions"]         or None
        if "prescription_details" in data: rx.prescription_details = data["prescription_details"] or None
        db.commit()
        db.refresh(rx)
        log_activity(db, user.id, "update_prescription",
                     f"Updated prescription {prescription_id}", request)
        return JSONResponse(content={"success": "Prescription updated",
                                     "result": _serialize_prescription(rx)})
    except Exception as e:
        db.rollback()
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/api/prescription/{prescription_id}", status_code=200)
async def delete_prescription(
    prescription_id: str,
    request:         Request,
    scope:           QueryScope = Depends(get_scope),
    db:              Session    = Depends(get_db),
    user:            User       = Depends(get_current_user),
):
    try:
        rx = db.query(Prescription).filter(
            Prescription.id          == prescription_id,
            Prescription.hospital_id == scope.hospital_id,
        ).first()
        if not rx:
            raise HTTPException(status_code=404, detail="Prescription not found")
        db.delete(rx)
        db.commit()
        log_activity(db, user.id, "delete_prescription",
                     f"Deleted prescription {prescription_id}", request)
        return JSONResponse(content={"success": "Prescription deleted"})
    except Exception as e:
        db.rollback()
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))


# ─────────────────────────────────────────────────────────────────────────────
# Vitals
# ─────────────────────────────────────────────────────────────────────────────

@router.get("/api/patient/{patient_id}/vitals", status_code=status.HTTP_200_OK)
async def get_patient_vitals(
    patient_id:     str,
    scope:          QueryScope    = Depends(get_scope),
    appointment_id: Optional[str] = Query(None),
    page:           int           = Query(1, ge=1),
    per_page:       int           = Query(20, ge=1),
    db:             Session       = Depends(get_db),
):
    try:
        patient = db.query(Patient).filter(
            Patient.id          == patient_id,
            Patient.hospital_id == scope.hospital_id,
            Patient.is_deleted  == False,
        ).first()
        if not patient:
            raise HTTPException(status_code=404, detail="Patient not found")

        query = db.query(Vital).filter(
            Vital.patient_id  == patient_id,
            Vital.hospital_id == scope.hospital_id,
            Vital.is_deleted  == False,
        )
        if appointment_id:
            query = query.filter(Vital.appointment_id == appointment_id)

        total  = query.count()
        vitals = (
            query.order_by(Vital.measured_at.desc())
            .offset((page - 1) * per_page).limit(per_page).all()
        )
        return JSONResponse({"result": [_serialize_vital(v) for v in vitals],
                             "total_count": total})
    except Exception as e:
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/api/patient/{patient_id}/vitals", status_code=status.HTTP_201_CREATED)
async def create_patient_vital(
    patient_id: str,
    vital:      VitalCreate,
    request:    Request,
    scope:      QueryScope = Depends(get_scope),
    db:         Session    = Depends(get_db),
    user:       User       = Depends(get_current_user),
):
    try:
        patient = db.query(Patient).filter(
            Patient.id          == patient_id,
            Patient.hospital_id == scope.hospital_id,
            Patient.is_deleted  == False,
        ).first()
        if not patient:
            raise HTTPException(status_code=404, detail="Patient not found")

        if vital.appointment_id:
            appt = db.query(Appointment).filter(
                Appointment.id          == vital.appointment_id,
                Appointment.patient_id  == patient_id,
                Appointment.hospital_id == scope.hospital_id,
                Appointment.is_deleted  == False,
            ).first()
            if not appt:
                raise HTTPException(status_code=404,
                                    detail="Appointment not found for this patient")

        new_vital = Vital(**{
            **vital.model_dump(exclude={"measured_at"}),
            "hospital_id": scope.hospital_id,
            "patient_id":  uuid.UUID(patient_id),
            "measured_at": datetime.fromisoformat(vital.measured_at.replace("Z", "+00:00")),
        })
        db.add(new_vital)
        db.commit()
        db.refresh(new_vital)
        log_activity(db, user.id, "create_vital",
                     f"Recorded vitals for patient {patient_id}", request)
        return JSONResponse(status_code=201,
            content={"success": "Vital recorded successfully", "id": str(new_vital.id)})
    except Exception as e:
        db.rollback()
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/api/patient/{patient_id}/vitals/{vital_id}", status_code=status.HTTP_200_OK)
async def update_patient_vital(
    patient_id: str,
    vital_id:   str,
    vital:      VitalUpdate,
    request:    Request,
    scope:      QueryScope = Depends(get_scope),
    db:         Session    = Depends(get_db),
    user:       User       = Depends(get_current_user),
):
    try:
        obj = db.query(Vital).filter(
            Vital.id          == vital_id,
            Vital.patient_id  == patient_id,
            Vital.hospital_id == scope.hospital_id,
            Vital.is_deleted  == False,
        ).first()
        if not obj:
            raise HTTPException(status_code=404, detail="Vital not found")

        update_data = vital.model_dump(exclude_unset=True)
        if "measured_at" in update_data and isinstance(update_data["measured_at"], str):
            update_data["measured_at"] = datetime.fromisoformat(
                update_data["measured_at"].replace("Z", "+00:00")
            )
        for key, value in update_data.items():
            setattr(obj, key, value)
        db.commit()
        log_activity(db, user.id, "update_vital",
                     f"Updated vital {vital_id} for patient {patient_id}", request)
        return JSONResponse(content={"success": "Vital updated successfully"})
    except Exception as e:
        db.rollback()
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/api/patient/{patient_id}/vitals/{vital_id}", status_code=status.HTTP_200_OK)
async def delete_patient_vital(
    patient_id: str,
    vital_id:   str,
    request:    Request,
    scope:      QueryScope = Depends(get_scope),
    db:         Session    = Depends(get_db),
    user:       User       = Depends(get_current_user),
):
    try:
        obj = db.query(Vital).filter(
            Vital.id          == vital_id,
            Vital.patient_id  == patient_id,
            Vital.hospital_id == scope.hospital_id,
            Vital.is_deleted  == False,
        ).first()
        if not obj:
            raise HTTPException(status_code=404, detail="Vital not found")
        db.delete(obj)
        db.commit()
        log_activity(db, user.id, "delete_vital",
                     f"Deleted vital {vital_id} for patient {patient_id}", request)
        return JSONResponse(content={"success": "Vital deleted successfully"})
    except Exception as e:
        db.rollback()
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))


# ─────────────────────────────────────────────────────────────────────────────
# Lab Records
# ─────────────────────────────────────────────────────────────────────────────

@router.post("/api/lab-records/upload", status_code=status.HTTP_201_CREATED)
async def create_lab_record(
    patient_id:     uuid.UUID           = Form(...),
    test_type:      LabTestTypeEnum     = Form(...),
    collected_at:   datetime            = Form(...),
    result:         Optional[str]       = Form(None),
    doctor_id:      Optional[uuid.UUID] = Form(None),
    appointment_id: Optional[uuid.UUID] = Form(None),
    file:           UploadFile          = File(...),
    request:        Request             = None,
    storage:        Storage             = Depends(storage_dep),
    scope:          QueryScope          = Depends(get_scope),
    db:             Session             = Depends(get_db),
    user:           User                = Depends(get_current_user),
):
    try:
        ct = (file.content_type or "").lower()
        if ct not in ACCEPTED_MIME:
            raise HTTPException(status_code=400, detail=f"Unsupported file type: {ct}")

        file_bytes = await file.read()
        if not file_bytes:
            raise HTTPException(status_code=400, detail="Uploaded file is empty")
        await file.seek(0)

        public_url = await storage.save_upload(
            upload     = file,
            key_prefix = f"lab-reports/{patient_id}",
            filename   = file.filename or "report.bin",
        )

        rec = LabRecord(
            hospital_id    = scope.hospital_id,
            patient_id     = patient_id,
            doctor_id      = doctor_id,
            appointment_id = appointment_id,
            test_type      = test_type,
            result         = result,
            report_url     = public_url,
            file_name      = file.filename,
            mime_type      = ct,
            file_size      = len(file_bytes),
            collected_at   = collected_at,
        )
        db.add(rec)
        db.commit()
        db.refresh(rec)

        patient = db.query(Patient).filter(Patient.id == patient_id).first()
        if patient and patient.user_id:
            test_label = test_type.value.replace("_", " ").title()  # e.g. "Blood Report"
            await create_notification(
                db, patient.user_id,
                NotificationTypeEnum.lab_result,
                f"{test_label} uploaded 🧪",
                f"Your {test_label} report has been uploaded and is ready to view. "
                f"Open your profile to download or view the report.",
                hospital_id=scope.hospital_id,
            )

        log_activity(db, user.id, "upload_lab_record",
                     f"Uploaded {test_type.value} lab record for patient {patient_id}", request)
        return {"result": f"Lab record uploaded — {test_type.value}", "id": str(rec.id)}
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/api/lab-reports", status_code=status.HTTP_200_OK)
async def list_lab_records(
    patient_id: uuid.UUID,
    scope:      QueryScope                = Depends(get_scope),
    test_type:  Optional[LabTestTypeEnum] = None,
    start:      Optional[datetime]        = None,
    end:        Optional[datetime]        = None,
    q:          Optional[str]             = None,
    limit:      int                       = Query(10, ge=1, le=200),
    offset:     int                       = Query(0, ge=0),
    db:         Session                   = Depends(get_db),
):
    try:
        qry = db.query(LabRecord).filter(
            LabRecord.patient_id  == patient_id,
            LabRecord.hospital_id == scope.hospital_id,
            LabRecord.is_deleted == False
        )
        if test_type: qry = qry.filter(LabRecord.test_type == test_type)
        if start:     qry = qry.filter(LabRecord.collected_at >= start)
        if end:       qry = qry.filter(LabRecord.collected_at <= end)
        if q:         qry = qry.filter(LabRecord.result.ilike(f"%{q}%"))
        records = qry.order_by(LabRecord.collected_at.desc()).offset(offset).limit(limit).all()
        data    = [LabRecordOut.model_validate(r).model_dump(mode="json") for r in records]
        return JSONResponse({"result": data})
    except Exception as e:
        logger.error(str(e))
        return JSONResponse({"error": str(e)})


@router.get("/api/lab-records/{id}/file", status_code=200)
async def get_lab_record_file(
    id:      uuid.UUID,
    scope:   QueryScope = Depends(get_scope),
    db:      Session    = Depends(get_db),
    storage: Storage    = Depends(storage_dep),
    user:    User       = Depends(get_current_user),
):
    rec = db.query(LabRecord).filter(
        LabRecord.id          == id,
        LabRecord.hospital_id == scope.hospital_id,
    ).first()
    if not rec:
        raise HTTPException(404, "Lab record not found")
    if not rec.report_url:
        raise HTTPException(404, "No file attached to this lab record")

    url = rec.report_url
    if url.startswith("//lab-reports/"):
        url = url.replace("//lab-reports/", "/lab-files/", 1)
    elif url.startswith("/lab-reports/"):
        url = url.replace("/lab-reports/", "/lab-files/", 1)

    try:
        file_bytes = await storage.read(url)
    except Exception as e:
        logger.error(f"Lab file read failed for {id}: {e}")
        raise HTTPException(404, "File not found on server.")

    if not file_bytes:
        raise HTTPException(404, "File is empty")

    mime      = rec.mime_type or "application/octet-stream"
    safe_name = (rec.file_name or f"lab-report-{id}").replace('"', "").replace("\\", "")
    return StreamingResponse(iter([file_bytes]), media_type=mime, headers={
        "Content-Disposition":    f'inline; filename="{safe_name}"',
        "Content-Length":         str(len(file_bytes)),
        "Cache-Control":          "no-store",
        "Pragma":                 "no-cache",
        "X-Content-Type-Options": "nosniff",
    })


@router.delete("/api/lab-records/{id}", status_code=status.HTTP_200_OK)
async def delete_lab_record(
    id:      uuid.UUID,
    request: Request,
    scope:   QueryScope = Depends(get_scope),
    db:      Session    = Depends(get_db),
    storage: Storage    = Depends(storage_dep),
    user:    User       = Depends(get_current_user),
):
    rec = db.query(LabRecord).filter(
        LabRecord.id          == id,
        LabRecord.hospital_id == scope.hospital_id,
    ).first()
    if not rec:
        raise HTTPException(404, "Not found")
    try:
        await storage.delete(url=rec.report_url)
    except Exception:
        pass
    db.delete(rec)
    db.commit()
    log_activity(db, user.id, "delete_lab_record", f"Deleted lab record {id}", request)
    return JSONResponse({"success": "Lab record deleted"})


@router.get("/api/lab-records/{id}", status_code=status.HTTP_200_OK)
def get_lab_record(
    id:    uuid.UUID,
    scope: QueryScope = Depends(get_scope),
    db:    Session    = Depends(get_db),
):
    rec = db.query(LabRecord).filter(
        LabRecord.id          == id,
        LabRecord.hospital_id == scope.hospital_id,
    ).first()
    if not rec:
        raise HTTPException(404, "Not found")
    return {"result": LabRecordOut.model_validate(rec).model_dump(mode="json")}


# ─────────────────────────────────────────────────────────────────────────────
# Billing
# ─────────────────────────────────────────────────────────────────────────────

@router.post("/api/billing", status_code=201)
async def create_billing(
    data:    dict,
    request: Request,
    scope:   QueryScope = Depends(get_scope),
    db:      Session    = Depends(get_db),
    user:    User       = Depends(get_current_user),
):
    try:
        patient_id     = data.get("patient_id")
        appointment_id = data.get("appointment_id")
        if not patient_id:
            return JSONResponse(status_code=400, content={"error": "patient_id is required"})

        patient = db.query(Patient).filter(
            Patient.id          == patient_id,
            Patient.hospital_id == scope.hospital_id,
            Patient.is_deleted  == False,
        ).first()
        if not patient:
            return JSONResponse(status_code=404, content={"error": "Patient not found"})

        if appointment_id:
            existing = db.query(Billing).filter(
                Billing.appointment_id == appointment_id
            ).first()
            if existing:
                return JSONResponse(status_code=409,
                    content={"error": "Billing already exists for this appointment",
                             "id": str(existing.id)})

        try:
            bill_status = BillingStatusEnum(data.get("status", "pending"))
        except ValueError:
            bill_status = BillingStatusEnum.pending

        billing = Billing(
            hospital_id    = scope.hospital_id,
            patient_id     = uuid.UUID(str(patient_id)),
            appointment_id = uuid.UUID(str(appointment_id)) if appointment_id else None,
            total_amount   = data.get("total_amount"),
            paid_amount    = data.get("paid_amount",  0),
            discount       = data.get("discount",     0),
            tax            = data.get("tax",          0),
            payment_method = data.get("payment_method") or None,
            notes          = data.get("notes")          or None,
            due_date       = datetime.fromisoformat(data["due_date"]) if data.get("due_date") else None,
            paid_at        = datetime.fromisoformat(data["paid_at"])  if data.get("paid_at")  else None,
            status         = bill_status,
        )
        db.add(billing)
        db.commit()
        db.refresh(billing)

        if patient.user_id:
            amount_str = f"₹{billing.total_amount:,.0f}" if billing.total_amount else "an amount"
            await create_notification(
                db, patient.user_id,
                NotificationTypeEnum.billing,
                "Invoice generated 🧾",
                f"An invoice of {amount_str} has been generated for your recent visit. "
                f"Invoice number: {billing.invoice_number or 'pending'}.",
                hospital_id=scope.hospital_id,
            )

        log_activity(db, user.id, "create_billing",
                     f"Created billing record for patient {patient_id}", request)
        return JSONResponse(status_code=201,
            content={"success": "Billing record created", "result": _serialize_billing(billing)})
    except Exception as e:
        db.rollback()
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/api/billing/appointment/{appointment_id}", status_code=200)
async def get_billing_by_appointment(
    appointment_id: str,
    scope:          QueryScope = Depends(get_scope),
    db:             Session    = Depends(get_db),
):
    try:
        billing = db.query(Billing).filter(
            Billing.appointment_id == appointment_id,
            Billing.hospital_id    == scope.hospital_id,
        ).first()
        return JSONResponse(content={"result": _serialize_billing(billing) if billing else None})
    except Exception as e:
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/api/billing/patient/{patient_id}", status_code=200)
async def get_patient_billing(
    patient_id: str,
    scope:      QueryScope = Depends(get_scope),
    page:       int        = Query(1, ge=1),
    per_page:   int        = Query(10, ge=1),
    db:         Session    = Depends(get_db),
):
    try:
        query = (
            db.query(Billing)
            .filter(
                Billing.patient_id  == patient_id,
                Billing.hospital_id == scope.hospital_id,
            )
            .order_by(Billing.created_at.desc())
        )
        total   = query.count()
        records = query.offset((page - 1) * per_page).limit(per_page).all()
        return JSONResponse(content={
            "result":      [_serialize_billing(b) for b in records],
            "total_count": total,
        })
    except Exception as e:
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/api/billing/{billing_id}", status_code=200)
async def update_billing(
    billing_id: str,
    data:       dict,
    request:    Request,
    scope:      QueryScope = Depends(get_scope),
    db:         Session    = Depends(get_db),
    user:       User       = Depends(get_current_user),
):
    try:
        billing = db.query(Billing).filter(
            Billing.id          == billing_id,
            Billing.hospital_id == scope.hospital_id,
        ).first()
        if not billing:
            raise HTTPException(status_code=404, detail="Billing record not found")

        prev_status = billing.status
        if "total_amount"   in data: billing.total_amount   = data["total_amount"]
        if "paid_amount"    in data: billing.paid_amount    = data["paid_amount"]
        if "discount"       in data: billing.discount       = data["discount"]
        if "tax"            in data: billing.tax            = data["tax"]
        if "payment_method" in data: billing.payment_method = data["payment_method"] or None
        if "notes"          in data: billing.notes          = data["notes"]          or None
        if "due_date" in data:
            billing.due_date = datetime.fromisoformat(data["due_date"]) if data["due_date"] else None
        if "paid_at" in data:
            billing.paid_at = datetime.fromisoformat(data["paid_at"]) if data["paid_at"] else None
        if "status" in data:
            try:   billing.status = BillingStatusEnum(data["status"])
            except ValueError: pass

        if billing.status == BillingStatusEnum.paid and not billing.paid_at:
            billing.paid_at = datetime.now(timezone.utc)

        db.commit()
        db.refresh(billing)

        if billing.status == BillingStatusEnum.paid and prev_status != BillingStatusEnum.paid:
            patient = db.query(Patient).filter(Patient.id == billing.patient_id).first()
            if patient and patient.user_id:
                amount_str = f"₹{billing.paid_amount:,.0f}" if billing.paid_amount else "your payment"
                await create_notification(
                    db, patient.user_id,
                    NotificationTypeEnum.billing,
                    "Payment received ✅",
                    f"We've received your payment of {amount_str}. Thank you! "
                    f"Your invoice {billing.invoice_number or ''} is now marked as paid.",
                    hospital_id=scope.hospital_id,
                )

        log_activity(db, user.id, "update_billing", f"Updated billing {billing_id}", request)
        return JSONResponse(content={"success": "Billing updated",
                                     "result": _serialize_billing(billing)})
    except Exception as e:
        db.rollback()
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/api/billing/{billing_id}", status_code=200)
async def delete_billing(
    billing_id: str,
    request:    Request,
    scope:      QueryScope = Depends(get_scope),
    db:         Session    = Depends(get_db),
    user:       User       = Depends(get_current_user),
):
    try:
        billing = db.query(Billing).filter(
            Billing.id          == billing_id,
            Billing.hospital_id == scope.hospital_id,
        ).first()
        if not billing:
            raise HTTPException(status_code=404, detail="Billing record not found")
        db.delete(billing)
        db.commit()
        log_activity(db, user.id, "delete_billing",
                     f"Deleted billing record {billing_id}", request)
        return JSONResponse(content={"success": "Billing record deleted"})
    except Exception as e:
        db.rollback()
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))


# ─────────────────────────────────────────────────────────────────────────────
# Appointment Notes
# ─────────────────────────────────────────────────────────────────────────────

@router.post("/api/appointments/{appointment_id}/notes", status_code=201)
async def add_appointment_note(
    appointment_id: str,
    data:           dict,
    request:        Request,
    scope:          QueryScope = Depends(get_scope),
    db:             Session    = Depends(get_db),
    user:           User       = Depends(get_current_user),
):
    try:
        note_text = data.get("note", "").strip()
        if not note_text:
            return JSONResponse(status_code=400, content={"error": "note is required"})

        appt = db.query(Appointment).filter(
            Appointment.id          == appointment_id,
            Appointment.hospital_id == scope.hospital_id,
            Appointment.is_deleted  == False,
        ).first()
        if not appt:
            raise HTTPException(status_code=404, detail="Appointment not found")

        note = AppointmentNote(
            hospital_id    = scope.hospital_id,
            appointment_id = uuid.UUID(appointment_id),
            note           = note_text,
            step           = data.get("step")      or None,
            ref_table      = data.get("ref_table") or None,
            ref_id         = uuid.UUID(str(data["ref_id"])) if data.get("ref_id") else None,
        )
        db.add(note)
        db.commit()
        db.refresh(note)
        log_activity(db, user.id, "add_appointment_note",
                     f"Added note to appointment {appointment_id}", request)
        return JSONResponse(status_code=201,
            content={"success": "Note added", "result": _serialize_note(note)})
    except Exception as e:
        db.rollback()
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/api/appointments/{appointment_id}/notes", status_code=200)
async def get_appointment_notes(
    appointment_id: str,
    scope:          QueryScope    = Depends(get_scope),
    step:           Optional[str] = Query(None),
    ref_table:      Optional[str] = Query(None),
    ref_id:         Optional[str] = Query(None),
    db:             Session       = Depends(get_db),
    user:           User          = Depends(get_current_user),
):
    try:
        query = db.query(AppointmentNote).filter(
            AppointmentNote.appointment_id == appointment_id,
            AppointmentNote.hospital_id    == scope.hospital_id,
            AppointmentNote.is_deleted     == False,
        )
        if ref_id:
            query = query.filter(AppointmentNote.ref_id == uuid.UUID(ref_id))
        elif step:
            query = query.filter(AppointmentNote.step == step,
                                 AppointmentNote.ref_id.is_(None))
        if ref_table:
            query = query.filter(AppointmentNote.ref_table == ref_table)

        notes = query.order_by(AppointmentNote.created_at.asc()).all()
        return JSONResponse(content={"result": [_serialize_note(n) for n in notes]})
    except Exception as e:
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/api/appointments/{appointment_id}/notes/{note_id}", status_code=200)
async def delete_appointment_note(
    appointment_id: str,
    note_id:        str,
    request:        Request,
    scope:          QueryScope = Depends(get_scope),
    db:             Session    = Depends(get_db),
    user:           User       = Depends(get_current_user),
):
    try:
        note = db.query(AppointmentNote).filter(
            AppointmentNote.id             == note_id,
            AppointmentNote.appointment_id == appointment_id,
            AppointmentNote.hospital_id    == scope.hospital_id,
            AppointmentNote.is_deleted     == False,
        ).first()
        if not note:
            raise HTTPException(status_code=404, detail="Note not found")
        if str(note.created_by) != str(user.id):
            raise HTTPException(status_code=403, detail="You can only delete your own notes")
        db.delete(note)
        db.commit()
        log_activity(db, user.id, "delete_appointment_note",
                     f"Deleted note {note_id} from appointment {appointment_id}", request)
        return JSONResponse(content={"success": "Note deleted"})
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))


clinical_routes = router
# routes/rooms.py
import uuid
from datetime import datetime, timezone, date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func

from auth.auth import get_current_user, get_scope, QueryScope
from database.database import get_db
from models.models import Bed, Patient, Room, User
from models.enums import BedStatusEnum, RoomTypeEnum
from utils.activity import log_activity
from utils.logger import setup_logger
from routes.notifications import create_notification
from models.enums import NotificationTypeEnum

logger = setup_logger()
router = APIRouter()


# ── Serialisers ───────────────────────────────────────────────────────────────

def _ser_bed(b: Bed) -> dict:
    return {
        "id":           str(b.id),
        "room_id":      str(b.room_id),
        "bed_number":   b.bed_number,
        "status":       b.status.value,
        "patient_id":   str(b.patient_id)         if b.patient_id else None,
        "patient_name": b.patient.name            if b.patient    else None,
        "patient_code": b.patient.patient_code    if b.patient    else None,
    }


def _ser_room(r: Room) -> dict:
    beds     = [_ser_bed(b) for b in (r.beds or [])]
    occupied = sum(1 for b in beds if b["status"] == "occupied")
    return {
        "id":           str(r.id),
        "number":       r.number,
        "type":         r.type.value if r.type else None,
        "floor":        r.floor,
        "description":  r.description,
        "is_available": r.is_available,
        "total_beds":   len(beds),
        "occupied":     occupied,
        "available":    sum(1 for b in beds if b["status"] == "available"),
        "beds":         beds,
    }


# ── Rooms ─────────────────────────────────────────────────────────────────────

@router.get("/api/rooms", status_code=200)
async def list_rooms(
    scope:     QueryScope    = Depends(get_scope),
    db:        Session       = Depends(get_db),
    page:      int           = Query(1, ge=1),
    per_page:  int           = Query(50, ge=1),
    room_type: Optional[str] = Query(None),
):
    base_q = (
        db.query(Room)
        .options(joinedload(Room.beds).joinedload(Bed.patient))
        .filter(
            Room.hospital_id == scope.hospital_id,
            Room.is_deleted  == False,
        )
    )
    if room_type:
        try:
            base_q = base_q.filter(Room.type == RoomTypeEnum(room_type))
        except ValueError:
            pass
    total = base_q.count()
    rooms = base_q.order_by(Room.floor, Room.number).offset((page-1)*per_page).limit(per_page).all()
    return JSONResponse({"result": [_ser_room(r) for r in rooms], "total_count": total})


@router.get("/api/rooms/board", status_code=200)
async def bed_status_board(
    scope: QueryScope = Depends(get_scope),
    db:    Session    = Depends(get_db),
):
    rooms = (
        db.query(Room)
        .options(joinedload(Room.beds).joinedload(Bed.patient))
        .filter(
            Room.hospital_id == scope.hospital_id,
            Room.is_deleted  == False,
        )
        .order_by(Room.floor, Room.number).all()
    )
    stats = {s.value: 0 for s in BedStatusEnum}
    for r in rooms:
        for b in (r.beds or []):
            stats[b.status.value] = stats.get(b.status.value, 0) + 1

    return JSONResponse({
        "rooms":      [_ser_room(r) for r in rooms],
        "stats":      stats,
        "total_beds": sum(stats.values()),
    })


@router.post("/api/rooms", status_code=201)
async def create_room(
    data:    dict,
    request: Request,
    scope:   QueryScope = Depends(get_scope),
    db:      Session    = Depends(get_db),
    user:    User       = Depends(get_current_user),
):
    try:
        rt   = RoomTypeEnum(data["type"]) if data.get("type") else None
        room = Room(
            hospital_id = scope.hospital_id,
            number      = data["number"],
            type        = rt,
            floor       = data.get("floor"),
            description = data.get("description") or None,
        )
        db.add(room)
        db.commit()
        db.refresh(room)
        log_activity(db, user.id, "create_room", f"Created room {room.number}", request)
        return JSONResponse(status_code=201, content={"success": "Room created", "id": str(room.id)})
    except Exception as e:
        db.rollback()
        raise HTTPException(500, str(e))


@router.put("/api/rooms/{room_id}", status_code=200)
async def update_room(
    room_id: str,
    data:    dict,
    request: Request,
    scope:   QueryScope = Depends(get_scope),
    db:      Session    = Depends(get_db),
    user:    User       = Depends(get_current_user),
):
    room = db.query(Room).filter(
        Room.id          == room_id,
        Room.hospital_id == scope.hospital_id,
        Room.is_deleted  == False,
    ).first()
    if not room:
        raise HTTPException(404, "Room not found")
    if "number"      in data: room.number       = data["number"]
    if "floor"       in data: room.floor        = data["floor"]
    if "description" in data: room.description  = data["description"] or None
    if "is_available"in data: room.is_available = bool(data["is_available"])
    if "is_active"   in data: room.is_active    = bool(data["is_active"])
    if "type"        in data:
        try:   room.type = RoomTypeEnum(data["type"])
        except ValueError: pass
    db.commit()
    log_activity(db, user.id, "update_room", f"Updated room {room.number}", request)
    return JSONResponse({"success": "Room updated"})


@router.delete("/api/rooms/{room_id}", status_code=200)
async def delete_room(
    room_id: str,
    request: Request,
    scope:   QueryScope = Depends(get_scope),
    db:      Session    = Depends(get_db),
    user:    User       = Depends(get_current_user),
):
    room = db.query(Room).filter(
        Room.id          == room_id,
        Room.hospital_id == scope.hospital_id,
        Room.is_deleted  == False,
    ).first()
    if not room:
        raise HTTPException(404, "Room not found")
    if any(b.status == BedStatusEnum.occupied for b in (room.beds or [])):
        return JSONResponse(status_code=400, content={"error": "Cannot delete a room with occupied beds"})
    db.delete(room)
    db.commit()
    log_activity(db, user.id, "delete_room", f"Deleted room {room.number}", request)
    return JSONResponse({"success": "Room deleted"})


# ── Beds ──────────────────────────────────────────────────────────────────────

@router.get("/api/rooms/{room_id}/beds", status_code=200)
async def list_beds(
    room_id: str,
    scope:   QueryScope = Depends(get_scope),
    db:      Session    = Depends(get_db),
):
    beds = (
        db.query(Bed)
        .options(joinedload(Bed.patient))
        .filter(
            Bed.room_id     == room_id,
            Bed.hospital_id == scope.hospital_id,
        )
        .order_by(Bed.bed_number).all()
    )
    return JSONResponse({"result": [_ser_bed(b) for b in beds]})


@router.post("/api/rooms/{room_id}/beds", status_code=201)
async def create_bed(
    room_id: str,
    data:    dict,
    request: Request,
    scope:   QueryScope = Depends(get_scope),
    db:      Session    = Depends(get_db),
    user:    User       = Depends(get_current_user),
):
    room = db.query(Room).filter(
        Room.id          == room_id,
        Room.hospital_id == scope.hospital_id,
        Room.is_deleted  == False,
    ).first()
    if not room:
        raise HTTPException(404, "Room not found")
    bed = Bed(
        hospital_id = scope.hospital_id,
        room_id     = uuid.UUID(room_id),
        bed_number  = data["bed_number"],
        status      = BedStatusEnum.available,
    )
    db.add(bed)
    db.commit()
    db.refresh(bed)
    log_activity(db, user.id, "create_bed",
                 f"Created bed {bed.bed_number} in room {room.number}", request)
    return JSONResponse(status_code=201, content={"success": "Bed created", "id": str(bed.id)})


@router.put("/api/beds/{bed_id}", status_code=200)
async def update_bed(
    bed_id:  str,
    data:    dict,
    request: Request,
    scope:   QueryScope = Depends(get_scope),
    db:      Session    = Depends(get_db),
    user:    User       = Depends(get_current_user),
):
    bed = db.query(Bed).filter(
        Bed.id          == bed_id,
        Bed.hospital_id == scope.hospital_id,
    ).first()
    if not bed:
        raise HTTPException(404, "Bed not found")
    if "bed_number" in data: bed.bed_number = data["bed_number"]
    if "status" in data:
        try:   bed.status = BedStatusEnum(data["status"])
        except ValueError: pass
    db.commit()
    log_activity(db, user.id, "update_bed", f"Updated bed {bed.bed_number}", request)
    return JSONResponse({"success": "Bed updated"})


@router.delete("/api/beds/{bed_id}", status_code=200)
async def delete_bed(
    bed_id:  str,
    request: Request,
    scope:   QueryScope = Depends(get_scope),
    db:      Session    = Depends(get_db),
    user:    User       = Depends(get_current_user),
):
    bed = db.query(Bed).filter(
        Bed.id          == bed_id,
        Bed.hospital_id == scope.hospital_id,
    ).first()
    if not bed:
        raise HTTPException(404, "Bed not found")
    if bed.status == BedStatusEnum.occupied:
        return JSONResponse(status_code=400, content={"error": "Cannot delete an occupied bed"})
    db.delete(bed)
    db.commit()
    log_activity(db, user.id, "delete_bed", f"Deleted bed {bed.bed_number}", request)
    return JSONResponse({"success": "Bed deleted"})


# ── Admit / Discharge / Transfer ──────────────────────────────────────────────

@router.post("/api/beds/{bed_id}/admit", status_code=200)
async def admit_patient(
    bed_id:  str,
    data:    dict,
    request: Request,
    scope:   QueryScope = Depends(get_scope),
    db:      Session    = Depends(get_db),
    user:    User       = Depends(get_current_user),
):
    bed = (
        db.query(Bed)
        .options(joinedload(Bed.room))
        .filter(Bed.id == bed_id, Bed.hospital_id == scope.hospital_id)
        .first()
    )
    if not bed:
        raise HTTPException(404, "Bed not found")
    if bed.status == BedStatusEnum.occupied:
        return JSONResponse(status_code=400, content={"error": "Bed is already occupied"})
    if bed.status == BedStatusEnum.maintenance:
        return JSONResponse(status_code=400, content={"error": "Bed is under maintenance"})

    patient_id = data.get("patient_id")
    if not patient_id:
        return JSONResponse(status_code=400, content={"error": "patient_id is required"})

    patient = db.query(Patient).filter(
        Patient.id          == patient_id,
        Patient.hospital_id == scope.hospital_id,
        Patient.is_deleted  == False,
    ).first()
    if not patient:
        raise HTTPException(404, "Patient not found")

    existing = db.query(Bed).filter(
        Bed.patient_id  == patient_id,
        Bed.hospital_id == scope.hospital_id,
        Bed.status      == BedStatusEnum.occupied,
    ).first()
    if existing:
        return JSONResponse(status_code=400,
            content={"error": f"Patient already admitted to bed {existing.bed_number}"})

    bed.patient_id = uuid.UUID(str(patient_id))
    bed.status     = BedStatusEnum.occupied
    db.commit()

    room_label = f"Room {bed.room.number}" if bed.room else "room"
    log_activity(db, user.id, "admit_patient",
                 f"Admitted {patient.name} to {room_label} bed {bed.bed_number}", request)

    if patient.user_id:
        room_label = f"Room {bed.room.number}" if bed.room else "a room"
        room_type  = (
            f" ({bed.room.type.value.replace('_', ' ').title()})"
            if bed.room and bed.room.type
            else ""
        )
        await create_notification(
            db, patient.user_id,
            NotificationTypeEnum.system,
            "You've been admitted 🏥",
            f"You have been admitted to {room_label}{room_type}, bed {bed.bed_number}. "
            f"Our staff will attend to you shortly.",
            hospital_id=scope.hospital_id,
        )

    return JSONResponse({"success": f"{patient.name} admitted to bed {bed.bed_number}"})


@router.post("/api/beds/{bed_id}/discharge", status_code=200)
async def discharge_patient(
    bed_id:  str,
    request: Request,
    scope:   QueryScope = Depends(get_scope),
    db:      Session    = Depends(get_db),
    user:    User       = Depends(get_current_user),
):
    bed = (
        db.query(Bed)
        .options(joinedload(Bed.patient), joinedload(Bed.room))
        .filter(Bed.id == bed_id, Bed.hospital_id == scope.hospital_id)
        .first()
    )
    if not bed:
        raise HTTPException(404, "Bed not found")
    if bed.status != BedStatusEnum.occupied:
        return JSONResponse(status_code=400, content={"error": "Bed is not occupied"})

    patient        = bed.patient
    bed.patient_id = None
    bed.status     = BedStatusEnum.available
    db.commit()

    log_activity(db, user.id, "discharge_patient",
                 f"Discharged {patient.name if patient else 'patient'} from bed {bed.bed_number}", request)

    if patient and patient.user_id:
        date_str = date.today().strftime("%d %b %Y")
        await create_notification(
            db, patient.user_id,
            NotificationTypeEnum.system,
            "Discharge complete 🎉",
            f"You have been discharged on {date_str}. "
            f"We wish you a speedy recovery! Please collect your discharge summary from the front desk.",
            hospital_id=scope.hospital_id,
        )


    return JSONResponse({"success": f"Patient discharged from bed {bed.bed_number}"})


@router.post("/api/beds/{bed_id}/transfer", status_code=200)
async def transfer_patient(
    bed_id:  str,
    data:    dict,
    request: Request,
    scope:   QueryScope = Depends(get_scope),
    db:      Session    = Depends(get_db),
    user:    User       = Depends(get_current_user),
):
    source = (
        db.query(Bed)
        .options(joinedload(Bed.patient), joinedload(Bed.room))
        .filter(Bed.id == bed_id, Bed.hospital_id == scope.hospital_id)
        .first()
    )
    if not source or source.status != BedStatusEnum.occupied:
        raise HTTPException(400, "Source bed is not occupied")

    target_id = data.get("target_bed_id")
    if not target_id:
        return JSONResponse(status_code=400, content={"error": "target_bed_id is required"})

    target = (
        db.query(Bed)
        .options(joinedload(Bed.room))
        .filter(Bed.id == target_id, Bed.hospital_id == scope.hospital_id)
        .first()
    )
    if not target:
        raise HTTPException(404, "Target bed not found")
    if target.status != BedStatusEnum.available:
        return JSONResponse(status_code=400, content={"error": "Target bed is not available"})

    patient            = source.patient
    target.patient_id  = source.patient_id
    target.status      = BedStatusEnum.occupied
    source.patient_id  = None
    source.status      = BedStatusEnum.available
    db.commit()

    target_room = f"Room {target.room.number}" if target.room else "room"
    log_activity(db, user.id, "transfer_patient",
                 f"Transferred {patient.name if patient else 'patient'} to {target_room} bed {target.bed_number}",
                 request)

    if patient and patient.user_id:
        target_room = f"Room {target.room.number}" if target.room else "a new room"
        room_type   = (
            f" ({target.room.type.value.replace('_', ' ').title()})"
            if target.room and target.room.type
            else ""
        )
        await create_notification(
            db, patient.user_id,
            NotificationTypeEnum.system,
            "Bed transfer 🔄",
            f"You have been transferred to {target_room}{room_type}, bed {target.bed_number}. "
            f"Your care team has been updated.",
            hospital_id=scope.hospital_id,
        )

    return JSONResponse({"success": f"Patient transferred to bed {target.bed_number}"})


room_routes = router
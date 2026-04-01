# routes/staff.py
from datetime import datetime, timezone
from typing import Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func

from auth.auth import get_current_user, get_scope, QueryScope
from database.database import get_db
from models.models import Staff, Department, User
from models.enums import ShiftEnum
from utils.helpers import generate_unique_id
from utils.activity import log_activity
from utils.logger import setup_logger

logger = setup_logger()
router = APIRouter()


def _serialize_staff(s: Staff) -> dict:
    return {
        "id":              str(s.id),
        "staff_code":      s.staff_code,
        "name":            s.name,
        "designation":     s.designation,
        "department_id":   str(s.department_id) if s.department_id else None,
        "department_name": s.department.name    if s.department    else None,
        "phone":           s.phone,
        "email":           s.email,
        "shift":           s.shift.value if s.shift else None,
        "joined_at":       s.joined_at.isoformat() if s.joined_at else None,
        "is_active":       s.is_active,
        "created_at":      s.created_at.isoformat() if s.created_at else None,
    }


@router.get("/api/staff", status_code=status.HTTP_200_OK)
async def list_staff(
    scope:    QueryScope    = Depends(get_scope),
    db:       Session       = Depends(get_db),
    page:     int           = Query(1, ge=1),
    per_page: int           = Query(30, ge=1),
    search:   Optional[str] = Query(None),
):
    try:
        offset = (page - 1) * per_page
        base_q = (
            db.query(Staff)
            .options(joinedload(Staff.department))
            .filter(
                Staff.hospital_id == scope.hospital_id,
                Staff.is_deleted  == False,
            )
        )
        # Non-admins see active staff only
        if not scope.is_admin:
            base_q = base_q.filter(Staff.is_active == True)

        if search and search.strip():
            q = f"%{search.strip().lower()}%"
            base_q = base_q.filter(
                func.lower(Staff.name).like(q)
                | func.lower(func.coalesce(Staff.designation, "")).like(q)
                | func.lower(func.coalesce(Staff.staff_code, "")).like(q)
            )

        total      = base_q.count()
        staff_list = base_q.order_by(Staff.name).offset(offset).limit(per_page).all()
        return JSONResponse({
            "result":      [_serialize_staff(s) for s in staff_list],
            "total_count": total,
        })
    except Exception as e:
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/api/staff/unlinked", status_code=status.HTTP_200_OK)
async def unlinked_staff(
    scope:    QueryScope    = Depends(get_scope),
    db:       Session       = Depends(get_db),
    user:     User          = Depends(get_current_user),
    search:   Optional[str] = Query(None),
    page:     int           = Query(1, ge=1),
    per_page: int           = Query(20, ge=1, le=100),
):
    """
    Returns staff members that have NO user account linked yet (user_id IS NULL).
    Super admin sees all branches.
    Admin sees only their assigned hospital.
    Used by the Create User wizard — Link existing staff flow.
    """
    try:
        q = (
            db.query(Staff)
            .options(joinedload(Staff.department))
            .filter(
                Staff.is_deleted == False,
                Staff.is_active  == True,
                Staff.user_id.is_(None),   # ← only unlinked
            )
        )

        roles = getattr(user, "_roles", [])
        if "super_admin" not in roles:
            q = q.filter(Staff.hospital_id == scope.hospital_id)

        if search and search.strip():
            s = f"%{search.strip().lower()}%"
            q = q.filter(
                func.lower(Staff.name).like(s)
                | func.lower(func.coalesce(Staff.designation, "")).like(s)
                | func.lower(func.coalesce(Staff.staff_code, "")).like(s)
            )

        total      = q.count()
        staff_list = q.order_by(Staff.name).offset((page-1)*per_page).limit(per_page).all()

        return JSONResponse({
            "result": [
                {
                    "id":              str(s.id),
                    "name":            s.name,
                    "staff_code":      s.staff_code,
                    "designation":     s.designation,
                    "department_name": s.department.name if s.department else None,
                    "phone":           s.phone,
                    "hospital_id":     str(s.hospital_id),
                }
                for s in staff_list
            ],
            "total_count": total,
        })
    except Exception as e:
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/api/staff/{staff_id}", status_code=status.HTTP_200_OK)
async def get_staff_member(
    staff_id: str,
    scope:    QueryScope = Depends(get_scope),
    db:       Session    = Depends(get_db),
):
    try:
        obj = (
            db.query(Staff)
            .options(joinedload(Staff.department))
            .filter(
                Staff.id          == staff_id,
                Staff.hospital_id == scope.hospital_id,
                Staff.is_deleted  == False,
            ).first()
        )
        if not obj:
            raise HTTPException(status_code=404, detail="Staff member not found")
        return JSONResponse({"result": _serialize_staff(obj)})
    except HTTPException:
        raise
    except Exception as e:
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/api/staff", status_code=status.HTTP_201_CREATED)
async def create_staff(
    data:    dict,
    request: Request,
    scope:   QueryScope = Depends(get_scope),
    db:      Session    = Depends(get_db),
    user:    User       = Depends(get_current_user),
):
    try:
        generated_id, ok = generate_unique_id(db, Staff, "staff")
        if not ok:
            return JSONResponse(status_code=412, content={"error": "Staff ID generation failed"})

        shift_val = data.get("shift")
        try:
            shift = ShiftEnum(shift_val) if shift_val else None
        except ValueError:
            shift = None

        obj = Staff(
            hospital_id   = scope.hospital_id,
            staff_code    = generated_id,
            name          = data["name"],
            designation   = data.get("designation") or None,
            department_id = uuid.UUID(str(data["department_id"])) if data.get("department_id") else None,
            phone         = data.get("phone")  or None,
            email         = data.get("email")  or None,
            shift         = shift,
            joined_at     = datetime.now(timezone.utc),
        )
        db.add(obj)
        db.commit()
        db.refresh(obj)
        log_activity(db, user.id, "create_staff",
                     f"Created staff '{obj.name}' ({generated_id})", request)
        return JSONResponse(status_code=201,
            content={"success": "Staff member created successfully", "id": str(obj.id)})
    except Exception as e:
        db.rollback()
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/api/staff/{staff_id}", status_code=status.HTTP_200_OK)
async def update_staff(
    staff_id: str,
    data:     dict,
    request:  Request,
    scope:    QueryScope = Depends(get_scope),
    db:       Session    = Depends(get_db),
    user:     User       = Depends(get_current_user),
):
    try:
        obj = db.query(Staff).filter(
            Staff.id          == staff_id,
            Staff.hospital_id == scope.hospital_id,
            Staff.is_deleted  == False,
        ).first()
        if not obj:
            raise HTTPException(status_code=404, detail="Staff member not found")

        if "name"          in data: obj.name          = data["name"]
        if "designation"   in data: obj.designation   = data["designation"]   or None
        if "phone"         in data: obj.phone         = data["phone"]          or None
        if "email"         in data: obj.email         = data["email"]          or None
        if "is_active"     in data: obj.is_active     = bool(data["is_active"])
        if "department_id" in data:
            obj.department_id = uuid.UUID(str(data["department_id"])) if data["department_id"] else None
        if "shift" in data:
            try:
                obj.shift = ShiftEnum(data["shift"]) if data["shift"] else None
            except ValueError:
                obj.shift = None

        db.commit()
        db.refresh(obj)
        log_activity(db, user.id, "update_staff",
                     f"Updated staff '{obj.name}' ({staff_id})", request)
        return JSONResponse(content={"success": "Staff updated successfully"})
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))



@router.delete("/api/staff/{staff_id}", status_code=status.HTTP_200_OK)
async def delete_staff(
    staff_id: str,
    request:  Request,
    scope:    QueryScope = Depends(get_scope),
    db:       Session    = Depends(get_db),
    user:     User       = Depends(get_current_user),
):
    try:
        obj = db.query(Staff).filter(
            Staff.id          == staff_id,
            Staff.hospital_id == scope.hospital_id,
            Staff.is_deleted  == False,
        ).first()
        if not obj:
            raise HTTPException(status_code=404, detail="Staff member not found")
        name = obj.name
        db.delete(obj)
        db.commit()
        log_activity(db, user.id, "delete_staff",
                     f"Deleted staff '{name}' ({staff_id})", request)
        return JSONResponse(content={"success": "Staff deleted successfully"})
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))



staff_routes = router
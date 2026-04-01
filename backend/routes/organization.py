# routes/organization.py
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session, joinedload

from auth.auth import get_current_user, get_scope, QueryScope
from database.database import get_db
from models.models import Hospital, Organization, Role, User, UserHospital
from utils.activity import log_activity
from utils.logger import setup_logger

logger = setup_logger()
router = APIRouter()


# ── Serialisers ───────────────────────────────────────────────────────────────

def _ser_org(o: Organization) -> dict:
    return {
        "id":         str(o.id),
        "name":       o.name,
        "address":    o.address,
        "phone":      o.phone,
        "email":      o.email,
        "website":    o.website,
        "logo_url":   o.logo_url,
        "is_active":  o.is_active,
        "created_at": o.created_at.isoformat() if o.created_at else None,
        "hospitals":  [_ser_hospital_brief(h) for h in (o.hospitals or [])],
    }

def _ser_hospital_brief(h: Hospital) -> dict:
    return {
        "id":        str(h.id),
        "name":      h.name,
        "city":      h.city,
        "type":      h.type.value if h.type else None,
        "is_active": h.is_active,
    }

def _ser_hospital(h: Hospital) -> dict:
    return {
        "id":                str(h.id),
        "organization_id":   str(h.organization_id),
        "organization_name": h.organization.name if h.organization else None,
        "name":              h.name,
        "type":              h.type.value if h.type else None,
        "address":           h.address,
        "city":              h.city,
        "state":             h.state,
        "country":           h.country,
        "phone":             h.phone,
        "email":             h.email,
        "license_number":    h.license_number,
        "is_active":         h.is_active,
        "created_at":        h.created_at.isoformat() if h.created_at else None,
    }

def _ser_user_hospital(uh: UserHospital) -> dict:
    return {
        "id":            str(uh.id),
        "user_id":       str(uh.user_id),
        "hospital_id":   str(uh.hospital_id),
        "username":      uh.user.username     if uh.user     else None,
        "full_name":     uh.user.full_name    if uh.user     else None,
        "hospital_name": uh.hospital.name     if uh.hospital else None,
        "role_id":       str(uh.role_id)      if uh.role_id  else None,
        "role_name":     uh.role.name         if uh.role     else None,
        "is_active":     uh.is_active,
        "created_at":    uh.created_at.isoformat() if uh.created_at else None,
    }


# ── Organizations ─────────────────────────────────────────────────────────────

@router.get("/api/organizations", status_code=200)
async def list_organizations(
    db:       Session       = Depends(get_db),
    user:     User          = Depends(get_current_user),
    page:     int           = Query(1, ge=1),
    per_page: int           = Query(20, ge=1, le=100),
    search:   Optional[str] = Query(None),
):
    q = db.query(Organization).options(joinedload(Organization.hospitals))
    if search:
        q = q.filter(Organization.name.ilike(f"%{search}%"))
    total = q.count()
    items = q.order_by(Organization.name).offset((page - 1) * per_page).limit(per_page).all()
    return JSONResponse({"result": [_ser_org(o) for o in items], "total_count": total})


@router.post("/api/organizations", status_code=201)
async def create_organization(
    data:    dict,
    request: Request,
    db:      Session = Depends(get_db),
    user:    User    = Depends(get_current_user),
):
    if not data.get("name"):
        return JSONResponse(status_code=400, content={"error": "name is required"})

    existing = db.query(Organization).filter(
        Organization.name       == data["name"],
        Organization.is_deleted == False,
    ).first()
    if existing:
        return JSONResponse(status_code=409, content={"error": "Organization name already exists"})

    try:
        org = Organization(
            name      = data["name"],
            address   = data.get("address")  or None,
            phone     = data.get("phone")    or None,
            email     = data.get("email")    or None,
            website   = data.get("website")  or None,
            logo_url  = data.get("logo_url") or None,
            is_active = bool(data.get("is_active", True)),
        )
        db.add(org)
        db.commit()
        db.refresh(org)
        log_activity(db, user.id, "create_organization", f"Created org {org.name}", request)
        return JSONResponse(status_code=201, content={"success": "Organization created", "id": str(org.id)})
    except Exception as e:
        db.rollback()
        raise HTTPException(500, str(e))


# ── Hospitals (static routes BEFORE /{org_id}) ────────────────────────────────

@router.get("/api/organizations/hospitals", status_code=200)
async def list_hospitals(
    db:       Session       = Depends(get_db),
    user:     User          = Depends(get_current_user),
    page:     int           = Query(1, ge=1),
    per_page: int           = Query(20, ge=1, le=100),
    org_id:   Optional[str] = Query(None),
    search:   Optional[str] = Query(None),
):
    q = db.query(Hospital).options(
        joinedload(Hospital.organization)
    ).filter(Hospital.is_deleted == False)

    if org_id:
        q = q.filter(Hospital.organization_id == org_id)
    if search:
        q = q.filter(Hospital.name.ilike(f"%{search}%"))

    total = q.count()
    items = q.order_by(Hospital.name).offset((page - 1) * per_page).limit(per_page).all()
    return JSONResponse({"result": [_ser_hospital(h) for h in items], "total_count": total})


@router.post("/api/organizations/hospitals", status_code=201)
async def create_hospital(
    data:    dict,
    request: Request,
    db:      Session = Depends(get_db),
    user:    User    = Depends(get_current_user),
):
    if not data.get("name"):
        return JSONResponse(status_code=400, content={"error": "name is required"})
    if not data.get("organization_id"):
        return JSONResponse(status_code=400, content={"error": "organization_id is required"})

    org = db.query(Organization).filter(
        Organization.id         == data["organization_id"],
        Organization.is_deleted == False,
    ).first()
    if not org:
        raise HTTPException(404, "Organization not found")

    if data.get("license_number"):
        dup = db.query(Hospital).filter(
            Hospital.license_number == data["license_number"],
            Hospital.is_deleted     == False,
        ).first()
        if dup:
            return JSONResponse(status_code=409, content={"error": "License number already exists"})

    try:
        from models.enums import HospitalTypeEnum
        h = Hospital(
            organization_id = uuid.UUID(str(data["organization_id"])),
            name            = data["name"],
            type            = HospitalTypeEnum(data["type"]) if data.get("type") else None,
            address         = data.get("address")        or None,
            city            = data.get("city")           or None,
            state           = data.get("state")          or None,
            country         = data.get("country", "India"),
            phone           = data.get("phone")          or None,
            email           = data.get("email")          or None,
            license_number  = data.get("license_number") or None,
            is_active       = bool(data.get("is_active", True)),
        )
        db.add(h)
        db.commit()
        db.refresh(h)
        log_activity(db, user.id, "create_hospital", f"Created hospital {h.name}", request)
        return JSONResponse(status_code=201, content={"success": "Hospital created", "id": str(h.id)})
    except Exception as e:
        db.rollback()
        raise HTTPException(500, str(e))


# ── Organizations — dynamic /{org_id} (AFTER all static /organizations/* routes) ──

@router.get("/api/organizations/{org_id}", status_code=200)
async def get_organization(
    org_id: uuid.UUID,          # ← UUID type rejects non-UUID values with 422
    db:     Session = Depends(get_db),
    user:   User    = Depends(get_current_user),
):
    org = db.query(Organization).options(
        joinedload(Organization.hospitals)
    ).filter(
        Organization.id         == org_id,
        Organization.is_deleted == False,
    ).first()
    if not org:
        raise HTTPException(404, "Organization not found")
    return JSONResponse({"result": _ser_org(org)})


@router.put("/api/organizations/{org_id}", status_code=200)
async def update_organization(
    org_id:  uuid.UUID,
    data:    dict,
    request: Request,
    db:      Session = Depends(get_db),
    user:    User    = Depends(get_current_user),
):
    org = db.query(Organization).filter(
        Organization.id         == org_id,
        Organization.is_deleted == False,
    ).first()
    if not org:
        raise HTTPException(404, "Organization not found")

    if "name"      in data: org.name      = data["name"]
    if "address"   in data: org.address   = data["address"]   or None
    if "phone"     in data: org.phone     = data["phone"]     or None
    if "email"     in data: org.email     = data["email"]     or None
    if "website"   in data: org.website   = data["website"]   or None
    if "logo_url"  in data: org.logo_url  = data["logo_url"]  or None
    if "is_active" in data: org.is_active = bool(data["is_active"])

    db.commit()
    log_activity(db, user.id, "update_organization", f"Updated org {org.name}", request)
    return JSONResponse({"success": "Organization updated"})


@router.delete("/api/organizations/{org_id}", status_code=200)
async def delete_organization(
    org_id:  uuid.UUID,
    request: Request,
    db:      Session = Depends(get_db),
    user:    User    = Depends(get_current_user),
):
    org = db.query(Organization).filter(
        Organization.id         == org_id,
        Organization.is_deleted == False,
    ).first()
    if not org:
        raise HTTPException(404, "Organization not found")

    org.is_deleted = True
    org.is_active  = False
    db.commit()
    log_activity(db, user.id, "delete_organization", f"Deleted org {org.name}", request)
    return JSONResponse({"success": "Organization deleted"})


# ── Hospitals — dynamic /{hospital_id} ───────────────────────────────────────

@router.get("/api/hospitals/{hospital_id}", status_code=200)
async def get_hospital(
    hospital_id: uuid.UUID,
    db:          Session = Depends(get_db),
    user:        User    = Depends(get_current_user),
):
    h = db.query(Hospital).options(
        joinedload(Hospital.organization)
    ).filter(
        Hospital.id         == hospital_id,
        Hospital.is_deleted == False,
    ).first()
    if not h:
        raise HTTPException(404, "Hospital not found")
    return JSONResponse({"result": _ser_hospital(h)})


@router.put("/api/hospitals/{hospital_id}", status_code=200)
async def update_hospital(
    hospital_id: uuid.UUID,
    data:        dict,
    request:     Request,
    db:          Session = Depends(get_db),
    user:        User    = Depends(get_current_user),
):
    h = db.query(Hospital).filter(
        Hospital.id         == hospital_id,
        Hospital.is_deleted == False,
    ).first()
    if not h:
        raise HTTPException(404, "Hospital not found")

    if "name"           in data: h.name           = data["name"]
    if "address"        in data: h.address        = data["address"]        or None
    if "city"           in data: h.city           = data["city"]           or None
    if "state"          in data: h.state          = data["state"]          or None
    if "country"        in data: h.country        = data["country"]        or None
    if "phone"          in data: h.phone          = data["phone"]          or None
    if "email"          in data: h.email          = data["email"]          or None
    if "license_number" in data: h.license_number = data["license_number"] or None
    if "is_active"      in data: h.is_active      = bool(data["is_active"])
    if "type"           in data:
        try:
            from models.enums import HospitalTypeEnum
            h.type = HospitalTypeEnum(data["type"])
        except ValueError:
            pass

    db.commit()
    log_activity(db, user.id, "update_hospital", f"Updated hospital {h.name}", request)
    return JSONResponse({"success": "Hospital updated"})


@router.delete("/api/hospitals/{hospital_id}", status_code=200)
async def delete_hospital(
    hospital_id: uuid.UUID,
    request:     Request,
    db:          Session = Depends(get_db),
    user:        User    = Depends(get_current_user),
):
    h = db.query(Hospital).filter(
        Hospital.id         == hospital_id,
        Hospital.is_deleted == False,
    ).first()
    if not h:
        raise HTTPException(404, "Hospital not found")

    h.is_deleted = True
    h.is_active  = False
    db.commit()
    log_activity(db, user.id, "delete_hospital", f"Deleted hospital {h.name}", request)
    return JSONResponse({"success": "Hospital deleted"})


# ── UserHospital (assign / remove users from branches) ───────────────────────

@router.get("/api/hospitals/{hospital_id}/users", status_code=200)
async def list_hospital_users(
    hospital_id: uuid.UUID,
    db:          Session = Depends(get_db),
    user:        User    = Depends(get_current_user),
    page:        int     = Query(1, ge=1),
    per_page:    int     = Query(20, ge=1, le=100),
):
    q = db.query(UserHospital).options(
        joinedload(UserHospital.user),
        joinedload(UserHospital.hospital),
        joinedload(UserHospital.role),
    ).filter(UserHospital.hospital_id == hospital_id)

    total = q.count()
    items = q.offset((page - 1) * per_page).limit(per_page).all()
    return JSONResponse({"result": [_ser_user_hospital(uh) for uh in items], "total_count": total})


@router.get("/api/hospitals/{hospital_id}/users/count", status_code=200)
async def hospital_user_count(
    hospital_id: uuid.UUID,
    db:          Session = Depends(get_db),
    user:        User    = Depends(get_current_user),
):
    count = db.query(UserHospital).filter(
        UserHospital.hospital_id == hospital_id,
        UserHospital.is_deleted  == False,
    ).count()
    return {"count": count}


@router.get("/api/users/{user_id}/hospitals", status_code=200)
async def list_user_hospitals(
    user_id: uuid.UUID,
    db:      Session = Depends(get_db),
    user:    User    = Depends(get_current_user),
):
    """Get all branches a user is assigned to."""
    items = db.query(UserHospital).options(
        joinedload(UserHospital.hospital).joinedload(Hospital.organization),
        joinedload(UserHospital.role),
    ).filter(UserHospital.user_id == user_id).all()
    return JSONResponse({"result": [_ser_user_hospital(uh) for uh in items]})


@router.post("/api/user-hospitals", status_code=201)
async def assign_user_to_hospital(
    data:    dict,
    request: Request,
    db:      Session = Depends(get_db),
    user:    User    = Depends(get_current_user),
):
    """Assign a user to a hospital branch with an optional role."""
    user_id     = data.get("user_id")
    hospital_id = data.get("hospital_id")

    if not user_id or not hospital_id:
        return JSONResponse(status_code=400, content={"error": "user_id and hospital_id are required"})

    target_user = db.query(User).filter(User.id == user_id).first()
    if not target_user:
        raise HTTPException(404, "User not found")

    hospital = db.query(Hospital).filter(
        Hospital.id         == hospital_id,
        Hospital.is_deleted == False,
    ).first()
    if not hospital:
        raise HTTPException(404, "Hospital not found")

    existing = db.query(UserHospital).filter(
        UserHospital.user_id     == user_id,
        UserHospital.hospital_id == hospital_id,
    ).first()
    if existing:
        if hasattr(existing, "is_deleted") and existing.is_deleted:
            existing.is_deleted = False
            existing.is_active  = True
            if data.get("role_id"):
                existing.role_id = uuid.UUID(str(data["role_id"]))
            db.commit()
            return JSONResponse(status_code=200, content={"success": "User re-assigned to hospital", "id": str(existing.id)})
        return JSONResponse(status_code=409, content={"error": "User already assigned to this hospital"})

    try:
        uh = UserHospital(
            user_id     = uuid.UUID(str(user_id)),
            hospital_id = uuid.UUID(str(hospital_id)),
            role_id     = uuid.UUID(str(data["role_id"])) if data.get("role_id") else None,
            is_active   = bool(data.get("is_active", True)),
        )
        db.add(uh)
        db.commit()
        db.refresh(uh)
        log_activity(db, user.id, "assign_user_hospital",
                     f"Assigned user {user_id} to hospital {hospital_id}", request)
        return JSONResponse(status_code=201, content={"success": "User assigned to hospital", "id": str(uh.id)})
    except Exception as e:
        db.rollback()
        raise HTTPException(500, str(e))


@router.put("/api/user-hospitals/{uh_id}", status_code=200)
async def update_user_hospital(
    uh_id:   uuid.UUID,
    data:    dict,
    request: Request,
    db:      Session = Depends(get_db),
    user:    User    = Depends(get_current_user),
):
    """Update role or active status of a user-hospital assignment."""
    uh = db.query(UserHospital).filter(UserHospital.id == uh_id).first()
    if not uh:
        raise HTTPException(404, "Assignment not found")

    if "role_id"   in data: uh.role_id  = uuid.UUID(str(data["role_id"])) if data["role_id"] else None
    if "is_active" in data: uh.is_active = bool(data["is_active"])

    db.commit()
    log_activity(db, user.id, "update_user_hospital", f"Updated user-hospital {uh_id}", request)
    return JSONResponse({"success": "Assignment updated"})


@router.delete("/api/user-hospitals/{uh_id}", status_code=200)
async def remove_user_from_hospital(
    uh_id:   uuid.UUID,
    request: Request,
    db:      Session = Depends(get_db),
    user:    User    = Depends(get_current_user),
):
    """Remove a user from a hospital branch."""
    uh = db.query(UserHospital).filter(UserHospital.id == uh_id).first()
    if not uh:
        raise HTTPException(404, "Assignment not found")

    db.delete(uh)
    db.commit()
    log_activity(db, user.id, "remove_user_hospital",
                 f"Removed user {uh.user_id} from hospital {uh.hospital_id}", request)
    return JSONResponse({"success": "User removed from hospital"})


organization_routes = router
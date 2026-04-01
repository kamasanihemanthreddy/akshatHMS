# routes/user.py
from datetime import datetime, timezone, date
from typing import List, Optional
import uuid

from fastapi import APIRouter, Cookie, Depends, HTTPException, Query, Request, Response, status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session, joinedload
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy import func, Date, cast

from auth.auth import (
    JWT_REFRESH_SECRET, JWT_ALGORITHM,
    QueryScope, get_scope,
    create_access_token, create_refresh_token,
    get_current_user, has_permission, decode_refresh_token,
)
from database.database import get_db
from models.models import (
    Appointment, Bed, Department, Doctor, LabRecord, Permission,
    Role, RolePermission, Staff, User, UserRole, UserHospital, Patient,
)
from models.enums import ShiftEnum, GenderEnum, BloodGroupEnum
from schema.schema import (
    DepartmentCreate, DepartmentRead, DepartmentUpdate,
    LoginRequest,
    PermissionCreate, PermissionRead, PermissionUpdate,
    RoleCreate, RoleRead, RoleUpdate,
    RolePermissionCreate, RolePermissionUpdate,
    UserCreate, UserRead, UserUpdate,
    UserRoleCreate, UserRoleRead, UserRoleUpdate,
)
from utils.helpers import hash_password, verify_hashed_password, generate_unique_id
from utils.activity import log_activity
from utils.logger import setup_logger
import jwt

logger = setup_logger()
router = APIRouter()


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _resolve_profile(db_user: User):
    """Returns (profile_type, profile_id) for a user."""
    if db_user.doctor_profile:
        return "doctor", str(db_user.doctor_profile.id)
    if db_user.staff_profile:
        return "staff", str(db_user.staff_profile.id)
    if db_user.patient_profile:
        return "patient", str(db_user.patient_profile.id)
    return "unknown", None


def _resolve_hospital(db: Session, db_user: User) -> Optional[str]:
    from models.models import Hospital
    uh = (
        db.query(UserHospital)
        .join(Hospital, Hospital.id == UserHospital.hospital_id)
        .filter(
            UserHospital.user_id    == db_user.id,
            UserHospital.is_active  == True,
            UserHospital.is_deleted == False,
            Hospital.is_active      == True,
            Hospital.is_deleted     == False,
        )
        .first()
    )
    return str(uh.hospital_id) if uh else None


def _build_access_payload(db_user: User, hospital_id: Optional[str]) -> dict:
    profile_type, profile_id = _resolve_profile(db_user)
    return {
        "sub":              str(db_user.id),
        "username":         db_user.username,
        "hospital_id":      hospital_id,
        "roles":            db_user.role_objects["roles_list"],
        "permissions_list": db_user.permissions_object["perm_list"],
        "is_active":        db_user.is_active,
        "profile_type":     profile_type,
        "profile_id":       profile_id,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Auth
# ─────────────────────────────────────────────────────────────────────────────

@router.post("/api/login", status_code=status.HTTP_200_OK)
async def api_login(
    response: Response,
    request:  Request,
    login:    LoginRequest,
    db:       Session = Depends(get_db),
):
    db_user = (
        db.query(User)
        .options(
            joinedload(User.roles).joinedload(UserRole.role)
                .joinedload(Role.permissions)
                .joinedload(RolePermission.permission),
            joinedload(User.doctor_profile),
            joinedload(User.staff_profile),
            joinedload(User.patient_profile),
        )
        .filter(User.username == login.username, User.is_deleted == False)
        .first()
    )
    if not db_user:
        return JSONResponse(status_code=404, content={"error": "User not found"})
    if not db_user.is_active:
        return JSONResponse(status_code=403, content={"error": "User is not active"})
    if not await verify_hashed_password(login.password, db_user.password_hash):
        return JSONResponse(status_code=403, content={"error": "Invalid credentials"})

    hospital_id = _resolve_hospital(db, db_user)
    if not hospital_id and "super_admin" not in db_user.role_objects["roles_list"]:
        return JSONResponse(
            status_code=403,
            content={"error": "No active hospital assigned. Contact your administrator."},
        )

    access_payload = _build_access_payload(db_user, hospital_id)
    access_token   = create_access_token(access_payload)

    # ★ FIX: include hospital_id in the refresh token payload
    refresh_token = create_refresh_token({
        "sub":         str(db_user.id),
        "username":    db_user.username,
        "hospital_id": hospital_id,          # ← ADD THIS
    })

    db_user.last_login_at = datetime.now(timezone.utc)
    db.commit()

    log_activity(db, db_user.id, "login",
                 f"User '{db_user.username}' logged in (hospital: {hospital_id})", request)

    response.set_cookie(key="access_token",  value=access_token,  httponly=True, secure=False, samesite="lax", max_age=60 * 15)
    response.set_cookie(key="refresh_token", value=refresh_token, httponly=True, secure=False, samesite="lax", max_age=60 * 60 * 24 * 7)
    return {
        "success":      "Login successful",
        "hospital_id":  hospital_id,
        "access_token": access_token,
    }


@router.post("/api/logout", status_code=status.HTTP_200_OK)
async def api_logout(response: Response):
    response.delete_cookie("access_token",  samesite="lax")
    response.delete_cookie("refresh_token", samesite="lax")
    return {"success": "Logged out"}


@router.post("/api/refresh", status_code=status.HTTP_200_OK)
def refresh_token_endpoint(
    response:      Response,
    request:       Request,
    refresh_token: str     = Cookie(None),
    access_token:  str     = Cookie(None),   # kept for backward compat, lower priority now
    db:            Session = Depends(get_db),
):
    if not refresh_token:
        raise HTTPException(status_code=401, detail="No refresh token")

    payload = decode_refresh_token(refresh_token)

    db_user = (
        db.query(User)
        .options(
            joinedload(User.roles).joinedload(UserRole.role)
                .joinedload(Role.permissions)
                .joinedload(RolePermission.permission),
            joinedload(User.doctor_profile),
            joinedload(User.staff_profile),
            joinedload(User.patient_profile),
        )
        .filter(User.username == payload.get("username"), User.is_deleted == False)
        .first()
    )
    if not db_user:
        raise HTTPException(status_code=403, detail="User not found")

    roles    = db_user.role_objects["roles_list"]
    is_super = "super_admin" in roles

    # ★ FIX: Priority order for hospital_id resolution:
    #
    #   1. refresh token payload  ← most reliable; survives access token expiry
    #   2. expired access token   ← fallback for old clients that haven't re-logged-in
    #   3. fresh DB lookup        ← last resort (may differ from user's active branch)
    #   4. None                   ← super_admin with no branch selected (ok)

    hospital_id = payload.get("hospital_id")   # ← from refresh token (step 1)

    if not hospital_id and access_token:
        # Step 2 — try reading the expired access token (old behavior, kept as fallback)
        try:
            from auth.auth import JWT_SECRET, JWT_ALGORITHM
            import jwt as pyjwt
            old_payload = pyjwt.decode(
                access_token, JWT_SECRET,
                algorithms=[JWT_ALGORITHM],
                options={"verify_exp": False},
            )
            hospital_id = old_payload.get("hospital_id")
        except Exception:
            hospital_id = None

    if not hospital_id:
        # Step 3 — DB lookup
        hospital_id = _resolve_hospital(db, db_user)

    if not hospital_id and not is_super:
        raise HTTPException(
            status_code=403,
            detail="No active hospital assigned. Contact your administrator.",
        )

    new_access  = create_access_token(_build_access_payload(db_user, hospital_id))

    # ★ FIX: also carry hospital_id forward in the new refresh token
    new_refresh = create_refresh_token({
        "sub":         str(db_user.id),
        "username":    db_user.username,
        "hospital_id": hospital_id,          # ← keep it alive across rotations
    })

    response.set_cookie(key="access_token",  value=new_access,  httponly=True, secure=False, samesite="lax", max_age=60 * 15)
    response.set_cookie(key="refresh_token", value=new_refresh, httponly=True, secure=False, samesite="lax", max_age=60 * 60 * 24 * 7)
    return {"success": "Token refreshed"}


# ─────────────────────────────────────────────────────────────────────────────
# Hospital switching
# ─────────────────────────────────────────────────────────────────────────────

@router.post("/api/switch-hospital", status_code=200)
async def switch_hospital(
    data:     dict,
    response: Response,
    request:  Request,
    db:       Session = Depends(get_db),
    user:     User    = Depends(get_current_user),
):
    from models.models import Hospital

    target_hospital_id = data.get("hospital_id")
    if not target_hospital_id:
        raise HTTPException(status_code=400, detail="hospital_id is required")

    hospital = db.query(Hospital).filter(
        Hospital.id         == target_hospital_id,
        Hospital.is_active  == True,
        Hospital.is_deleted == False,
    ).first()
    if not hospital:
        raise HTTPException(status_code=404, detail="Hospital not found or inactive")

    roles    = getattr(user, "_roles", [])
    is_super = "super_admin" in roles

    if not is_super:
        assigned = db.query(UserHospital).filter(
            UserHospital.user_id     == user.id,
            UserHospital.hospital_id == hospital.id,
            UserHospital.is_active   == True,
            UserHospital.is_deleted  == False,
        ).first()
        if not assigned:
            raise HTTPException(
                status_code=403,
                detail="You are not assigned to this hospital.",
            )

    db_user = (
        db.query(User)
        .options(
            joinedload(User.roles).joinedload(UserRole.role)
                .joinedload(Role.permissions)
                .joinedload(RolePermission.permission),
            joinedload(User.doctor_profile),
            joinedload(User.staff_profile),
            joinedload(User.patient_profile),
        )
        .filter(User.id == user.id, User.is_deleted == False)
        .first()
    )

    new_access = create_access_token(
        _build_access_payload(db_user, str(hospital.id))
    )
    # ★ FIX: rotate refresh token with the new hospital_id baked in
    new_refresh = create_refresh_token({
        "sub":         str(db_user.id),
        "username":    db_user.username,
        "hospital_id": str(hospital.id),     # ← ADD THIS
    })

    response.set_cookie(
        key="access_token", value=new_access,
        httponly=True, secure=False, samesite="lax", max_age=60 * 15,
    )
    # ★ FIX: write the new refresh token cookie too
    response.set_cookie(
        key="refresh_token", value=new_refresh,
        httponly=True, secure=False, samesite="lax", max_age=60 * 60 * 24 * 7,
    )

    log_activity(db, user.id, "switch_hospital",
                 f"Switched to hospital '{hospital.name}'", request)

    return {
        "success":       f"Switched to {hospital.name}",
        "hospital_id":   str(hospital.id),
        "hospital_name": hospital.name,
    }

@router.get("/api/hospitals", status_code=200)
async def list_hospitals(
    db:   Session = Depends(get_db),
    user: User    = Depends(get_current_user),
):
    from models.models import Hospital

    # Reload user with roles so role_objects is accurate
    db_user = (
        db.query(User)
        .options(
            joinedload(User.roles).joinedload(UserRole.role),
        )
        .filter(User.id == user.id, User.is_deleted == False)
        .first()
    )
    roles    = db_user.role_objects["roles_list"] if db_user else []
    is_super = "super_admin" in roles

    if is_super:
        hospitals = (
            db.query(Hospital)
            .filter(Hospital.is_active == True, Hospital.is_deleted == False)
            .order_by(Hospital.name).all()
        )
    else:
        hospitals = (
            db.query(Hospital)
            .join(UserHospital, UserHospital.hospital_id == Hospital.id)
            .filter(
                UserHospital.user_id   == user.id,
                UserHospital.is_active == True,
                Hospital.is_active     == True,
                Hospital.is_deleted    == False,
            )
            .order_by(Hospital.name).all()
        )

    return {"result": [{"id": str(h.id), "name": h.name} for h in hospitals]}

# ─────────────────────────────────────────────────────────────────────────────
# Users — simple (existing, unchanged)
# ─────────────────────────────────────────────────────────────────────────────

@router.post("/api/user", status_code=status.HTTP_201_CREATED)
async def create_user(
    user:    UserCreate,
    request: Request,
    db:      Session = Depends(get_db),
):
    try:
        if db.query(User).filter(User.username == user.username, User.is_deleted == False).first():
            raise HTTPException(status_code=400, detail="Username already exists")
        new_user = User(
            username      = user.username,
            full_name     = user.full_name,
            email         = user.email,
            password_hash = await hash_password(user.password),
            is_active     = True,
        )
        db.add(new_user)
        db.commit()
        db.refresh(new_user)
        return JSONResponse(status_code=201, content={"success": "User created successfully", "id": str(new_user.id)})
    except HTTPException:
        raise
    except SQLAlchemyError as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/api/user/list", status_code=status.HTTP_200_OK)
async def get_users(
    page:     int           = Query(1, ge=1),
    per_page: int           = Query(30, ge=1),
    search:   Optional[str] = Query(None),
    db:       Session       = Depends(get_db),
    scope:    QueryScope    = Depends(get_scope),
):
    try:
        offset = (page - 1) * per_page
        base_q = db.query(User).filter(User.is_deleted == False)

        if not scope.is_super_admin:
            hospital_user_ids = (
                db.query(UserHospital.user_id)
                .filter(
                    UserHospital.hospital_id == scope.hospital_id,
                    UserHospital.is_deleted  == False,
                )
                .subquery()
            )
            base_q = base_q.filter(User.id.in_(hospital_user_ids))

        if search and search.strip():
            q = f"%{search.strip().lower()}%"
            base_q = base_q.filter(
                func.lower(User.username).like(q)
                | func.lower(func.coalesce(User.full_name, "")).like(q)
                | func.lower(func.coalesce(User.email,     "")).like(q)
            )

        total = base_q.count()
        users = (
            base_q
            .options(
                joinedload(User.roles)
                .joinedload(UserRole.role)
                .joinedload(Role.permissions)
                .joinedload(RolePermission.permission)
            )
            .offset(offset).limit(per_page).all()
        )
        result = []
        for u in users:
            d = {
                **u.__dict__,
                "roles":            u.role_objects["roles"],
                "roles_list":       u.role_objects["roles_list"],
                "permissions_list": u.permissions_object["perm_list"],
            }
            result.append(UserRead.model_validate(d).model_dump(mode="json"))
        return JSONResponse(content={"result": result, "total_count": total})
    except Exception as e:
        db.rollback()
        return JSONResponse(content={"error": str(e)})


@router.get("/api/hospital/{hospital_id}", status_code=200)
async def get_hospital(
    hospital_id: str,
    db:          Session = Depends(get_db),
    _:           User    = Depends(get_current_user),
):
    from models.models import Hospital
    h = db.query(Hospital).filter(
        Hospital.id         == hospital_id,
        Hospital.is_deleted == False,
    ).first()
    if not h:
        raise HTTPException(status_code=404, detail="Hospital not found")
    return {"result": {"id": str(h.id), "name": h.name}}


@router.put("/api/user/{user_id}", status_code=status.HTTP_200_OK)
async def update_user(
    user_id: str,
    user:    UserUpdate,
    request: Request,
    db:      Session = Depends(get_db),
    current: User    = Depends(get_current_user),
):
    try:
        obj = db.query(User).filter(User.id == user_id, User.is_deleted == False).first()
        if not obj:
            raise HTTPException(status_code=404, detail="User not found")
        update_data = user.model_dump(exclude_unset=True)
        if "password" in update_data:
            obj.password_hash = await hash_password(update_data.pop("password"))
        for key, value in update_data.items():
            setattr(obj, key, value)
        db.commit()
        db.refresh(obj)
        log_activity(db, current.id, "update_user", f"Updated user '{obj.username}'", request)
        return JSONResponse(content={"success": "User updated successfully"})
    except HTTPException:
        raise
    except SQLAlchemyError as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/api/user/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: str,
    request: Request,
    db:      Session = Depends(get_db),
    current: User    = Depends(get_current_user),
):
    try:
        obj = db.query(User).filter(User.id == user_id, User.is_deleted == False).first()
        if not obj:
            raise HTTPException(status_code=404, detail="User not found")
        username = obj.username
        db.delete(obj)
        db.commit()
        log_activity(db, current.id, "delete_user", f"Deleted user '{username}'", request)
    except HTTPException:
        raise
    except SQLAlchemyError as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/api/me", status_code=status.HTTP_200_OK)
async def get_me(
    user: User    = Depends(get_current_user),
    db:   Session = Depends(get_db),
):
    try:
        u = (
            db.query(User)
            .options(
                joinedload(User.roles).joinedload(UserRole.role)
                    .joinedload(Role.permissions)
                    .joinedload(RolePermission.permission),
                joinedload(User.doctor_profile),
                joinedload(User.staff_profile),
                joinedload(User.patient_profile),
            )
            .filter(User.id == user.id, User.is_deleted == False)
            .first()
        )
        if not u:
            raise HTTPException(status_code=404, detail="User not found")

        profile_type, profile_id = _resolve_profile(u)
        hospital_id = getattr(user, "_hospital_id", None)

        d = {
            **u.__dict__,
            "roles":            u.role_objects["roles"],
            "roles_list":       u.role_objects["roles_list"],
            "permissions":      u.permissions_object["perms"],
            "permissions_list": u.permissions_object["perm_list"],
            "profile_type":     profile_type,
            "profile_id":       profile_id,
            "hospital_id":      hospital_id,
        }
        return JSONResponse(content={"result": UserRead.model_validate(d).model_dump(mode="json")})
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ─────────────────────────────────────────────────────────────────────────────
# Users — full wizard (new)
# ─────────────────────────────────────────────────────────────────────────────

@router.post("/api/users/create-full", status_code=201)
async def create_user_full(
    data:    dict,
    request: Request,
    scope:   QueryScope = Depends(get_scope),
    db:      Session    = Depends(get_db),
    user:    User       = Depends(get_current_user),
):
    """
    Full user creation — handles account + profile + branch access + roles
    in a single atomic transaction.

    Supports:
      profile_type: "doctor" | "staff" | "patient" | null (admin)
      link_doctor_id / link_staff_id / link_patient_id  → link existing profile
      doctor{} / staff{} / patient{}                    → create new profile
    """
    if not data.get("username"):
        return JSONResponse(status_code=400, content={"error": "username is required"})
    if not data.get("password"):
        return JSONResponse(status_code=400, content={"error": "password is required"})

    if db.query(User).filter(User.username == data["username"], User.is_deleted == False).first():
        return JSONResponse(status_code=409, content={"error": "Username already taken"})
    if data.get("email"):
        if db.query(User).filter(User.email == data["email"], User.is_deleted == False).first():
            return JSONResponse(status_code=409, content={"error": "Email already in use"})

    try:
        # ── 1. Create User account ────────────────────────────────────────────
        new_user = User(
            username      = data["username"],
            password_hash = await hash_password(data["password"]),
            full_name     = data.get("full_name") or None,
            email         = data.get("email")     or None,
            is_active     = bool(data.get("is_active", True)),
        )
        db.add(new_user)
        db.flush()

        # ── 2. Assign global roles ────────────────────────────────────────────
        for role_id in (data.get("role_ids") or []):
            role = db.query(Role).filter(Role.id == role_id, Role.is_deleted == False).first()
            if role:
                db.add(UserRole(user_id=new_user.id, role_id=role.id))

        # ── 3. Assign hospital branches ───────────────────────────────────────
        for h_assign in (data.get("hospitals") or []):
            h_id = h_assign.get("hospital_id")
            if not h_id:
                continue
            from models.models import Hospital
            hospital = db.query(Hospital).filter(
                Hospital.id         == h_id,
                Hospital.is_deleted == False,
            ).first()
            if not hospital:
                continue
            db.add(UserHospital(
                user_id     = new_user.id,
                hospital_id = uuid.UUID(str(h_id)),
                role_id     = uuid.UUID(str(h_assign["role_id"])) if h_assign.get("role_id") else None,
                is_active   = bool(h_assign.get("is_active", True)),
            ))

        # ── 4. Profile ────────────────────────────────────────────────────────
        profile_type = data.get("profile_type")
        profile_id   = None

        if profile_type == "doctor":
            link_id = data.get("link_doctor_id")
            if link_id:
                doctor = db.query(Doctor).filter(
                    Doctor.id == link_id, Doctor.is_deleted == False,
                ).first()
                if not doctor:
                    return JSONResponse(status_code=404, content={"error": "Doctor not found"})
                if doctor.user_id:
                    return JSONResponse(status_code=409, content={"error": "Doctor already has a user account"})
                doctor.user_id = new_user.id
                profile_id = str(doctor.id)
            else:
                d = data.get("doctor", {})
                if not d.get("hospital_id"):
                    return JSONResponse(status_code=400, content={"error": "doctor.hospital_id is required"})
                if not d.get("name"):
                    return JSONResponse(status_code=400, content={"error": "doctor.name is required"})
                doctor_code, ok = generate_unique_id(db, Doctor, "doctor")
                if not ok:
                    raise Exception("Failed to generate doctor code")
                doctor = Doctor(
                    hospital_id      = uuid.UUID(str(d["hospital_id"])),
                    user_id          = new_user.id,
                    name             = d["name"],
                    specialization   = d.get("specialization")   or None,
                    qualification    = d.get("qualification")    or None,
                    doctor_code      = doctor_code,
                    phone            = d.get("phone")            or None,
                    email            = d.get("email")            or None,
                    consultation_fee = d.get("consultation_fee"),
                    department_id    = uuid.UUID(str(d["department_id"])) if d.get("department_id") else None,
                    is_active        = True,
                )
                db.add(doctor)
                db.flush()
                profile_id = str(doctor.id)

        elif profile_type == "staff":
            link_id = data.get("link_staff_id")
            if link_id:
                staff = db.query(Staff).filter(
                    Staff.id == link_id, Staff.is_deleted == False,
                ).first()
                if not staff:
                    return JSONResponse(status_code=404, content={"error": "Staff not found"})
                if staff.user_id:
                    return JSONResponse(status_code=409, content={"error": "Staff already has a user account"})
                staff.user_id = new_user.id
                profile_id = str(staff.id)
            else:
                s = data.get("staff", {})
                if not s.get("hospital_id"):
                    return JSONResponse(status_code=400, content={"error": "staff.hospital_id is required"})
                if not s.get("name"):
                    return JSONResponse(status_code=400, content={"error": "staff.name is required"})
                staff_code, ok = generate_unique_id(db, Staff, "staff")
                if not ok:
                    raise Exception("Failed to generate staff code")
                shift = None
                if s.get("shift"):
                    try:   shift = ShiftEnum(s["shift"])
                    except ValueError: pass
                staff = Staff(
                    hospital_id   = uuid.UUID(str(s["hospital_id"])),
                    user_id       = new_user.id,
                    name          = s["name"],
                    designation   = s.get("designation") or None,
                    staff_code    = staff_code,
                    phone         = s.get("phone")        or None,
                    email         = s.get("email")        or None,
                    shift         = shift,
                    joined_at     = datetime.now(timezone.utc),
                    department_id = uuid.UUID(str(s["department_id"])) if s.get("department_id") else None,
                    is_active     = True,
                )
                db.add(staff)
                db.flush()
                profile_id = str(staff.id)

        elif profile_type == "patient":
            link_id = data.get("link_patient_id")
            if link_id:
                patient = db.query(Patient).filter(
                    Patient.id == link_id, Patient.is_deleted == False,
                ).first()
                if not patient:
                    return JSONResponse(status_code=404, content={"error": "Patient not found"})
                if patient.user_id:
                    return JSONResponse(status_code=409, content={"error": "Patient already has a user account"})
                patient.user_id = new_user.id
                profile_id = str(patient.id)
            else:
                p = data.get("patient", {})
                if not p.get("hospital_id"):
                    return JSONResponse(status_code=400, content={"error": "patient.hospital_id is required"})
                if not p.get("name"):
                    return JSONResponse(status_code=400, content={"error": "patient.name is required"})
                patient_code, ok = generate_unique_id(db, Patient, "patient")
                if not ok:
                    raise Exception("Failed to generate patient code")
                gender      = None
                blood_group = None
                if p.get("gender"):
                    try:   gender = GenderEnum(p["gender"])
                    except ValueError: pass
                if p.get("blood_group"):
                    try:   blood_group = BloodGroupEnum(p["blood_group"])
                    except ValueError: pass
                from datetime import date as date_type
                patient = Patient(
                    hospital_id       = uuid.UUID(str(p["hospital_id"])),
                    user_id           = new_user.id,
                    name              = p["name"],
                    patient_code      = patient_code,
                    date_of_birth     = date_type.fromisoformat(p["date_of_birth"]) if p.get("date_of_birth") else None,
                    gender            = gender,
                    blood_group       = blood_group,
                    phone             = p.get("phone")             or None,
                    emergency_contact = p.get("emergency_contact") or None,
                    address           = p.get("address")           or None,
                    allergies         = p.get("allergies")         or None,
                    notes             = p.get("notes")             or None,
                    is_active         = True,
                )
                db.add(patient)
                db.flush()
                profile_id = str(patient.id)

        db.commit()
        log_activity(db, user.id, "create_user_full",
                     f"Created {profile_type or 'admin'} user '{new_user.username}'",
                     request, scope.hospital_id)

        return JSONResponse(status_code=201, content={
            "success":      "User created",
            "id":           str(new_user.id),
            "profile_type": profile_type,
            "profile_id":   profile_id,
        })

    except Exception as e:
        db.rollback()
        logger.error(f"create_user_full error: {e}")
        raise HTTPException(500, str(e))

@router.post("/api/users/add-profile", status_code=200)
async def add_profile_to_user(
    data:    dict,
    request: Request,
    scope:   QueryScope = Depends(get_scope),
    db:      Session    = Depends(get_db),
    user:    User       = Depends(get_current_user),
):
    """Add or link a profile to an existing user who has none."""
    user_id      = data.get("user_id")
    profile_type = data.get("profile_type")

    target = db.query(User).filter(
        User.id == user_id, User.is_deleted == False
    ).first()
    if not target:
        raise HTTPException(404, "User not found")

    # Check user doesn't already have this profile type
    if profile_type == "doctor"  and target.doctor_profile:
        return JSONResponse(status_code=409, content={"error": "User already has a doctor profile"})
    if profile_type == "staff"   and target.staff_profile:
        return JSONResponse(status_code=409, content={"error": "User already has a staff profile"})
    if profile_type == "patient" and target.patient_profile:
        return JSONResponse(status_code=409, content={"error": "User already has a patient profile"})

    try:
        profile_id = None

        if profile_type == "doctor":
            link_id = data.get("link_doctor_id")
            if link_id:
                doc = db.query(Doctor).filter(Doctor.id == link_id, Doctor.is_deleted == False).first()
                if not doc:
                    raise HTTPException(404, "Doctor not found")
                if doc.user_id:
                    return JSONResponse(status_code=409, content={"error": "Doctor already linked to another user"})
                doc.user_id = target.id
                profile_id  = str(doc.id)
            else:
                d = data.get("doctor", {})
                if not d.get("hospital_id") or not d.get("name"):
                    return JSONResponse(status_code=400, content={"error": "doctor.name and doctor.hospital_id required"})
                code, ok = generate_unique_id(db, Doctor, "doctor")
                if not ok: raise Exception("Failed to generate doctor code")
                doc = Doctor(
                    hospital_id      = uuid.UUID(str(d["hospital_id"])),
                    user_id          = target.id,
                    name             = d["name"],
                    doctor_code      = code,
                    specialization   = d.get("specialization")   or None,
                    qualification    = d.get("qualification")    or None,
                    phone            = d.get("phone")            or None,
                    email            = d.get("email")            or None,
                    consultation_fee = d.get("consultation_fee"),
                    department_id    = uuid.UUID(str(d["department_id"])) if d.get("department_id") else None,
                    is_active        = True,
                )
                db.add(doc); db.flush()
                profile_id = str(doc.id)

        elif profile_type == "staff":
            link_id = data.get("link_staff_id")
            if link_id:
                stf = db.query(Staff).filter(Staff.id == link_id, Staff.is_deleted == False).first()
                if not stf:
                    raise HTTPException(404, "Staff not found")
                if stf.user_id:
                    return JSONResponse(status_code=409, content={"error": "Staff already linked to another user"})
                stf.user_id = target.id
                profile_id  = str(stf.id)
            else:
                s = data.get("staff", {})
                if not s.get("hospital_id") or not s.get("name"):
                    return JSONResponse(status_code=400, content={"error": "staff.name and staff.hospital_id required"})
                code, ok = generate_unique_id(db, Staff, "staff")
                if not ok: raise Exception("Failed to generate staff code")
                shift = None
                if s.get("shift"):
                    try: shift = ShiftEnum(s["shift"])
                    except ValueError: pass
                stf = Staff(
                    hospital_id   = uuid.UUID(str(s["hospital_id"])),
                    user_id       = target.id,
                    name          = s["name"],
                    staff_code    = code,
                    designation   = s.get("designation") or None,
                    phone         = s.get("phone")        or None,
                    email         = s.get("email")        or None,
                    shift         = shift,
                    joined_at     = datetime.now(timezone.utc),
                    department_id = uuid.UUID(str(s["department_id"])) if s.get("department_id") else None,
                    is_active     = True,
                )
                db.add(stf); db.flush()
                profile_id = str(stf.id)

        elif profile_type == "patient":
            link_id = data.get("link_patient_id")
            if link_id:
                pat = db.query(Patient).filter(Patient.id == link_id, Patient.is_deleted == False).first()
                if not pat:
                    raise HTTPException(404, "Patient not found")
                if pat.user_id:
                    return JSONResponse(status_code=409, content={"error": "Patient already linked to another user"})
                pat.user_id = target.id
                profile_id  = str(pat.id)
            else:
                p = data.get("patient", {})
                if not p.get("hospital_id") or not p.get("name"):
                    return JSONResponse(status_code=400, content={"error": "patient.name and patient.hospital_id required"})
                code, ok = generate_unique_id(db, Patient, "patient")
                if not ok: raise Exception("Failed to generate patient code")
                from datetime import date as date_type
                gender = blood_group = None
                if p.get("gender"):
                    try: gender = GenderEnum(p["gender"])
                    except ValueError: pass
                if p.get("blood_group"):
                    try: blood_group = BloodGroupEnum(p["blood_group"])
                    except ValueError: pass
                pat = Patient(
                    hospital_id       = uuid.UUID(str(p["hospital_id"])),
                    user_id           = target.id,
                    name              = p["name"],
                    patient_code      = code,
                    date_of_birth     = date_type.fromisoformat(p["date_of_birth"]) if p.get("date_of_birth") else None,
                    gender            = gender,
                    blood_group       = blood_group,
                    phone             = p.get("phone")             or None,
                    emergency_contact = p.get("emergency_contact") or None,
                    is_active         = True,
                )
                db.add(pat); db.flush()
                profile_id = str(pat.id)

        db.commit()
        log_activity(db, user.id, "add_profile",
                     f"Added {profile_type} profile to user {target.username}", request, scope.hospital_id)
        return JSONResponse({"success": "Profile added", "profile_type": profile_type, "profile_id": profile_id})

    except Exception as e:
        db.rollback()
        logger.error(f"add_profile error: {e}")
        raise HTTPException(500, str(e))



@router.get("/api/users/list", status_code=200)
async def list_users_full(
    scope:              QueryScope    = Depends(get_scope),
    db:                 Session       = Depends(get_db),
    user:               User          = Depends(get_current_user),
    page:               int           = Query(1, ge=1),
    per_page:           int           = Query(20, ge=1, le=100),
    search:             Optional[str] = Query(None),
    profile_type:       Optional[str] = Query(None),
    hospital_id:        Optional[str] = Query(None),
    include_unassigned: bool          = Query(False),
    # include_unassigned=True  → show ONLY users with no hospital assignment
    # include_unassigned=False → normal scoped list (default)
):
    roles    = getattr(user, "_roles", [])
    is_super = "super_admin" in roles

    q = (
        db.query(User)
        .options(
            joinedload(User.roles).joinedload(UserRole.role),
            joinedload(User.hospitals).joinedload(UserHospital.hospital),
            joinedload(User.hospitals).joinedload(UserHospital.role),
            joinedload(User.doctor_profile),
            joinedload(User.staff_profile),
            joinedload(User.patient_profile),
        )
        .filter(User.is_deleted == False)
    )

    if include_unassigned:
        # Return users who have NO UserHospital row at all
        # Useful for the "assign to branch" flow
        assigned_ids = db.query(UserHospital.user_id).subquery()
        q = q.filter(~User.id.in_(assigned_ids))

    else:
        # Normal scoped list
        filter_hid = hospital_id or (str(scope.hospital_id) if scope.hospital_id else None)

        if filter_hid and not is_super:
            # Regular admin/staff — inner join so only assigned users appear
            q = q.join(UserHospital, UserHospital.user_id == User.id).filter(
                UserHospital.hospital_id == filter_hid
            )
        elif filter_hid and is_super:
            # Super admin with explicit hospital_id filter — honour it
            q = q.join(UserHospital, UserHospital.user_id == User.id).filter(
                UserHospital.hospital_id == filter_hid
            )
        # else: super_admin with no filter → sees ALL users, no join needed

    if search:
        s = f"%{search}%"
        q = q.filter(
            User.username.ilike(s) |
            User.full_name.ilike(s) |
            User.email.ilike(s)
        )

    if profile_type == "doctor":
        q = q.filter(User.doctor_profile  != None)  # noqa
    elif profile_type == "staff":
        q = q.filter(User.staff_profile   != None)  # noqa
    elif profile_type == "patient":
        q = q.filter(User.patient_profile != None)  # noqa

    total = q.distinct().count()
    items = (
        q.distinct()
        .order_by(User.created_at.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )

    def _brief(u: User) -> dict:
        roles_list    = [ur.role.name for ur in (u.roles or []) if ur.role]
        prof_type     = (
            "doctor"  if u.doctor_profile  else
            "staff"   if u.staff_profile   else
            "patient" if u.patient_profile else "admin"
        )
        prof_id = (
            str(u.doctor_profile.id)  if u.doctor_profile  else
            str(u.staff_profile.id)   if u.staff_profile   else
            str(u.patient_profile.id) if u.patient_profile else None
        )
        first_h = next(
            (uh for uh in (u.hospitals or []) if uh.is_active and uh.hospital),
            None,
        )
        return {
            "id":            str(u.id),
            "username":      u.username,
            "full_name":     u.full_name,
            "email":         u.email,
            "is_active":     u.is_active,
            "roles_list":    roles_list,
            "profile_type":  prof_type,
            "profile_id":    prof_id,          # ← was missing before
            "hospital_name": first_h.hospital.name     if first_h else None,
            "hospital_id":   str(first_h.hospital_id)  if first_h else None,
            "created_at":    u.created_at.isoformat()  if u.created_at else None,
        }

    return JSONResponse({"result": [_brief(u) for u in items], "total_count": total})


@router.get("/api/users/{user_id}", status_code=200)
async def get_user_full(
    user_id: str,
    db:      Session = Depends(get_db),
    user:    User    = Depends(get_current_user),
):
    u = (
        db.query(User)
        .options(
            joinedload(User.roles).joinedload(UserRole.role),
            joinedload(User.hospitals).joinedload(UserHospital.hospital),
            joinedload(User.hospitals).joinedload(UserHospital.role),
            joinedload(User.doctor_profile),
            joinedload(User.staff_profile),
            joinedload(User.patient_profile),
        )
        .filter(User.id == user_id, User.is_deleted == False)
        .first()
    )
    if not u:
        raise HTTPException(404, "User not found")

    profile_type, profile_id = _resolve_profile(u)
    roles_list = [ur.role.name for ur in (u.roles or []) if ur.role]
    hospitals  = [
        {
            "id":            str(uh.id),
            "hospital_id":   str(uh.hospital_id),
            "hospital_name": uh.hospital.name if uh.hospital else None,
            "role_id":       str(uh.role_id)  if uh.role_id  else None,
            "role_name":     uh.role.name      if uh.role     else None,
            "is_active":     uh.is_active,
        }
        for uh in (u.hospitals or []) if uh.hospital
    ]
    first_active = next((h["hospital_id"] for h in hospitals if h["is_active"]), None)

    return JSONResponse({"result": {
        "id":               str(u.id),
        "username":         u.username,
        "full_name":        u.full_name,
        "email":            u.email,
        "is_active":        u.is_active,
        "last_login_at":    u.last_login_at.isoformat() if u.last_login_at else None,
        "created_at":       u.created_at.isoformat()    if u.created_at    else None,
        "roles_list":       roles_list,
        "profile_type":     profile_type,
        "profile_id":       profile_id,
        "hospital_id":      first_active,
        "hospitals":        hospitals,
    }})


@router.patch("/api/users/{user_id}/toggle-active", status_code=200)
async def toggle_user_active(
    user_id: str,
    request: Request,
    scope:   QueryScope = Depends(get_scope),
    db:      Session    = Depends(get_db),
    user:    User       = Depends(get_current_user),
):
    u = db.query(User).filter(User.id == user_id, User.is_deleted == False).first()
    if not u:
        raise HTTPException(404, "User not found")
    u.is_active = not u.is_active
    db.commit()
    action = "activated" if u.is_active else "deactivated"
    log_activity(db, user.id, f"user_{action}", f"{action.capitalize()} user {u.username}", request, scope.hospital_id)
    return JSONResponse({"success": f"User {action}", "is_active": u.is_active})


@router.patch("/api/users/{user_id}/reset-password", status_code=200)
async def reset_user_password(
    user_id: str,
    data:    dict,
    request: Request,
    db:      Session = Depends(get_db),
    user:    User    = Depends(get_current_user),
):
    if not data.get("password"):
        return JSONResponse(status_code=400, content={"error": "password is required"})
    u = db.query(User).filter(User.id == user_id, User.is_deleted == False).first()
    if not u:
        raise HTTPException(404, "User not found")
    u.password_hash = await hash_password(data["password"])
    db.commit()
    log_activity(db, user.id, "reset_password", f"Reset password for {u.username}", request)
    return JSONResponse({"success": "Password reset"})


# ─────────────────────────────────────────────────────────────────────────────
# Single patient fetch
# ─────────────────────────────────────────────────────────────────────────────

@router.get("/api/patient/{patient_id}", status_code=status.HTTP_200_OK)
async def get_patient_by_id(
    patient_id: str,
    db:         Session    = Depends(get_db),
    scope:      QueryScope = Depends(get_scope),
):
    from schema.patient_schema import PatientRead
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
    return JSONResponse({"result": PatientRead.model_validate(patient).model_dump(mode="json")})


# ─────────────────────────────────────────────────────────────────────────────
# Roles
# ─────────────────────────────────────────────────────────────────────────────

@router.post("/api/role", status_code=status.HTTP_201_CREATED)
async def create_role(role: RoleCreate, request: Request, db: Session = Depends(get_db), current: User = Depends(get_current_user)):
    try:
        if db.query(Role).filter(Role.name == role.name.lower(), Role.is_deleted == False).first():
            return JSONResponse(status_code=409, content={"error": "Role already exists"})
        obj = Role(name=role.name.lower(), description=role.description)
        db.add(obj); db.commit(); db.refresh(obj)
        log_activity(db, current.id, "create_role", f"Created role '{obj.name}'", request)
        return JSONResponse(status_code=201, content=jsonable_encoder({"id": str(obj.id), "name": obj.name}))
    except SQLAlchemyError as e:
        db.rollback(); raise HTTPException(status_code=500, detail=str(e))


@router.get("/api/role", status_code=status.HTTP_200_OK)
async def get_roles(page: int = Query(1, ge=1), per_page: Optional[int] = Query(None, ge=1), db: Session = Depends(get_db)):
    try:
        base_q = db.query(Role).filter(Role.is_deleted == False)
        if per_page:
            roles  = base_q.offset((page - 1) * per_page).limit(per_page).all()
            total  = base_q.count()
            return JSONResponse(content={"result": [RoleRead.model_validate(r).model_dump(mode="json") for r in roles], "total_count": total})
        roles = base_q.order_by(Role.name).all()
        return JSONResponse(content={"result": [{"id": str(r.id), "name": r.name} for r in roles]})
    except Exception as e:
        db.rollback(); return JSONResponse(content={"error": str(e)})


@router.put("/api/role/{role_id}", status_code=status.HTTP_200_OK)
async def update_role(role_id: str, role: RoleUpdate, request: Request, db: Session = Depends(get_db), current: User = Depends(get_current_user)):
    try:
        obj = db.query(Role).filter(Role.id == role_id, Role.is_deleted == False).first()
        if not obj: raise HTTPException(status_code=404, detail="Role not found")
        for k, v in role.model_dump(exclude_unset=True).items(): setattr(obj, k, v)
        db.commit(); db.refresh(obj)
        log_activity(db, current.id, "update_role", f"Updated role '{obj.name}'", request)
        return JSONResponse(content={"success": "Role updated"})
    except HTTPException: raise
    except SQLAlchemyError as e: db.rollback(); raise HTTPException(status_code=500, detail=str(e))


@router.delete("/api/role/{role_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_role(role_id: str, request: Request, db: Session = Depends(get_db), current: User = Depends(get_current_user)):
    try:
        obj = db.query(Role).filter(Role.id == role_id, Role.is_deleted == False).first()
        if not obj: raise HTTPException(status_code=404, detail="Role not found")
        db.delete(obj); db.commit()
        log_activity(db, current.id, "delete_role", f"Deleted role '{obj.name}'", request)
    except HTTPException: raise
    except SQLAlchemyError as e: db.rollback(); raise HTTPException(status_code=500, detail=str(e))


# ─────────────────────────────────────────────────────────────────────────────
# Permissions
# ─────────────────────────────────────────────────────────────────────────────

@router.post("/api/permission", status_code=status.HTTP_201_CREATED)
async def create_permission(permission: PermissionCreate, request: Request, db: Session = Depends(get_db), current: User = Depends(get_current_user)):
    try:
        if db.query(Permission).filter_by(page=permission.page, action=permission.action).filter(Permission.is_deleted == False).first():
            return JSONResponse(status_code=409, content={"error": "Permission already exists"})
        obj = Permission(page=permission.page, action=permission.action, description=permission.description)
        db.add(obj); db.commit(); db.refresh(obj)
        log_activity(db, current.id, "create_permission", f"Created permission '{obj.page}:{obj.action.value}'", request)
        return JSONResponse(status_code=201, content={"success": "Permission created"})
    except SQLAlchemyError as e: db.rollback(); raise HTTPException(status_code=500, detail=str(e))


@router.get("/api/permission", status_code=status.HTTP_200_OK)
async def get_permissions(page: int = Query(1, ge=1), per_page: Optional[int] = Query(None, ge=1), db: Session = Depends(get_db)):
    try:
        base_q = db.query(Permission).filter(Permission.is_deleted == False)
        if per_page:
            perms = base_q.offset((page - 1) * per_page).limit(per_page).all()
            total = base_q.count()
            return JSONResponse(content={"result": [PermissionRead.model_validate(p).model_dump(mode="json") for p in perms], "total_count": total})
        perms = base_q.order_by(Permission.page).all()
        return JSONResponse(content={"result": [{"id": str(p.id), "permission": f"{p.page}-{p.action.value}"} for p in perms]})
    except Exception as e: db.rollback(); return JSONResponse(content={"error": str(e)})


@router.put("/api/permission/{permission_id}", status_code=status.HTTP_200_OK)
async def update_permission(permission_id: str, permission: PermissionUpdate, request: Request, db: Session = Depends(get_db), current: User = Depends(get_current_user)):
    try:
        obj = db.query(Permission).filter(Permission.id == permission_id, Permission.is_deleted == False).first()
        if not obj: raise HTTPException(status_code=404, detail="Permission not found")
        for k, v in permission.model_dump(exclude_unset=True).items(): setattr(obj, k, v)
        db.commit(); db.refresh(obj)
        log_activity(db, current.id, "update_permission", f"Updated permission '{obj.page}:{obj.action.value}'", request)
        return JSONResponse(content={"success": "Permission updated"})
    except HTTPException: raise
    except SQLAlchemyError as e: db.rollback(); raise HTTPException(status_code=500, detail=str(e))


@router.delete("/api/permission/{permission_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_permission(permission_id: str, request: Request, db: Session = Depends(get_db), current: User = Depends(get_current_user)):
    try:
        obj = db.query(Permission).filter(Permission.id == permission_id, Permission.is_deleted == False).first()
        if not obj: raise HTTPException(status_code=404, detail="Permission not found")
        db.delete(obj); db.commit()
        log_activity(db, current.id, "delete_permission", f"Deleted permission '{obj.page}:{obj.action.value}'", request)
    except HTTPException: raise
    except SQLAlchemyError as e: db.rollback(); raise HTTPException(status_code=500, detail=str(e))


# ─────────────────────────────────────────────────────────────────────────────
# RolePermission
# ─────────────────────────────────────────────────────────────────────────────

@router.post("/api/role/permission", status_code=status.HTTP_201_CREATED)
async def assign_permission_to_role(payload: RolePermissionCreate, request: Request, db: Session = Depends(get_db), current: User = Depends(get_current_user)):
    try:
        role = db.query(Role).filter(Role.id == payload.role_id, Role.is_deleted == False).first()
        perm = db.query(Permission).filter(Permission.id == payload.permission_id, Permission.is_deleted == False).first()
        if not role or not perm: raise HTTPException(status_code=404, detail="Role or permission not found")
        if db.query(RolePermission).filter_by(role_id=payload.role_id, permission_id=payload.permission_id).first():
            return JSONResponse(status_code=409, content={"error": "Already assigned"})
        db.add(RolePermission(role_id=role.id, permission_id=perm.id)); db.commit()
        log_activity(db, current.id, "assign_permission_to_role", f"Assigned '{perm.page}:{perm.action.value}' to '{role.name}'", request)
        return JSONResponse(content={"success": "Permission assigned to role"})
    except HTTPException: raise
    except SQLAlchemyError as e: db.rollback(); raise HTTPException(status_code=500, detail=str(e))


@router.get("/api/role/permission", status_code=status.HTTP_200_OK)
async def get_role_permissions(page: int = Query(1, ge=1), per_page: int = Query(10, ge=1), role_id: Optional[str] = Query(None), db: Session = Depends(get_db)):
    try:
        base_q = db.query(RolePermission).options(joinedload(RolePermission.role), joinedload(RolePermission.permission))
        if role_id: base_q = base_q.filter(RolePermission.role_id == role_id)
        total = base_q.count()
        rps   = base_q.offset((page - 1) * per_page).limit(per_page).all()
        return JSONResponse(content={"result": [{"id": str(rp.id), "role_name": rp.role.name, "permission": f"{rp.permission.page}-{rp.permission.action.value}", "role_id": str(rp.role_id), "permission_id": str(rp.permission_id)} for rp in rps], "total_count": total})
    except Exception as e: db.rollback(); return JSONResponse(content={"error": str(e)})


@router.delete("/api/role/permission/{rp_id}", status_code=status.HTTP_200_OK)
async def delete_role_permission(rp_id: str, request: Request, db: Session = Depends(get_db), current: User = Depends(get_current_user)):
    try:
        obj = db.query(RolePermission).filter(RolePermission.id == rp_id).first()
        if not obj: raise HTTPException(status_code=404, detail="Role permission not found")
        db.delete(obj); db.commit()
        log_activity(db, current.id, "remove_permission_from_role", f"Removed role-permission ({rp_id})", request)
        return JSONResponse(content={"success": "Role permission deleted successfully"})
    except HTTPException: raise
    except SQLAlchemyError as e: db.rollback(); raise HTTPException(status_code=500, detail=str(e))


# ─────────────────────────────────────────────────────────────────────────────
# UserRole
# ─────────────────────────────────────────────────────────────────────────────

@router.post("/api/user/role", status_code=status.HTTP_201_CREATED)
async def assign_role_to_user(payload: UserRoleCreate, request: Request, db: Session = Depends(get_db)):
    try:
        user = db.query(User).filter(User.id == payload.user_id, User.is_deleted == False).first()
        role = db.query(Role).filter(Role.id == payload.role_id, Role.is_deleted == False).first()
        if not user or not role: return JSONResponse(status_code=404, content={"error": "User or role not found"})
        if db.query(UserRole).filter_by(user_id=payload.user_id, role_id=payload.role_id).first():
            return JSONResponse(status_code=409, content={"error": "Already assigned"})
        db.add(UserRole(user_id=user.id, role_id=role.id)); db.commit()
        return JSONResponse(content={"success": "Role assigned to user"})
    except SQLAlchemyError as e: db.rollback(); raise HTTPException(status_code=500, detail=str(e))


@router.get("/api/user/role", status_code=status.HTTP_200_OK)
async def get_user_roles(page: int = Query(1, ge=1), per_page: int = Query(10, ge=1), user_id: Optional[str] = Query(None), db: Session = Depends(get_db)):
    try:
        base_q = db.query(UserRole).options(joinedload(UserRole.user), joinedload(UserRole.role))
        if user_id: base_q = base_q.filter(UserRole.user_id == user_id)
        total = base_q.count()
        urs   = base_q.offset((page - 1) * per_page).limit(per_page).all()
        return JSONResponse(content={"result": [{"id": str(ur.id), "user_name": ur.user.username, "user_email": ur.user.email, "role_name": ur.role.name, "user_id": str(ur.user_id), "role_id": str(ur.role_id)} for ur in urs], "total_count": total})
    except Exception as e: db.rollback(); return JSONResponse(content={"error": str(e)})


@router.delete("/api/user/role/{ur_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user_role(ur_id: str, request: Request, db: Session = Depends(get_db), current: User = Depends(get_current_user)):
    try:
        obj = db.query(UserRole).filter(UserRole.id == ur_id).first()
        if not obj: raise HTTPException(status_code=404, detail="User role not found")
        db.delete(obj); db.commit()
        log_activity(db, current.id, "remove_role_from_user", f"Removed user-role ({ur_id})", request)
    except HTTPException: raise
    except SQLAlchemyError as e: db.rollback(); raise HTTPException(status_code=500, detail=str(e))


# ─────────────────────────────────────────────────────────────────────────────
# Departments
# ─────────────────────────────────────────────────────────────────────────────

@router.post("/api/department", status_code=status.HTTP_201_CREATED)
async def create_department(dept: DepartmentCreate, request: Request, db: Session = Depends(get_db), scope: QueryScope = Depends(get_scope)):
    try:
        if db.query(Department).filter(Department.hospital_id == scope.hospital_id, Department.name == dept.name, Department.is_deleted == False).first():
            raise HTTPException(status_code=400, detail="Department already exists in this hospital")
        obj = Department(**dept.model_dump(), hospital_id=scope.hospital_id)
        db.add(obj); db.commit(); db.refresh(obj)
        log_activity(db, scope.user_id, "create_department", f"Created department '{obj.name}'", request)
        return JSONResponse(status_code=201, content={"success": "Department created"})
    except HTTPException: raise
    except SQLAlchemyError as e: db.rollback(); raise HTTPException(status_code=500, detail=str(e))


@router.get("/api/department", status_code=status.HTTP_200_OK)
async def get_departments(
    page:     int           = Query(1, ge=1),
    per_page: Optional[int] = Query(None, ge=1),
    db:       Session       = Depends(get_db),
    scope:    QueryScope    = Depends(get_scope),
):
    try:
        base_q = (
            db.query(Department)
            .options(joinedload(Department.doctors))
            .filter(Department.hospital_id == scope.hospital_id, Department.is_deleted == False)
        )
        if per_page:
            total = base_q.count()
            depts = base_q.order_by(Department.name).offset((page - 1) * per_page).limit(per_page).all()
            result = []
            for d in depts:
                head_name = None
                if d.head_doctor_id:
                    match = next((doc for doc in d.doctors if str(doc.id) == str(d.head_doctor_id)), None)
                    if match:
                        head_name = match.name
                    else:
                        from models.models import Doctor as DoctorModel
                        head_name = db.query(DoctorModel.name).filter(DoctorModel.id == d.head_doctor_id).scalar()
                result.append({
                    "id": str(d.id), "hospital_id": str(d.hospital_id),
                    "name": d.name, "description": d.description,
                    "head_doctor_id": str(d.head_doctor_id) if d.head_doctor_id else None,
                    "head_doctor_name": head_name, "is_active": d.is_active,
                })
            return JSONResponse(content={"result": result, "total_count": total})
        depts = base_q.order_by(Department.name).all()
        return JSONResponse(content={"result": [{"id": str(d.id), "name": d.name} for d in depts]})
    except Exception as e:
        db.rollback(); return JSONResponse(content={"error": str(e)})


@router.put("/api/department/{dept_id}", status_code=status.HTTP_200_OK)
async def update_department(dept_id: str, dept: DepartmentUpdate, request: Request, db: Session = Depends(get_db), scope: QueryScope = Depends(get_scope)):
    try:
        obj = db.query(Department).filter(
            Department.id == dept_id, Department.hospital_id == scope.hospital_id, Department.is_deleted == False
        ).first()
        if not obj: raise HTTPException(status_code=404, detail="Department not found")
        for k, v in dept.model_dump(exclude_unset=True).items(): setattr(obj, k, v)
        db.commit(); db.refresh(obj)
        log_activity(db, scope.user_id, "update_department", f"Updated department '{obj.name}'", request)
        return JSONResponse(content={"success": "Department updated"})
    except HTTPException: raise
    except SQLAlchemyError as e: db.rollback(); raise HTTPException(status_code=500, detail=str(e))


@router.delete("/api/department/{dept_id}", status_code=status.HTTP_200_OK)
async def delete_department(dept_id: str, request: Request, db: Session = Depends(get_db), scope: QueryScope = Depends(get_scope)):
    try:
        obj = db.query(Department).filter(
            Department.id == dept_id, Department.hospital_id == scope.hospital_id, Department.is_deleted == False
        ).first()
        if not obj: raise HTTPException(status_code=404, detail="Department not found")
        db.delete(obj); db.commit()
        log_activity(db, scope.user_id, "delete_department", f"Deleted department '{obj.name}'", request)
        return JSONResponse(content={"success": "Department deleted"})
    except HTTPException: raise
    except SQLAlchemyError as e: db.rollback(); raise HTTPException(status_code=500, detail=str(e))


# ─────────────────────────────────────────────────────────────────────────────
# Dashboard
# ─────────────────────────────────────────────────────────────────────────────
@router.get("/api/dashboard", status_code=status.HTTP_200_OK)
async def dashboard(
    db:    Session    = Depends(get_db),
    scope: QueryScope = Depends(get_scope),
):
    try:
        from models.enums import BedStatusEnum, BillingStatusEnum
        today = date.today()
        h_id  = scope.hospital_id

        total_today = db.query(Appointment).filter(
            Appointment.hospital_id == h_id,
            cast(Appointment.scheduled_at, Date) == today,
            Appointment.is_deleted == False,
        ).count()

        total_patients = db.query(Patient).filter(
            Patient.hospital_id == h_id,
            Patient.is_deleted  == False,
        ).count()

        # ── Beds ──────────────────────────────────────────────────────────────
        beds_occupied = db.query(func.count(Bed.id)).filter(
            Bed.hospital_id == h_id,
            Bed.status      == BedStatusEnum.occupied,
        ).scalar() or 0

        # ★ also return total so frontend can show "3 of 20 occupied"
        beds_total = db.query(func.count(Bed.id)).filter(
            Bed.hospital_id == h_id,
        ).scalar() or 0

        # ── Revenue ───────────────────────────────────────────────────────────
        revenue_today = db.query(
            func.coalesce(func.sum(Billing.paid_amount), 0)
        ).filter(
            Billing.hospital_id == h_id,
            Billing.is_deleted  == False,
            Billing.status      == BillingStatusEnum.paid,
            cast(Billing.paid_at, Date) == today,
        ).scalar() or 0

        pending_today = db.query(func.count(Billing.id)).filter(
            Billing.hospital_id == h_id,
            Billing.is_deleted  == False,
            Billing.status      == BillingStatusEnum.pending,
            cast(Billing.created_at, Date) == today,
        ).scalar() or 0

        return JSONResponse(content={"data": {
            "total_appointments_today": total_today,
            "total_patients":           total_patients,
            "beds_occupied":            beds_occupied,
            "beds_total":               beds_total,        # ★ new
            "revenue_collected_today":  float(revenue_today),
            "pending_invoices_today":   pending_today,
        }})
    except Exception as e:
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))

user_routes = router
from fastapi import status, HTTPException, APIRouter, Depends, Query, Body
from fastapi.responses import JSONResponse
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from database.database import SessionLocal
from models.models import User, Role, Permission, RolePermission, UserRole, Department, Appointment
from schema.schema import *
from datetime import datetime, timezone, date
from auth.auth import *
from sqlalchemy import func, Date, cast, and_
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import joinedload, selectinload
from typing import List
from config.config import settings
# from auth.auth import get_user_from_token, decode_access_token, decode_refresh_token
from utils.helpers import hash_password, verify_hashed_password
from typing import Any, Dict
from utils.helpers import flatten_model, get_role_based_model_data
from utils.serializer import get_staff_user
from utils.logger import setup_logger
import sys, os
logger = setup_logger()

# Create a database session
db = SessionLocal()

# Create an API router
router = APIRouter()

# Define the OAuth2 password bearer scheme
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/login")



@router.post("/refresh")
def refresh_token(refresh_token: str = Body(..., embed=True)):
    try:
        payload = jwt.decode(refresh_token, JWT_REFRESH_SECRET, algorithms=[JWT_ALGORITHM])
        user_id = payload.get("sub")
        username = payload.get("username")
        db_user = db.query(User).filter(User.username == username).first()
        if not user_id or not db_user:
            raise HTTPException(status_code=403, detail="Invalid token")
        access_payload = {
            "sub": str(db_user.id),
            "username": db_user.username,
            "roles": [role.name for role in db_user.role_objects],
            "is_active": db_user.is_active,
        }
        new_access_token = create_access_token(access_payload)
        new_refresh_token = create_refresh_token({"sub": str(db_user.id), "username": db_user.username})
        return {
            "access_token": new_access_token,
            "refresh_token": new_refresh_token,
            "token_type": "bearer"
        }
    except Exception:
        raise HTTPException(status_code=403, detail="Invalid refresh token")



@router.post('/api/role',response_model=str,status_code=status.HTTP_201_CREATED)
async def create_role(role: RoleCreate, 
                    #   _:None= Depends(has_permission(page="role", action="create"))
                      ):
    try:
        #check role exists or not 
        role_exists = db.query(Role).filter(Role.name == role.name.lower()).first()
        if role_exists:
            return JSONResponse(status_code=status.HTTP_400_BAD_REQUEST, content={"error": "Role already exists"})
        new_role = Role(name=role.name.lower())
        db.add(new_role)
        db.commit()
        db.refresh(new_role)
        return JSONResponse(status_code=status.HTTP_200_OK, content={"success": "Role Creation is successful"})
    except SQLAlchemyError as e:
        print(e)
        return str(e)
    
@router.get('/api/role', response_model=dict, status_code=status.HTTP_200_OK)
async def get_roles(page: int = Query(1, ge=1), per_page: int = Query(None, ge=1)):
    try:
        user_roles_obj = db.query(Role)
        if per_page:
            offset = (page - 1) * per_page
            user_roles = user_roles_obj.offset(offset).limit(per_page).all()
            total_count = db.query(Role).count()
            result = [RoleRead.model_validate(role).model_dump(mode='json') for role in user_roles]
            return JSONResponse(content={'result': result, "total_count": total_count})
        else:
            user_roles = user_roles_obj.all()
            result = [{"id":str(role.id), "name":role.name} for role in user_roles]
            return JSONResponse(content={'result': result})
    except Exception as e:
        return JSONResponse(content={'error': str(e)})
    
@router.put('/api/role/{role_id}', response_model=str, status_code=status.HTTP_200_OK)
async def update_role(role_id: str, role: RoleCreate):
    try:
        existing_role = db.query(Role).filter(Role.id == role_id).first()
        if not existing_role:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role not found")
        existing_role.name = role.name
        db.commit()
        db.refresh(existing_role)
        return "Role updated successfully"
    except SQLAlchemyError as e:
        print(e)
        return str(e)
    
@router.delete('/api/role/{role_id}', status_code=status.HTTP_204_NO_CONTENT)
async def delete_role(role_id: str):
    try:
        existing_role = db.query(Role).filter(Role.id == role_id).first()
        if not existing_role:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role not found")
        db.delete(existing_role)
        db.commit()
        return JSONResponse(status_code=status.HTTP_204_NO_CONTENT, content={"message": "Role deleted successfully"})
    except SQLAlchemyError as e:
        print(e)
        return JSONResponse(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, content={"error": str(e)})
    
    
@router.post('/api/permission', status_code=status.HTTP_201_CREATED)
async def create_permission(permission: PermissionCreate):
    try:
        result_obj  = db.query(Permission).filter_by(
            action=permission.action,
            page=permission.page
        ).first()
        if result_obj:
            return JSONResponse(content={"error":"Permission Already Created !!!!"})
        new_permission = Permission(action=permission.action, page=permission.page)
        db.add(new_permission)
        db.commit()
        db.refresh(new_permission)
        return JSONResponse(content={"success":"Permission Creation is successful"},status_code=status.HTTP_201_CREATED)
    except SQLAlchemyError as e:
        print(e)
        return JSONResponse(content={"error":f"Opps !!!! - {str(e)}"})
    
@router.get('/api/permission', status_code=status.HTTP_200_OK)
async def get_permissions(page: int = Query(1, ge=1), per_page: int = Query(None, ge=1)):
    try:
        if per_page:
            offset = (page - 1) * per_page
            permissions = db.query(Permission).offset(offset).limit(per_page).all()
            total_count = db.query(Permission).count()
            result = [PermissionRead.model_validate(permission).model_dump(mode='json') for permission in permissions]
            return JSONResponse(content={'result': result, "total_count": total_count})
        else:
            permissions = db.query(Permission).all()
            result =[{"id":str(permission.id),"permission":f"{permission.page}-{permission.action}"} for permission in permissions ]
            return JSONResponse(content={'result': result})
    except Exception as e:
        return JSONResponse(content={'error': str(e)})

@router.put('/api/permission/{permission_id}', status_code=status.HTTP_200_OK)
async def update_permission(permission_id: str, permission: PermissionUpdate):
    try:
        existing_permission = db.query(Permission).filter(Permission.id == permission_id).first()
        if not existing_permission:
            return JSONResponse(status_code=status.HTTP_404_NOT_FOUND, content={"success":"Permission not found"})
        existing_permission.action = permission.action
        existing_permission.page = permission.page
        db.commit()
        db.refresh(existing_permission)
        return JSONResponse(content={"success":"Permission updated successfully"},status_code=status.HTTP_200_OK)
    except SQLAlchemyError as e:
        print(e)
        return str(e)
    
@router.delete('/api/permission/{permission_id}', status_code=status.HTTP_204_NO_CONTENT)
async def delete_permission(permission_id: str):
    try:
        existing_permission = db.query(Permission).filter(Permission.id == permission_id).first()
        if not existing_permission:
            return JSONResponse(status_code=status.HTTP_404_NOT_FOUND, content={"error":"Permission not found"})
        db.delete(existing_permission)
        db.commit()
        return JSONResponse(status_code=status.HTTP_204_NO_CONTENT, content={"message": "Permission deleted successfully"})
    except SQLAlchemyError as e:
        print(e)
        return JSONResponse(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, content={"error": str(e)})   

@router.post('/api/role/permission', response_model=str, status_code=status.HTTP_201_CREATED)
async def assign_permission_to_role(permissions: RolePermissionCreate):
    try:
        role = db.query(Role).filter(Role.id == permissions.role_id).first()
        permission = db.query(Permission).filter(Permission.id == permissions.permission_id).first()
        
        if not role or not permission:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role or Permission not found")
        rol_per_obj = (
            db.query(RolePermission)
            .filter(and_(
                RolePermission.role_id == permissions.role_id,
                RolePermission.permission_id == permissions.permission_id
            ))
            .first()
        )
        if rol_per_obj:
            return JSONResponse({"error":"Role Permission Already exists!!!!!!"})
        role_permission = RolePermission(role_id=role.id, permission_id=permission.id)
        db.add(role_permission)
        db.commit()
        return JSONResponse({"success":"Permission assigned to role successfully"})
    except SQLAlchemyError as e:
        print(e)
        return str(e)
    
@router.get('/api/role/permission', response_model=dict, status_code=status.HTTP_200_OK)
async def get_role_permissions(page: int = Query(1, ge=1), per_page: int = Query(10, ge=1)):
    try:
        offset = (page - 1) * per_page
        role_permissions = db.query(RolePermission)\
            .options(joinedload(RolePermission.role),joinedload(RolePermission.permission))\
            .offset(offset).limit(per_page).all()
        total_count = db.query(RolePermission).count()
        
        result = [{"id":str(rp.id),
                   "role_name":rp.role.name,
                   "permission":f"{rp.permission.page}-{rp.permission.action}",
                   "role_id":str(rp.role.id),
                   "permission_id":str(rp.permission.id)}
                  for rp in role_permissions]
        return JSONResponse(content={'result': result, "total_count": total_count})
    except Exception as e:
        return JSONResponse(content={'error': str(e)})

@router.put('/api/role/permission/{role_permission_id}', response_model=str, status_code=status.HTTP_200_OK)
async def update_role_permission(role_permission_id: str, role_permission: RolePermissionUpdate):
    try:
        existing_role_permission = db.query(RolePermission).filter(RolePermission.id == role_permission_id).first()
        if not existing_role_permission:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role Permission not found")
        
        existing_role_permission.role_id = role_permission.role_id
        existing_role_permission.permission_id = role_permission.permission_id
        db.commit()
        db.refresh(existing_role_permission)
        return "Role Permission updated successfully"
    except SQLAlchemyError as e:
        print(e)
        return str(e)
    
@router.delete('/api/role/permission/{role_permission_id}', status_code=status.HTTP_204_NO_CONTENT)
async def delete_role_permission(role_permission_id: str):
    try:
        existing_role_permission = db.query(RolePermission).filter(RolePermission.id == role_permission_id).first()
        if not existing_role_permission:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role Permission not found")
        
        db.delete(existing_role_permission)
        db.commit()
        return JSONResponse(status_code=status.HTTP_204_NO_CONTENT, content={"message": "Role Permission deleted successfully"})
    except SQLAlchemyError as e:
        print(e)
        return JSONResponse(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, content={"error": str(e)})
    
@router.post('/api/user', response_model=str, status_code=status.HTTP_201_CREATED)
async def create_user(user: UserCreate):
    try:
        # Hash the user's password
        hashed_password = await hash_password(user.password)
        new_user = User(
            username=user.username,
            password_hash=hashed_password,
            is_active=True,
            created_at=datetime.now(timezone.utc)  # Use UTC timezone
        )
        
        # Check if a user with the same username already exists
        db_item = db.query(User).filter(User.username == new_user.username).first()
        
        if db_item is not None:
            raise HTTPException(status_code=400, detail="User with the username already exists")
        
        # Add the new user to the database
        db.add(new_user)
        db.commit()
        db.refresh(new_user)
        
        return "User Creation is successful"
    except SQLAlchemyError as e:
        print(e)
        return str(e)
    
@router.get('/api/user/list', response_model=dict, status_code=status.HTTP_200_OK)
async def get_users(page: int = Query(1, ge=1), per_page: int = Query(30, ge=1)):
    try:
        offset = (page - 1) * per_page
        users = (
            db.query(User)
            .options(
                joinedload(User.roles).joinedload(UserRole.role).joinedload(Role.permissions).joinedload(RolePermission.permission)
            )
            .offset(offset)
            .limit(per_page)
            .all()
        )
        total_count = db.query(User).count()

        result = []
        for user in users:
            # Use the properties you defined for roles and permissions
            user_roles = user.role_objects
            user_permissions = user.permissions_object

            # Build a dict for UserRead, replacing roles and permissions with the correct objects
            user_dict = {**user.__dict__, "roles": user_roles, "permissions": user_permissions}
            # Validate and dump as JSON
            user_data = UserRead.model_validate(user_dict).model_dump(mode='json')
            result.append(user_data)

        return JSONResponse(content={'result': result, "total_count": total_count})
    except Exception as e:
        return JSONResponse(content={'error': str(e)})

@router.put('/api/user/{user_id}', response_model=str, status_code=status.HTTP_200_OK)
async def update_user(user_id: str, user: UserUpdate): 
    try:
        existing_user = db.query(User).filter(User.id == user_id).first()
        if not existing_user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
        
        # Update user details
        existing_user.username = user.username
        if user.password:
            existing_user.password_hash = await hash_password(user.password)
        existing_user.is_active= user.is_active
        db.commit()
        db.refresh(existing_user)
        return "User updated successfully"
    except SQLAlchemyError as e:
        print(e)
        return str(e)

@router.get('/api/user', response_model=dict, status_code=status.HTTP_200_OK)
async def get_user(user: User = Depends(get_current_user),):
    try:
        user = (
            db.query(User)
            .options(
                joinedload(User.roles).joinedload(UserRole.role).joinedload(Role.permissions).joinedload(RolePermission.permission),
                joinedload(User.doctor_profile),
                joinedload(User.staff_profile),
                joinedload(User.patient_profile),
            )
            .filter(User.id == user.id)
            .first()
        )
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

        if user.doctor_profile:
            user_type = "doctor"
            profile_id = str(user.doctor_profile.id)
        elif user.staff_profile:
            user_type = "staff"
            profile_id = str(user.staff_profile.id)
        elif user.patient_profile:
            user_type = "patient"
            profile_id = str(user.patient_profile.id)
        else:
            user_type = "unknown"
            profile_id = None
            
        user_roles = user.role_objects
        user_permissions = user.permissions_object

        # Build a dict for UserRead, replacing roles and permissions with the correct objects
        user_dict = {
            **user.__dict__,
            "roles": user_roles,
            "permissions": user_permissions,
            "profile_type": user_type,
            "profile_id": profile_id
        }

        # Validate and dump as JSON
        user_data = UserRead.model_validate(user_dict).model_dump(mode='json')
        return JSONResponse(status_code=status.HTTP_200_OK, content={"result": user_data})
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
        
@router.delete('/api/user/{user_id}', status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(user_id: str):    
    try:
        existing_user = db.query(User).filter(User.id == user_id).first()
        if not existing_user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
        
        db.delete(existing_user)
        db.commit()
        return JSONResponse(status_code=status.HTTP_204_NO_CONTENT, content={"message": "User deleted successfully"})
    except SQLAlchemyError as e:
        print(e)
        return JSONResponse(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, content={"error": str(e)})

@router.post('/api/user/role', response_model=str, status_code=status.HTTP_201_CREATED)
async def assign_role_to_user(user_role: UserRoleCreate):
    try:
        # Check if the user and role exist
        user = db.query(User).filter(User.id == user_role.user_id).first()
        role = db.query(Role).filter(Role.id == user_role.role_id).first()
        if not user or not role:
            return JSONResponse(content={"error":"User or Role not found"})
            # raise HTTPException(status_code=404, detail="User or Role not found")

        # Check if the user-role assignment already exists
        user_role_exists = db.query(UserRole).filter(
            UserRole.user_id == user_role.user_id, UserRole.role_id == user_role.role_id
        ).first()
        if user_role_exists:
            return JSONResponse(content={"error":"User and Role already assigned"})
            # raise HTTPException(status_code=400, detail="User and Role already assigned")

        # Assign the role to the user
        user_role = UserRole(user_id=user.id, role_id=role.id)
        db.add(user_role)
        db.commit()
        return JSONResponse(content={"success":"Role assigned to user successfully"})
    except SQLAlchemyError as e:
        print(e)
        return str(e)

@router.get('/api/user/role/list', response_model=dict, status_code=status.HTTP_200_OK)
async def get_user_roles(page: int = Query(1, ge=1), per_page: int = Query(10, ge=1)):
    try:
        offset = (page - 1) * per_page
        user_roles = (db.query(UserRole)
                      .options(joinedload(UserRole.user),joinedload(UserRole.role)) 
                    .offset(offset).limit(per_page).all())
        total_count = db.query(UserRole).count()
        
        result = [{"id":str(ur.id), "username":ur.user.username,
                   "role_name":ur.role.name, "user_id":str(ur.user_id), 
                   "role_id":str(ur.role_id)} for ur in user_roles]
        return JSONResponse(content={'result': result, "total_count": total_count})
    except Exception as e:
        return JSONResponse(content={'error': str(e)})
    
@router.put('/api/user/role/{user_role_id}', response_model=str, status_code=status.HTTP_200_OK)
async def update_user_role(user_role_id: str, user_role: UserRoleUpdate):
    try:
        existing_user_role = db.query(UserRole).filter(UserRole.id == user_role_id).first()
        if not existing_user_role:
            return JSONResponse(content={"error":"User Role not found"})
            # raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User Role not found")
        
        existing_user_role.user_id = user_role.user_id
        existing_user_role.role_id = user_role.role_id
        db.commit()
        db.refresh(existing_user_role)
        return JSONResponse(content={"success":"User Role updated successfully"})
    except SQLAlchemyError as e:
        print(e)
        return str(e)

@router.delete('/api/user/role/{user_role_id}', status_code=status.HTTP_204_NO_CONTENT)
async def delete_user_role(user_role_id: str): 
    try:
        existing_user_role = db.query(UserRole).filter(UserRole.id == user_role_id).first()
        if not existing_user_role:
            return JSONResponse(status_code=status.HTTP_404_NOT_FOUND, content={"error":"User Role not found"})
        
        db.delete(existing_user_role)
        db.commit()
        return JSONResponse(status_code=status.HTTP_204_NO_CONTENT, content={"message": "User Role deleted successfully"})
    except SQLAlchemyError as e:
        print(e)
        return JSONResponse(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, content={"error": str(e)})
    
@router.post('/api/department', response_model=str, status_code=status.HTTP_201_CREATED)
async def create_department(department: DepartmentCreate):
    try:
        # Create a new department
        department_exists = db.query(Department).filter(Department.name == department.name).first()
        if department_exists:  
            raise HTTPException(status_code=400, detail="Department already exists")
        new_department = Department(name=department.name)
        db.add(new_department)
        db.commit()
        db.refresh(new_department)
        return "Department Creation is successful"
    except SQLAlchemyError as e:
        print(e)
        return str(e)

@router.get('/api/department', response_model=dict, status_code=status.HTTP_200_OK)
async def get_departments(page: int = Query(1, ge=1), per_page: int = Query(30, ge=1)):
    try:
        offset = (page - 1) * per_page
        departments = db.query(Department).offset(offset).limit(per_page).all()
        total_count = db.query(Department).count()
        
        result = [DepartmentRead.model_validate(department).model_dump(mode='json') for department in departments]
        return JSONResponse(content={'result': result, "total_count": total_count})
    except Exception as e:
        return JSONResponse(content={'error': str(e)})

@router.put('/api/department/{department_id}', response_model=str, status_code=status.HTTP_200_OK)
async def update_department(department_id: str, department: DepartmentUpdate):
    try:
        existing_department = db.query(Department).filter(Department.id == department_id).first()
        if not existing_department:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found")
        
        existing_department.name = department.name
        db.commit()
        db.refresh(existing_department)
        return "Department updated successfully"
    except SQLAlchemyError as e:
        print(e)
        return str(e)

@router.delete('/api/department/{department_id}', status_code=status.HTTP_204_NO_CONTENT)
async def delete_department(department_id: str, ):
    try:
        existing_department = db.query(Department).filter(Department.id == department_id).first()
        if not existing_department:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found")
        
        db.delete(existing_department)
        db.commit()
        return JSONResponse(status_code=status.HTTP_204_NO_CONTENT, content={"message": "Department deleted successfully"})
    except SQLAlchemyError as e:
        print(e)
        return JSONResponse(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, content={"error": str(e)})


@router.post('/login', response_model=dict, status_code=status.HTTP_200_OK)
async def login_user(form_data: OAuth2PasswordRequestForm = Depends()):
    try:
        # Fetch the user from the database
        db_user = db.query(User).filter(User.username == form_data.username).first()
        if not db_user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

        # Verify the user's password
        is_password_valid = await verify_hashed_password(form_data.password, db_user.password_hash)
        if not is_password_valid:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid credentials")

        # Generate a JWT token (assuming sign_jwt is defined elsewhere)
        access_payload = {
            "sub": str(db_user.id),
            "username": db_user.username,
            "roles": [role.name for role in db_user.role_objects],# Assuming role_objects is a property that returns user roles
            "is_active": db_user.is_active,
        }
        access_token = create_access_token(access_payload)
        refresh_token = create_refresh_token({"sub": str(db_user.id), "username": db_user.username})
        return {"access_token": access_token, "refresh_token":refresh_token,"token_type": "bearer"}
    except SQLAlchemyError as e:
        print(e)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal server error")

@router.post('/api/login', response_model=dict, status_code=status.HTTP_200_OK)
async def api_login_user(login: LoginRequest):
    try:
        # Fetch the user from the database
        db_user = db.query(User).filter(User.username == login.username).first()
        if not db_user:
            return JSONResponse(status_code=status.HTTP_404_NOT_FOUND, content={"error":"User not found"})

        # Verify the user's password
        is_password_valid = await verify_hashed_password(login.password, db_user.password_hash)
        if not is_password_valid:
            return JSONResponse(status_code=status.HTTP_403_FORBIDDEN, content={"error":"Invalid credentials"})
        if db_user and not db_user.is_active:
            return JSONResponse(status_code=status.HTTP_403_FORBIDDEN, content={"error":"User is not active"})
        # Generate a JWT token (assuming sign_jwt is defined elsewhere)
        access_payload = {
            "sub": str(db_user.id),
            "username": db_user.username,
            "roles": [role.name for role in db_user.role_objects],# Assuming role_objects is a property that returns user roles
            "is_active": db_user.is_active,
        }
        
        access_token = create_access_token(access_payload)
        refresh_token = create_refresh_token({"sub": str(db_user.id), "username": db_user.username})
        return {"access_token": access_token, "refresh_token":refresh_token}
    except SQLAlchemyError as e:
        print(e)
        return JSONResponse(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, content={"error":"Internal server error"})

@router.get('/api/dashboard')
async def dashboard():
    content={}
    try:
        total_booking = db.query(Appointment).filter(cast(Appointment.created_at, Date) ==date.today()).count()
        content['total_booking']= total_booking

        return JSONResponse(content={'data':content})
    except Exception as e:
        print(e)


@router.get('/api/allusers',status_code=status.HTTP_200_OK)
async def getAllUsers():
    try:
        result_obj =  db.query(User).all()
        result= [{"id":str(usr.id), "username":usr.username} for usr in result_obj]
        return JSONResponse(content={'result':result}) 
    except Exception as e:
        exc_type, exc_obj, exc_tb = sys.exc_info()
        fname = os.path.split(exc_tb.tb_frame.f_code.co_filename)[1]
        logger.error(exc_type, fname, exc_tb.tb_lineno)
        logger.error(str(e))
        return JSONResponse(content={"error":str(e)}) 

# # Endpoint for creating a new user
# @router.post('/signup/', response_model=str, status_code=status.HTTP_201_CREATED)
# async def create_a_user(data: SignupRequest):
#     try:
#         # Hash the user's password
#         hashed_password = await hash_password(data.user.password)
#         # Create a new user object
#         new_user = User(
#             username=data.user.username,
#             password=hashed_password,
#             role=data.user.role,
#             date=datetime.now().strftime("%Y-%m-%d"),
#             time=datetime.now().strftime("%H:%M:%S"),
#             is_active=Status.ACTIVE.value
#         )

#         # Check if a user with the same email already exists
#         db_item = db.query(User).filter(User.username == new_user.username).first()

#         if db_item is not None:
#             raise HTTPException(status_code=400, detail="User with the email already exists")

#         # Add the new user to the database
#         db.add(new_user)
#         db.commit()
#         db.refresh(new_user)

#         if data.user.role == Role.PATIENT.value:
#             new_patient = Patient(
#                 user_id=new_user.id,
#                 full_name=data.patient.full_name,
#                 date_of_birth= data.patient.date_of_birth,
#                 phone_number=data.patient.phone_number,
#                 gender=data.patient.gender,
#                 blood_group=data.patient.blood_group,
#                 address=data.patient.address,
#                 patient_id = f"{settings.PATIENTID_PREFIX}{new_user.id:07d}"
#             )
#             db.add(new_patient)
#             db.commit()
#             db.refresh(new_patient)
#         elif data.user.role in [Role.NURSE.value,Role.PHARAMACY.value,Role.ADMIN.value,Role.RECEPTIONIST.value]:
#             new_staff = Staff(
#                 user_id=new_user.id,
#                 full_name=data.staff.full_name,
#                 phone_number=data.staff.phone_number,
#                 address=data.staff.address,
#                 staff_id=f"{settings.STAFF_PREFIX}{new_user.id:07d}"
#             )
#             db.add(new_staff)
#             db.commit()
#             db.refresh(new_staff)
#         elif data.user.role == Role.DOCTOR.value:
#             new_doctor = Doctor(
#                 user_id=new_user.id,
#                 full_name=data.doctor.full_name,
#                 doctor_id=f"{settings.DOCTOR_PREFIX}{new_user.id:07d}",
#                 specialization=data.doctor.specialization
#             )
#             db.add(new_doctor)
#             db.commit()
#             db.refresh(new_doctor)
#         return "User Creation is successful"
#     except Exception as e:
#         print(e)
#         return str(e)

# # Endpoint for user login
# @router.post('/login/')
# async def login_a_user(form_data: OAuth2PasswordRequestForm= Depends()):
#     try:
#         db_user = db.query(User).filter(User.username == form_data.username).first()
#         if db_user is not None:
#             # Verify the user's password
#             is_password_valid = await verify_hashed_password(form_data.password, db_user.password)

#             if not is_password_valid:
#                 raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You have entered a wrong password")
            
#             if is_password_valid:
#                 if db_user.role ==Role.DOCTOR:
#                     profile = db.query(Doctor).filter(Doctor.user_id == db_user.id).first()
#                 elif db_user.role == Role.PATIENT:
#                     profile = db.query(Patient).filter(Patient.user_id == db_user.id).first()
#                 else:
#                     profile = db.query(Staff).filter(Staff.user_id == db_user.id).first()
#                 token = sign_jwt(db_user,profile)
#                 return token
#             else:
#                 raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You have entered a wrong password")
#     except SQLAlchemyError:
#         raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found in the database")


# @router.post("/refresh-token")
# async def refresh_token(request):
#     user_data = decode_refresh_token(request.refresh_token)
#     if not user_data:
#         raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")


# @router.post('/api/login/')
# async def login_a_user(login: Login):
#     try:
#         db_user = db.query(User).filter(User.username == login.username).first()
#         if not db_user:
#             return JSONResponse(content={"error":"Username is not Found with us"}) 
#         if db_user is not None:
#             # Verify the user's password
#             is_password_valid = await verify_hashed_password(login.password, db_user.password)

#             if not is_password_valid:
#                 return JSONResponse(status_code=403, content={"error":"You have entered a wrong password"})
            
#             if is_password_valid:
#                 # Generate a JWT access token for authentication
#                 if db_user.role ==Role.DOCTOR:
#                     profile = db.query(Doctor).filter(Doctor.user_id == db_user.id).first()
#                 elif db_user.role == Role.PATIENT:
#                     profile = db.query(Patient).filter(Patient.user_id == db_user.id).first()
#                 else:
#                     profile = db.query(Staff).filter(Staff.user_id == db_user.id).first()
#                 token = sign_jwt(db_user,profile)
#                 return token
#             else:
#                 return JSONResponse(status_code=403, content={"error":"You have entered a wrong password"})
#         else:
#             return JSONResponse(status_code=403, content={"error":"You have entered a wrong username"})
#     except SQLAlchemyError:
#         return JSONResponse(status_code=404, content={'error':"User not found in the database"})


# @router.get('/api/patients/',response_model=[],status_code=200)
# async def get_patients_details(page: int = Query(1,g=1),per_page: int = Query(30,ge=1),token: str = Depends(oauth2_scheme)):
#     try:
#         user_from_token = await decode_access_token(token)
#         role = Role(user_from_token['role'])
#         username = user_from_token['username']
#         offset = (page - 1) * per_page
#         if role is not None:
#             if role != Role.PATIENT.value:
#                 query = db.query(Patient)
#                 total_count = query.count()
#                 patient_result = query.offset(offset).limit(per_page).all()
#                 result=[]
#                 for user in patient_result:
#                     patient_schema = ResultPatient.from_orm(user)
#                     result.append(get_staff_user(patient_schema))
#                 return JSONResponse(content={'result':patient_result,"total_count":total_count})
#             else:
#                 return JSONResponse(content={"warning":"Patient's cant access the Page"})
#         else:
#             return JSONResponse(content={"error":"Role is not defined to the user"})
#         # result_obj =  get_role_based_model_data(db,role,Patient,offset,per_page)
#     except Exception as e:
#         return JSONResponse(content={'error':str(e)})

# @router.get('/api/staff/',response_model=[],status_code=200)
# async def get_patients_details(page: int = Query(1,g=1),per_page: int = Query(30,ge=1),token: str = Depends(oauth2_scheme)):
#     try:
#         user_from_token = await decode_access_token(token)
#         role = Role(user_from_token['role'])
#         username = user_from_token['username']
#         offset = (page - 1) * per_page
#         if role is not None:
#             if role not in [Role.PATIENT.value,Role.NURSE.value,Role.PHARAMACY.value,Role.RECEPTIONIST.value]:
#                 query = db.query(Staff)
#                 total_count = query.count()
#                 staff_result = query.offset(offset).limit(per_page).all()
#                 result=[]
#                 for user in staff_result:
#                     staff_schema = ResultStaff.from_orm(user)
#                     result.append(get_staff_user(staff_schema))
#                 return JSONResponse(content={'result':result,"total_count":total_count})
#             else:
#                 return JSONResponse(content={"warning":"Staff and Patient's cant access the Page"})
#         else:
#             return JSONResponse(content={"error":"Role is not defined to the user"})
#         # result_obj =  get_role_based_model_data(db,role,Patient,offset,per_page)
#     except Exception as e:
#         return JSONResponse(content={'error':str(e)})

# @router.get('/api/doctor/',response_model=[],status_code=200)
# async def get_patients_details(page: int = Query(1,g=1),per_page: int = Query(30,ge=1),token: str = Depends(oauth2_scheme)):
#     try:
#         user_from_token = await decode_access_token(token)
#         role = Role(user_from_token['role'])
#         username = user_from_token['username']
#         offset = (page - 1) * per_page
#         if role is not None:
#             if role in [Role.ADMIN.value]:
#                 query = db.query(Staff)
#                 total_count = query.count()
#                 doctor_result = query.offset(offset).limit(per_page).all()
#                 return JSONResponse(content={'result':doctor_result,"total_count":total_count})
#             else:
#                 return JSONResponse(content={"warning":"Staff and Patient's and Doctor's can't access the Page"})
#         else:
#             return JSONResponse(content={"error":"Role is not defined to the user"})
#         # result_obj =  get_role_based_model_data(db,role,Patient,offset,per_page)
#     except Exception as e:
#         return JSONResponse(content={'error':str(e)})

# # # Endpoint for retrieving a list of User
# # @router.get('/User/',response_model=List[Dict[str, Any]], status_code=200)
# # async def get_User(
# #     page: int = Query(1, ge=1),
# #     per_page: int = Query(30, ge=1),
# #     token: str = Depends(oauth2_scheme)
# # ):
# #     try:
# #         user_from_token = await get_user_from_token(token)
# #         role = Role(user_from_token['role'])
# #         user_name = user_from_token['username']
# #         offset = (page - 1) * per_page


# #         if role == Role.ADMIN:
# #             query = db.query(User).options(selectinload(User.details))
# #             total_count = query.count()
# #             user_entries = query.offset(offset).limit(per_page).all()

# #         elif role == Role.DOCTOR:
# #             query = db.query(Doctor).filter(User.role.in_([Role.NURSE, Role.PATIENT, Role.RECEPTIONIST])).options(selectinload(User.details))
# #             total_count = query.count()
# #             user_entries = query.offset(offset).limit(per_page).all()

# #         elif role in [Role.NURSE, Role.RECEPTIONIST]:
# #             query = db.query(User).filter(User.role == Role.PATIENT).options(selectinload(User.details))
# #             total_count = query.count()
# #             user_entries = query.offset(offset).limit(per_page).all()

# #         elif role == Role.PATIENT:
# #             query = db.query(User).filter(User.email == user_name).options(selectinload(User.details))
# #             user_entry = query.first()
# #             total_count = 1 if user_entry else 0
# #             user_entries = [user_entry] if user_entry else []

# #         else:
# #             return JSONResponse(status_code=status.HTTP_403_FORBIDDEN, content={"error": "Insufficient privileges"})


# #         result = []
# #         if user_entries:
# #             # result.append([{"total_count":len(user_entries)}])
# #             for user in user_entries:
# #                 user_schema = ResUser.from_orm(user)
# #                 result.append(get_serialize_user(user_schema))
# #             print(result)
# #             return JSONResponse(content={'result':result,"total_count":total_count})
# #         else:
# #             return JSONResponse(status_code=status.HTTP_204_NO_CONTENT, content={"info":"No Data for your result"})
# #     except SQLAlchemyError as e:
# #         return JSONResponse(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, content={"error":str(e)})



# # Endpoint for updating user details
# @router.put('/User/{user_id}/', response_model=ResUpdateUser, status_code=200)
# async def update_user_details(
#     user_id: int,
#     new_entry: NewUser,
#     token: str = Depends(oauth2_scheme)
# ):
#     try:
#         user_from_token = await decode_access_token(token)
#         role = Role(user_from_token['role'])
#         user_email = user_from_token['user_email']

#         user_entry_to_update = db.query(User).filter(User.id == user_id).first()

#         if user_entry_to_update is None:
#             raise HTTPException(status_code=400, detail=f"User with the id {user_id} was not found")

#         if (
#             role == Role.ADMIN
#             or (role == Role.DOCTOR and user_entry_to_update.role in [Role.PATIENT.value, Role.NURSE.value,Role.RECEPTIONIST])
#             or (role == Role.NURSE and user_entry_to_update.role in [Role.PATIENT.value])
#             or (role in [Role.RECEPTIONIST,Role.PATIENT,Role.PHARAMACY] and user_entry_to_update.email == user_email)
#         ):
#             # email existence check in the database
#             is_email_in_db = db.query(User).filter(User.email == new_entry.email).first()
#             if is_email_in_db and is_email_in_db.email == new_entry.email:
#                 # Update the user's details
#                 hashed_password = await hash_password(new_entry.password)
                
#                 user_entry_to_update.fullname = new_entry.fullname
#                 user_entry_to_update.email = new_entry.email
#                 user_entry_to_update.password = hashed_password
#                 user_entry_to_update.date = datetime.now().strftime("%Y-%m-%d")
#                 user_entry_to_update.time = datetime.now().strftime("%H:%M:%S")
#                 user_entry_to_update.role = new_entry.role

#                 db.commit()
#             else:
#                 raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Email already registered by a different user")


#         else:
#             raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient privileges")

#         return user_entry_to_update

#     except SQLAlchemyError:
#         raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)



# # Endpoint for deleting a user
# @router.delete('/User/{user_id}/', response_model=DeletionSuccess, status_code=200)
# async def delete_user_detail(
#     user_id: int,
#     token: str = Depends(oauth2_scheme)
# ):
#     try:
#         user_from_token = await decode_access_token(token)
#         role = Role(user_from_token['role'])
#         user_email = user_from_token['user_email']

#         user_entry_to_delete = db.query(User).filter(User.id == user_id).first()

#         if user_entry_to_delete is None:
#             raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"User with the id {user_id} was not found")

#         if (
#             role == Role.ADMIN
#             or (role == Role.DOCTOR and user_entry_to_delete.role in [Role.PATIENT.value, Role.NURSE.value,Role.RECEPTIONIST])
#             or (role in [Role.RECEPTIONIST,Role.PATIENT,Role.PHARAMACY,Role.NURSE] and user_entry_to_delete.email == user_email)
#         ):
#             # Delete the user from the database
#             db.delete(user_entry_to_delete)
#             db.commit()

#         else:
#             raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient privileges")

#         return DeletionSuccess()

#     except SQLAlchemyError:
#         raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="User deletion was not successful")

# Export the router
user_routes = router
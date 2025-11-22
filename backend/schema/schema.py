from pydantic import BaseModel, ConfigDict
from typing import List, Optional
from enum import Enum
from dataclasses import dataclass
from datetime import datetime
import uuid

class LoginRequest(BaseModel):
    username: str
    password: str

class RoleCreate(BaseModel):
    name: str

class RoleRead(BaseModel):
    id: uuid.UUID
    name: str

    model_config = ConfigDict(from_attributes=True)

class PermissionCreate(BaseModel):
    page: str
    action: str

class PermissionUpdate(BaseModel): 
    page: Optional[str] = None
    action: Optional[str] = None

class PermissionRead(BaseModel):
    id: uuid.UUID
    page: str
    action: str

    model_config = ConfigDict(from_attributes=True)


class UserPermissionRead(BaseModel):
    page: str
    action: str

    model_config = ConfigDict(from_attributes=True)


class UserRoleRead(BaseModel):
    name: str
    permissions: Optional[List[UserPermissionRead]]

    model_config = ConfigDict(from_attributes=True)

class GetUserRead(BaseModel):
    id: uuid.UUID
    username: str
    is_active: bool
    roles: Optional[List[UserRoleRead]]
    permissions: Optional[List[UserPermissionRead]]

    model_config = ConfigDict(from_attributes=True)


class RolePermissionCreate(BaseModel):
    role_id: uuid.UUID
    permission_id: uuid.UUID

class RolePermissionUpdate(BaseModel):
    role_id: Optional[uuid.UUID] = None
    permission_id: Optional[uuid.UUID] = None

class RolePermissionRead(BaseModel):
    id: uuid.UUID
    role_id: uuid.UUID
    permission_id: uuid.UUID

    model_config = ConfigDict(from_attributes=True)

class UserCreate(BaseModel):
    username: str
    password: str
    role: str

class UserRead(BaseModel):
    id: uuid.UUID
    username: str
    is_active: bool
    created_at: datetime
    roles: Optional[list[RoleRead]] = None
    permissions: Optional[list[PermissionRead]] = None
    profile_type:Optional[str]=None
    profile_id:Optional[uuid.UUID]=None

class AllUsers(BaseModel):
    id:uuid.UUID
    username: str
    

    model_config = ConfigDict(from_attributes=True)

class UserUpdate(BaseModel):
    username: Optional[str] = None
    password: Optional[str] = None
    role: Optional[str] = None
    is_active: Optional[bool] = None
    model_config = ConfigDict(from_attributes=True)

class UserRoleCreate(BaseModel):
    user_id: uuid.UUID
    role_id: uuid.UUID

class UserRoleRead(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    role_id: uuid.UUID

    model_config = ConfigDict(from_attributes=True)

class UserRoleUpdate(BaseModel):
    user_id: Optional[uuid.UUID]
    role_id: Optional[uuid.UUID]

    model_config = ConfigDict(from_attributes=True)

class DepartmentCreate(BaseModel):
    name: str

class DepartmentRead(BaseModel):
    id: uuid.UUID
    name: str

    model_config = ConfigDict(from_attributes=True)

class DepartmentUpdate(BaseModel):
    name: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)

# class Role(str,Enum):
#     PATIENT = "patient"
#     ADMIN = "admin"
#     DOCTOR = "doctor"
#     NURSE = "nurse"
#     RECEPTIONIST = "receptionist"
#     PHARAMACY = "pharamacy"

# class Status(str,Enum):
#     ACTIVE = 'active'
#     INACTIVE = 'inactive'

# class BloodGroup(str,Enum):
#     A_POSITIVE=  'A+'
#     A_NEGATIVE=  'A-'
#     B_POSITIVE=  'B+'
#     B_NEGATIVE=  'B-'
#     AB_POSITIVE= 'AB+'
#     AB_NEGATIVE= 'AB-'
#     O_NEGATIVE=  'O-'
#     O_POSITIVE=  'O+'

# @dataclass
# class SignUser:
#     username: str
#     email: str
#     role: Role
#     blood_group:str
#     patient_id:str


# class UserDetailCreate(BaseModel):
#     phone_number:str
#     full_name:str
#     dob:datetime
#     address:str
#     blood_group:str

# class NewUser(BaseModel):
#     username: str
#     password: str
#     role:Role

#     class Config:
#         from_attributes = True

# class DoctorCreate(BaseModel):
#     full_name: str
#     specialization: str

# class PatientCreate(BaseModel):
#     full_name: str
#     date_of_birth: datetime
#     blood_group: Optional[BloodGroup]
#     gender: str
#     phone_number: str
#     address: str

# class StaffCreate(BaseModel):
#     full_name: str
#     address: Optional[str]
#     phone_number: Optional[str]

# class SignupRequest(BaseModel):
#     user: NewUser
#     doctor: Optional[DoctorCreate]
#     patient: Optional[PatientCreate]
#     staff: Optional[StaffCreate]

        
# class UserDetailRead(BaseModel):
#     patient_id:Optional[str]
#     phone_number:Optional[str]
#     full_name:Optional[str]
#     dob:Optional[datetime]
#     address:Optional[str]
#     blood_group:Optional[str]

#     class Config:
#         from_attributes=True

# class ResUser(BaseModel):
#     id: int
#     username: str
#     # password: str dont return password as a security practice
#     role: Role
#     is_active:str
 
#     class Config:
#         from_attributes = True

# class ResultStaff(BaseModel):
#     id:int
#     staff_id:str
#     status:str
#     address:str
#     full_name:str
#     phone_number:str
#     date_of_exit:Optional[datetime]

#     class Config:
#         from_attributes=True

# class ResultPatient(BaseModel):
#     id:int
#     patient_id:str
#     status:str
#     address:str
#     full_name:str
#     gender:str
#     blood_group:str
#     phone_number:str
#     date_of_birth:Optional[datetime]

#     class Config:
#         from_attributes=True

# class ResUpdateUser(BaseModel):
#     id: int
#     fullname: str
#     email: str
#     password: str
#     role: Role
#     date: str
#     time: str
 

#     class Config:
#         from_attributes = True


# class Login(BaseModel):
#     username: str
#     password: str

#     class Config:
#         from_attributes = True

# class NewEntry(BaseModel):
#     text: str
#     number_of_calories: Optional[int]

#     class Config:
#         from_attributes = True

# class ResEntry(BaseModel):
#     id: int
#     date:str
#     number_of_calories: str
#     text: str
#     time:str
#     is_under_calories: bool
#     user:str

#     class Config:
#         from_attributes = True


# class DeletionSuccess(BaseModel):
#     status: str = "Success"
#     message: str = "User deleted successfully."
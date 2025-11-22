import uuid
import json
from datetime import datetime, timezone
from contextvars import ContextVar

from sqlalchemy import (
    Column, String, Integer, Float, Boolean, Text, ForeignKey,
    DateTime, Enum, Time, event
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship, declarative_base, Session

# Your enums (keep as-is in your project)
# Expecting: AppointmentStatusEnum, BillingStatusEnum, AuditActionEnum, etc.
from models.enums import *

Base = declarative_base()

# ======================================
# Context: current user (set in middleware)
# ======================================
current_user_id: ContextVar[uuid.UUID | None] = ContextVar("current_user_id", default=None)

# ======================================
# Base mixins
# ======================================
class BaseMixin:
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    updated_at = Column(DateTime, onupdate=lambda: datetime.now(timezone.utc))
    updated_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    deleted_at = Column(DateTime, nullable=True)
    deleted_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    is_deleted = Column(Boolean, default=False, nullable=False)

# ======================================
# RBAC: Users, Roles, Permissions
# ======================================
class User(Base, BaseMixin):
    __tablename__ = "users"

    username = Column(String, unique=True, nullable=False)
    password_hash = Column(String, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)

    roles = relationship("UserRole", back_populates="user", cascade="all, delete-orphan",
                         foreign_keys="UserRole.user_id")
    notifications = relationship("Notification", back_populates="user", cascade="all, delete-orphan",
                                 foreign_keys="Notification.user_id")
    activities = relationship("UserActivity", back_populates="user", cascade="all, delete-orphan",
                              foreign_keys="UserActivity.user_id")
    doctor_profile = relationship("Doctor", back_populates="user", uselist=False, cascade="all, delete-orphan",
                                  foreign_keys="Doctor.user_id")
    staff_profile = relationship("Staff", back_populates="user", uselist=False, cascade="all, delete-orphan",
                                 foreign_keys="Staff.user_id")
    patient_profile = relationship("Patient", back_populates="user", uselist=False, cascade="all, delete-orphan",
                                   foreign_keys="Patient.user_id")
    support_tickets = relationship("SupportTicket", back_populates="user", cascade="all, delete-orphan",
                                   foreign_keys="SupportTicket.created_by_user_id")

    @property
    def role_objects(self):
        return [ur.role for ur in self.roles]

    @property
    def permissions_object(self):
        perms = []
        for ur in self.roles:
            for rp in ur.role.permissions:
                perms.append(rp.permission)
        return perms
    

class Role(Base, BaseMixin):
    __tablename__ = "roles"

    name = Column(String, unique=True, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)

    permissions = relationship("RolePermission", back_populates="role", cascade="all, delete-orphan",
                               foreign_keys="RolePermission.role_id")
    users = relationship("UserRole", back_populates="role", cascade="all, delete-orphan",
                         foreign_keys="UserRole.role_id")


class Permission(Base, BaseMixin):
    __tablename__ = "permissions"

    page = Column(String, nullable=False)
    action = Column(String, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)

    roles = relationship("RolePermission", back_populates="permission", cascade="all, delete-orphan",
                         foreign_keys="RolePermission.permission_id")


class UserRole(Base, BaseMixin):
    __tablename__ = "user_roles"

    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"))
    role_id = Column(UUID(as_uuid=True), ForeignKey("roles.id", ondelete="CASCADE"))

    user = relationship("User", back_populates="roles", foreign_keys=[user_id])
    role = relationship("Role", back_populates="users", foreign_keys=[role_id])


class RolePermission(Base, BaseMixin):
    __tablename__ = "role_permissions"

    role_id = Column(UUID(as_uuid=True), ForeignKey("roles.id", ondelete="CASCADE"))
    permission_id = Column(UUID(as_uuid=True), ForeignKey("permissions.id", ondelete="CASCADE"))

    role = relationship("Role", back_populates="permissions", foreign_keys=[role_id])
    permission = relationship("Permission", back_populates="roles", foreign_keys=[permission_id])

# ======================================
# Departments / Staff / Doctors / Schedules
# ======================================
class Department(Base, BaseMixin):
    __tablename__ = "departments"

    name = Column(String, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)

    doctors = relationship("Doctor", back_populates="department")
    staff_members = relationship("Staff", back_populates="department")


class Doctor(Base, BaseMixin):
    __tablename__ = "doctors"

    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    name = Column(String, nullable=False)
    specialization = Column(String)
    department_id = Column(UUID(as_uuid=True), ForeignKey("departments.id", ondelete="SET NULL"), nullable=True)
    phone = Column(String)
    email = Column(String)
    doctor_code = Column(String, unique=True)
    is_active = Column(Boolean, default=True, nullable=False)

    user = relationship("User", back_populates="doctor_profile", foreign_keys=[user_id])
    department = relationship("Department", back_populates="doctors")
    appointments = relationship("Appointment", back_populates="doctor")
    medical_records = relationship("MedicalRecord", back_populates="doctor")
    lab_records = relationship("LabRecord", back_populates="doctor")



class DoctorSchedule(Base, BaseMixin):
    __tablename__ = "doctor_schedules"

    doctor_id = Column(UUID(as_uuid=True), ForeignKey("doctors.id", ondelete="CASCADE"))
    day_of_week = Column(String, nullable=False)   # e.g. "Mon" or "1".."7"
    start_time = Column(Time)
    end_time = Column(Time)
    break_start = Column(Time)
    break_end = Column(Time)
    interval_minutes = Column(Integer, default=15)

# ======================================
# Staff
# ======================================
class Staff(Base, BaseMixin):
    __tablename__ = "staff"

    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    name = Column(String)
    designation = Column(String)
    department_id = Column(UUID(as_uuid=True), ForeignKey("departments.id", ondelete="SET NULL"), nullable=True)
    phone = Column(String)
    email = Column(String)
    shift = Column(String)
    staff_code = Column(String, unique=True)
    is_active = Column(Boolean, default=True, nullable=False)
    joined_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    user = relationship("User", back_populates="staff_profile", foreign_keys=[user_id])
    department = relationship("Department", back_populates="staff_members")


# ======================================
# Patients
# ======================================
class Patient(Base, BaseMixin):
    __tablename__ = "patients"

    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=True)
    name = Column(String, nullable=False)
    blood_group = Column(String)
    gender = Column(String)
    phone = Column(String)
    address = Column(String)
    emergency_contact = Column(String)
    patient_code = Column(String, unique=True)
    is_active = Column(Boolean, default=True, nullable=False)

    user = relationship("User", back_populates="patient_profile", foreign_keys=[user_id])
    appointments = relationship("Appointment", back_populates="patient")
    medical_records = relationship("MedicalRecord", back_populates="patient")
    lab_records = relationship("LabRecord", back_populates="patient")
    billings = relationship("Billing", back_populates="patient")
    insurance = relationship("Insurance", back_populates="patient", uselist=False)

# ======================================
# Appointments / Vitals
# ======================================
class Appointment(Base, BaseMixin):
    __tablename__ = "appointments"

    patient_id = Column(UUID(as_uuid=True), ForeignKey("patients.id", ondelete="CASCADE"))
    doctor_id = Column(UUID(as_uuid=True), ForeignKey("doctors.id", ondelete="SET NULL"), nullable=True)
    scheduled_at = Column(DateTime)
    appointment_number = Column(String, unique=True, index=True)
    reason = Column(String)
    status = Column(Enum(AppointmentStatusEnum), default=AppointmentStatusEnum.scheduled)

    patient = relationship("Patient", back_populates="appointments")
    doctor = relationship("Doctor", back_populates="appointments")
    vitals = relationship("Vital", back_populates="appointment", cascade="all, delete-orphan")
    medical_records = relationship("MedicalRecord", back_populates="appointment")
    billings = relationship("Billing", back_populates="appointment")
    lab_records = relationship("LabRecord", back_populates="appointment")
    feedback = relationship("Feedback", back_populates="appointment", uselist=False)


class Vital(Base, BaseMixin):
    __tablename__ = "vitals"

    appointment_id = Column(UUID(as_uuid=True), ForeignKey("appointments.id", ondelete="CASCADE"))
    blood_pressure = Column(String)
    temperature = Column(Float)
    heart_rate = Column(Integer)
    oxygen_saturation = Column(Integer)
    weight = Column(Float)
    height = Column(Float)

    appointment = relationship("Appointment", back_populates="vitals")

# ======================================
# Medical records / Prescriptions
# ======================================
class MedicalRecord(Base, BaseMixin):
    __tablename__ = "medical_records"

    patient_id = Column(UUID(as_uuid=True), ForeignKey("patients.id", ondelete="CASCADE"))
    doctor_id = Column(UUID(as_uuid=True), ForeignKey("doctors.id", ondelete="SET NULL"), nullable=True)
    appointment_id = Column(UUID(as_uuid=True), ForeignKey("appointments.id", ondelete="SET NULL"), nullable=True)

    diagnosis = Column(Text)
    treatment = Column(Text)
    notes = Column(Text)

    patient = relationship("Patient", back_populates="medical_records")
    doctor = relationship("Doctor", back_populates="medical_records")
    appointment = relationship("Appointment", back_populates="medical_records")
    prescriptions = relationship("Prescription", back_populates="medical_record", cascade="all, delete-orphan")


class Prescription(Base, BaseMixin):
    __tablename__ = "prescriptions"

    medical_record_id = Column(UUID(as_uuid=True), ForeignKey("medical_records.id", ondelete="CASCADE"))
    prescription_details = Column(Text)
    issued_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    medical_record = relationship("MedicalRecord", back_populates="prescriptions")

# ======================================
# Lab records
# ======================================
class LabRecord(Base, BaseMixin):
    __tablename__ = "lab_records"

    patient_id = Column(UUID(as_uuid=True), ForeignKey("patients.id", ondelete="CASCADE"))
    doctor_id = Column(UUID(as_uuid=True), ForeignKey("doctors.id", ondelete="SET NULL"), nullable=True)
    appointment_id = Column(UUID(as_uuid=True), ForeignKey("appointments.id", ondelete="SET NULL"), nullable=True)

    test_type = Column(String)
    result = Column(Text)
    report_url = Column(String)
    collected_at = Column(DateTime)

    patient = relationship("Patient", back_populates="lab_records")
    doctor = relationship("Doctor", back_populates="lab_records")
    appointment = relationship("Appointment", back_populates="lab_records")

# ======================================
# Billing / Feedback / Insurance
# ======================================
class Billing(Base, BaseMixin):
    __tablename__ = "billing"

    patient_id = Column(UUID(as_uuid=True), ForeignKey("patients.id", ondelete="CASCADE"))
    appointment_id = Column(UUID(as_uuid=True), ForeignKey("appointments.id", ondelete="SET NULL"), nullable=True)
    total_amount = Column(Float)
    paid_amount = Column(Float)
    status = Column(Enum(BillingStatusEnum), default=BillingStatusEnum.pending)

    patient = relationship("Patient", back_populates="billings")
    appointment = relationship("Appointment", back_populates="billings")


class Feedback(Base, BaseMixin):
    __tablename__ = "feedbacks"

    appointment_id = Column(UUID(as_uuid=True), ForeignKey("appointments.id", ondelete="CASCADE"))
    rating = Column(Integer)
    comments = Column(Text)

    appointment = relationship("Appointment", back_populates="feedback")


class Insurance(Base, BaseMixin):
    __tablename__ = "insurances"

    patient_id = Column(UUID(as_uuid=True), ForeignKey("patients.id", ondelete="CASCADE"))
    provider = Column(String)
    policy_number = Column(String)
    coverage_details = Column(Text)
    valid_until = Column(DateTime)

    patient = relationship("Patient", back_populates="insurance")

# ======================================
# Rooms / Beds / Inventory
# ======================================
class Room(Base, BaseMixin):
    __tablename__ = "rooms"

    number = Column(String, unique=True, nullable=False)
    type = Column(String)
    is_available = Column(Boolean, default=True, nullable=False)

    beds = relationship("Bed", back_populates="room", cascade="all, delete-orphan")


class Bed(Base, BaseMixin):
    __tablename__ = "beds"

    room_id = Column(UUID(as_uuid=True), ForeignKey("rooms.id", ondelete="CASCADE"))
    bed_number = Column(String)
    is_occupied = Column(Boolean, default=False, nullable=False)

    room = relationship("Room", back_populates="beds")


class InventoryItem(Base, BaseMixin):
    __tablename__ = "inventory_items"

    name = Column(String, nullable=False)
    category = Column(String)
    quantity = Column(Integer, default=0)
    threshold = Column(Integer, default=10)
    unit = Column(String)
    last_updated = Column(DateTime, default=lambda: datetime.now(timezone.utc))

# ======================================
# System: Notifications / Activity / Support
# ======================================
class Notification(Base, BaseMixin):
    __tablename__ = "notifications"

    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"))
    message = Column(Text)
    is_read = Column(Boolean, default=False, nullable=False)

    user = relationship("User", back_populates="notifications",  foreign_keys=[user_id])


class UserActivity(Base, BaseMixin):
    __tablename__ = "user_activity_logs"

    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"))
    action = Column(String)
    description = Column(Text)
    timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    user = relationship("User", back_populates="activities",  foreign_keys=[user_id])


class SupportTicket(Base, BaseMixin):
    __tablename__ = "support_tickets"

    created_by_user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    subject = Column(String)
    message = Column(Text)
    status = Column(String, default="Open")

    user = relationship("User", back_populates="support_tickets",  foreign_keys=[created_by_user_id])

# ======================================
# Audit Log
# ======================================
class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    table_name = Column(String, nullable=False)
    record_id = Column(String, nullable=False)  # UUID or PK as string
    action = Column(Enum(AuditActionEnum), nullable=False)
    old_data = Column(Text, nullable=True)
    new_data = Column(Text, nullable=True)
    performed_by = Column(String, nullable=True)  # user id
    timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

# ======================================
# Audit helpers & listeners
# ======================================
def _serialize_value(value):
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    return value

def _serialize_instance(instance):
    d = {}
    for col in instance.__table__.columns:
        d[col.name] = _serialize_value(getattr(instance, col.name))
    return d

@event.listens_for(Session, "before_flush")
def soft_delete_and_stamp_users(session: Session, flush_context, instances):
    """
    - Auto stamp created_by / updated_by
    - Convert delete() into soft delete and log 'delete'
    """
    now = datetime.now(timezone.utc)
    uid = current_user_id.get()

    # new objects -> set created_by/created_at (created_at already defaults)
    for obj in list(session.new):
        if hasattr(obj, "created_by") and uid:
            obj.created_by = uid

    # dirty objects -> set updated_by/updated_at (updated_at already onupdate)
    for obj in list(session.dirty):
        if session.is_modified(obj, include_collections=False):
            if hasattr(obj, "updated_by") and uid:
                obj.updated_by = uid

    # intercepted deletes -> soft delete + audit
    for obj in list(session.deleted):
        if hasattr(obj, "is_deleted") and not getattr(obj, "is_deleted"):
            # take a snapshot before changing flags
            old_snapshot = _serialize_instance(obj)

            obj.is_deleted = True
            obj.deleted_at = now
            if hasattr(obj, "deleted_by") and uid:
                obj.deleted_by = uid

            session.add(obj)  # cancel hard delete

            # log audit for soft delete
            session.add(AuditLog(
                table_name=obj.__tablename__,
                record_id=str(getattr(obj, "id", None)),
                action=AuditActionEnum.delete,
                old_data=json.dumps(old_snapshot),
                new_data=None,
                performed_by=str(uid) if uid else None,
                timestamp=now
            ))

@event.listens_for(Session, "after_flush")
def log_inserts_and_updates(session: Session, flush_context):
    """
    Log inserts (new_data) and updates (diff old->new) for all Base models.
    """
    now = datetime.now(timezone.utc)
    uid = current_user_id.get()

    for obj in session.new:
        if isinstance(obj, AuditLog):
            continue
        if hasattr(obj, "__tablename__"):
            session.add(AuditLog(
                table_name=obj.__tablename__,
                record_id=str(getattr(obj, "id", None)),
                action=AuditActionEnum.insert,
                old_data=None,
                new_data=json.dumps(_serialize_instance(obj)),
                performed_by=str(uid) if uid else None,
                timestamp=now
            ))

    for obj in session.dirty:
        if isinstance(obj, AuditLog) or obj in session.new:
            continue
        if hasattr(obj, "__tablename__") and session.is_modified(obj, include_collections=False):
            # compute field-level diffs
            old_data = {}
            new_data = {}
            state = obj.__class__.__table__.columns
            for col in state:
                hist = getattr(obj, col.name).history
                if hist.has_changes():
                    old_val = hist.deleted[0] if hist.deleted else None
                    new_val = hist.added[0] if hist.added else None
                    old_data[col.name] = _serialize_value(old_val)
                    new_data[col.name] = _serialize_value(new_val)

            if old_data or new_data:
                session.add(AuditLog(
                    table_name=obj.__tablename__,
                    record_id=str(getattr(obj, "id", None)),
                    action=AuditActionEnum.update,
                    old_data=json.dumps(old_data),
                    new_data=json.dumps(new_data),
                    performed_by=str(uid) if uid else None,
                    timestamp=now
                ))
# Note: You may want to add error handling/logging in production scenarios.
import uuid
import json
from datetime import datetime, timezone, time, date
from decimal import Decimal 
from contextvars import ContextVar
from typing import Optional

from sqlalchemy import (
    Boolean, CheckConstraint, Column, Date, DateTime,
    Enum, Float, ForeignKey, Integer, Numeric,
    String, Text, Time, UniqueConstraint,
    event, func, inspect, Index, Sequence
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import (
    DeclarativeBase, Mapped, MappedColumn,
    declared_attr, mapped_column, relationship, Session,
)

from models.enums import (
    ActionEnum, AuditActionEnum, AppointmentStatusEnum, AppointmentTypeEnum,
    AdmissionStatusEnum, BillingStatusEnum, BedStatusEnum, BloodGroupEnum,
    GenderEnum, HospitalTypeEnum, InvoiceItemCategoryEnum,
    LabTestTypeEnum, MedicineFormEnum, NotificationTypeEnum,
    PaymentMethodEnum, RoomTypeEnum, ShiftEnum,
    SupportTicketPriorityEnum, SupportTicketStatusEnum,
    TeleSessionStatusEnum,
)

import enum


# ─────────────────────────────────────────────────────────────────────────────
# Declarative base
# ─────────────────────────────────────────────────────────────────────────────

class Base(DeclarativeBase):
    pass


# ─────────────────────────────────────────────────────────────────────────────
# Context vars — set per-request in middleware
# ─────────────────────────────────────────────────────────────────────────────

current_user_id:     ContextVar[uuid.UUID | None] = ContextVar("current_user_id",     default=None)
current_hospital_id: ContextVar[uuid.UUID | None] = ContextVar("current_hospital_id", default=None)


# ─────────────────────────────────────────────────────────────────────────────
# Sequences
# ─────────────────────────────────────────────────────────────────────────────

patient_seq = Sequence("patient_code_seq", start=1, increment=1, metadata=Base.metadata)
doctor_seq  = Sequence("doctor_code_seq",  start=1, increment=1, metadata=Base.metadata)
staff_seq   = Sequence("staff_code_seq",   start=1, increment=1, metadata=Base.metadata)
appt_seq    = Sequence("appointment_seq",  start=1, increment=1, metadata=Base.metadata)


# ─────────────────────────────────────────────────────────────────────────────
# BaseMixin — shared columns on every table
# ─────────────────────────────────────────────────────────────────────────────

class BaseMixin:
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
    deleted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    is_deleted: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", nullable=False
    )

    @declared_attr
    def created_by(cls) -> Mapped[Optional[uuid.UUID]]:
        return mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    @declared_attr
    def updated_by(cls) -> Mapped[Optional[uuid.UUID]]:
        return mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    @declared_attr
    def deleted_by(cls) -> Mapped[Optional[uuid.UUID]]:
        return mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    @declared_attr.directive
    def creator(cls):
        return relationship("User", primaryjoin=f"foreign({cls.__name__}.created_by) == User.id",
                            lazy="selectin", viewonly=True, overlaps="updater,deleter,creator")

    @declared_attr.directive
    def updater(cls):
        return relationship("User", primaryjoin=f"foreign({cls.__name__}.updated_by) == User.id",
                            lazy="selectin", viewonly=True, overlaps="creator,deleter,updater")

    @declared_attr.directive
    def deleter(cls):
        return relationship("User", primaryjoin=f"foreign({cls.__name__}.deleted_by) == User.id",
                            lazy="selectin", viewonly=True, overlaps="creator,updater,deleter")


# ─────────────────────────────────────────────────────────────────────────────
# TenantMixin — adds hospital_id to every clinical table
# ─────────────────────────────────────────────────────────────────────────────

class TenantMixin:
    """
    Mix into every clinical model.
    Automatically stamped from current_hospital_id context var in before_flush.
    Never trust hospital_id from the client — always from the JWT via middleware.
    """
    @declared_attr
    def hospital_id(cls) -> Mapped[uuid.UUID]:
        return mapped_column(
            UUID(as_uuid=True),
            ForeignKey("hospitals.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        )


# ─────────────────────────────────────────────────────────────────────────────
# ── TENANCY ──────────────────────────────────────────────────────────────────
# ─────────────────────────────────────────────────────────────────────────────

class Organization(Base, BaseMixin):
    """Root entity — owns one or more Hospital branches."""
    __tablename__ = "organizations"

    name       = Column(String(300), nullable=False, unique=True)
    address    = Column(Text,        nullable=True)
    phone      = Column(String(20),  nullable=True)
    email      = Column(String(255), nullable=True)
    website    = Column(String(500), nullable=True)
    logo_url   = Column(String(500), nullable=True)
    is_active  = Column(Boolean, default=True, server_default="true", nullable=False)

    hospitals = relationship("Hospital", back_populates="organization", cascade="all, delete-orphan")


class Hospital(Base, BaseMixin):
    """A physical branch / location owned by an Organization."""
    __tablename__ = "hospitals"

    organization_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    name            = Column(String(300), nullable=False)
    type            = Column(Enum(HospitalTypeEnum), default=HospitalTypeEnum.general, nullable=True)
    address         = Column(Text,        nullable=True)
    city            = Column(String(100), nullable=True)
    state           = Column(String(100), nullable=True)
    country         = Column(String(100), nullable=True, default="India")
    phone           = Column(String(20),  nullable=True)
    email           = Column(String(255), nullable=True)
    license_number  = Column(String(100), nullable=True, unique=True)
    is_active       = Column(Boolean, default=True, server_default="true", nullable=False)

    organization  = relationship("Organization", back_populates="hospitals")
    departments   = relationship("Department",   back_populates="hospital",  cascade="all, delete-orphan")
    user_hospitals= relationship("UserHospital", back_populates="hospital",  cascade="all, delete-orphan")


class UserHospital(Base, BaseMixin):
    """
    Links a User to a Hospital with a specific role in that branch.
    A doctor may work at multiple branches with the same or different roles.
    """
    __tablename__ = "user_hospitals"
    __table_args__ = (
        UniqueConstraint("user_id", "hospital_id", name="uq_user_hospital"),
    )

    user_id     = Column(UUID(as_uuid=True), ForeignKey("users.id",    ondelete="CASCADE"), nullable=False)
    hospital_id = Column(UUID(as_uuid=True), ForeignKey("hospitals.id",ondelete="CASCADE"), nullable=False)
    role_id     = Column(UUID(as_uuid=True), ForeignKey("roles.id",    ondelete="SET NULL"), nullable=True)
    is_active   = Column(Boolean, default=True, server_default="true", nullable=False)

    user     = relationship("User",     back_populates="hospitals",      foreign_keys=[user_id])
    hospital = relationship("Hospital", back_populates="user_hospitals", foreign_keys=[hospital_id])
    role     = relationship("Role",     foreign_keys=[role_id])


# ─────────────────────────────────────────────────────────────────────────────
# ── RBAC ─────────────────────────────────────────────────────────────────────
# ─────────────────────────────────────────────────────────────────────────────

class User(Base, BaseMixin):
    __tablename__ = "users"

    username      = Column(String(100), unique=True, nullable=False, index=True)
    email         = Column(String(255), unique=True, nullable=True,  index=True)
    password_hash = Column(String,      nullable=False)
    full_name     = Column(String(200), nullable=True)
    is_active     = Column(Boolean, default=True, server_default="true", nullable=False)
    last_login_at = Column(DateTime(timezone=True), nullable=True)

    roles           = relationship("UserRole",     back_populates="user", cascade="all, delete-orphan", foreign_keys="UserRole.user_id")
    hospitals       = relationship("UserHospital", back_populates="user", cascade="all, delete-orphan", foreign_keys="UserHospital.user_id")
    notifications   = relationship("Notification", back_populates="user", cascade="all, delete-orphan", foreign_keys="Notification.user_id")
    activities      = relationship("UserActivity", back_populates="user", cascade="all, delete-orphan", foreign_keys="UserActivity.user_id")
    doctor_profile  = relationship("Doctor",  back_populates="user", uselist=False, cascade="all, delete-orphan", foreign_keys="Doctor.user_id")
    staff_profile   = relationship("Staff",   back_populates="user", uselist=False, cascade="all, delete-orphan", foreign_keys="Staff.user_id")
    patient_profile = relationship("Patient", back_populates="user", uselist=False, cascade="all, delete-orphan", foreign_keys="Patient.user_id")
    support_tickets = relationship("SupportTicket", back_populates="user", cascade="all, delete-orphan", foreign_keys="SupportTicket.created_by_user_id")

    @property
    def role_objects(self):
        return {
            "roles":      [ur.role for ur in self.roles],
            "roles_list": [ur.role.name for ur in self.roles],
        }

    @property
    def permissions_object(self):
        perms, perm_list = [], []
        seen = set()
        for ur in self.roles:
            if not ur.role.is_active:          # skip deactivated roles
                continue
            for rp in ur.role.permissions:
                if not rp.permission.is_active: # skip deactivated permissions
                    continue
                key = f"{rp.permission.page}:{rp.permission.action.value}"
                if key not in seen:
                    seen.add(key)
                    perms.append(rp.permission)
                    perm_list.append(key)
        return {"perms": perms, "perm_list": perm_list}


class Role(Base, BaseMixin):
    __tablename__ = "roles"

    name        = Column(String(100), unique=True, nullable=False)
    description = Column(String(500), nullable=True)
    is_active   = Column(Boolean, default=True, server_default="true", nullable=False)

    permissions = relationship("RolePermission", back_populates="role", cascade="all, delete-orphan", foreign_keys="RolePermission.role_id")
    users       = relationship("UserRole",       back_populates="role", cascade="all, delete-orphan", foreign_keys="UserRole.role_id")


class Permission(Base, BaseMixin):
    __tablename__ = "permissions"
    __table_args__ = (
        UniqueConstraint("page", "action", name="uq_permission_page_action"),
    )

    page        = Column(String(100),      nullable=False)
    action      = Column(Enum(ActionEnum), nullable=False)
    description = Column(String(500),      nullable=True)
    is_active   = Column(Boolean, default=True, server_default="true", nullable=False)

    roles = relationship("RolePermission", back_populates="permission", cascade="all, delete-orphan", foreign_keys="RolePermission.permission_id")


class UserRole(Base, BaseMixin):
    __tablename__ = "user_roles"
    __table_args__ = (UniqueConstraint("user_id", "role_id", name="uq_user_role"),)

    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    role_id = Column(UUID(as_uuid=True), ForeignKey("roles.id", ondelete="CASCADE"), nullable=False)

    user = relationship("User", back_populates="roles", foreign_keys=[user_id])
    role = relationship("Role", back_populates="users", foreign_keys=[role_id])


class RolePermission(Base, BaseMixin):
    __tablename__ = "role_permissions"
    __table_args__ = (UniqueConstraint("role_id", "permission_id", name="uq_role_permission"),)

    role_id       = Column(UUID(as_uuid=True), ForeignKey("roles.id",       ondelete="CASCADE"), nullable=False)
    permission_id = Column(UUID(as_uuid=True), ForeignKey("permissions.id", ondelete="CASCADE"), nullable=False)

    role       = relationship("Role",       back_populates="permissions", foreign_keys=[role_id])
    permission = relationship("Permission", back_populates="roles",       foreign_keys=[permission_id])


# ─────────────────────────────────────────────────────────────────────────────
# ── CLINICAL ENTITIES ────────────────────────────────────────────────────────
# ─────────────────────────────────────────────────────────────────────────────

class Department(Base, BaseMixin, TenantMixin):
    __tablename__ = "departments"
    __table_args__ = (
        UniqueConstraint("hospital_id", "name", name="uq_department_hospital_name"),
    )

    name           = Column(String(200), nullable=False)
    description    = Column(Text,        nullable=True)
    head_doctor_id = Column(UUID(as_uuid=True), ForeignKey("doctors.id", ondelete="SET NULL", use_alter=True, name="fk_department_head_doctor_id"), nullable=True)
    is_active      = Column(Boolean, default=True, server_default="true", nullable=False)

    hospital =      relationship("Hospital", back_populates="departments", foreign_keys="[Department.hospital_id]")
    doctors       = relationship("Doctor",      back_populates="department",  foreign_keys="Doctor.department_id")
    staff_members = relationship("Staff",       back_populates="department")


class Doctor(Base, BaseMixin, TenantMixin):
    __tablename__ = "doctors"
    __table_args__ = (
        UniqueConstraint("hospital_id", "doctor_code", name="uq_doctor_hospital_code"),
    )

    user_id          = Column(UUID(as_uuid=True), ForeignKey("users.id",       ondelete="SET NULL"), nullable=True)
    department_id    = Column(UUID(as_uuid=True), ForeignKey("departments.id", ondelete="SET NULL", use_alter=True, name="fk_doctor_department_id"), nullable=True)
    name             = Column(String(200),    nullable=False)
    specialization   = Column(String(200),    nullable=True)
    qualification    = Column(String(300),    nullable=True)
    doctor_code      = Column(String(20),     nullable=True, index=True)
    phone            = Column(String(20),     nullable=True)
    email            = Column(String(255),    nullable=True, index=True)
    consultation_fee = Column(Numeric(10, 2), nullable=True)
    is_active        = Column(Boolean, default=True, server_default="true", nullable=False)

    user            = relationship("User",           back_populates="doctor_profile",   foreign_keys=[user_id])
    department      = relationship("Department",     back_populates="doctors",           foreign_keys=[department_id])
    schedules       = relationship("DoctorSchedule", back_populates="doctor",            cascade="all, delete-orphan")
    appointments    = relationship("Appointment",    back_populates="doctor")
    medical_records = relationship("MedicalRecord",  back_populates="doctor")
    lab_records     = relationship("LabRecord",      back_populates="doctor")


class DoctorSchedule(Base, BaseMixin, TenantMixin):
    __tablename__ = "doctor_schedules"
    __table_args__ = (
        UniqueConstraint("doctor_id", "day_of_week", name="uq_doctor_day_schedule"),
    )

    doctor_id        = Column(UUID(as_uuid=True), ForeignKey("doctors.id", ondelete="CASCADE"), nullable=False)
    day_of_week      = Column(Integer, nullable=False)   # 0=Mon … 6=Sun
    start_time       = Column(Time,    nullable=True)
    end_time         = Column(Time,    nullable=True)
    break_start      = Column(Time,    nullable=True)
    break_end        = Column(Time,    nullable=True)
    interval_minutes = Column(Integer, default=15, nullable=False)
    max_patients     = Column(Integer, nullable=True)
    is_active        = Column(Boolean, default=True, server_default="true", nullable=False)

    doctor = relationship("Doctor", back_populates="schedules")


class Staff(Base, BaseMixin, TenantMixin):
    __tablename__ = "staff"
    __table_args__ = (
        UniqueConstraint("hospital_id", "staff_code", name="uq_staff_hospital_code"),
    )

    user_id       = Column(UUID(as_uuid=True), ForeignKey("users.id",       ondelete="SET NULL"), nullable=True)
    department_id = Column(UUID(as_uuid=True), ForeignKey("departments.id", ondelete="SET NULL"), nullable=True)
    name          = Column(String(200),    nullable=False)
    designation   = Column(String(200),    nullable=True)
    staff_code    = Column(String(20),     nullable=True, index=True)
    phone         = Column(String(20),     nullable=True)
    email         = Column(String(255),    nullable=True, index=True)
    shift         = Column(Enum(ShiftEnum), nullable=True)
    joined_at     = Column(DateTime(timezone=True), nullable=True)
    is_active     = Column(Boolean, default=True, server_default="true", nullable=False)

    user       = relationship("User",       back_populates="staff_profile", foreign_keys=[user_id])
    department = relationship("Department", back_populates="staff_members")


class Patient(Base, BaseMixin, TenantMixin):
    __tablename__ = "patients"
    __table_args__ = (
        Index("ix_patient_hospital_deleted", "hospital_id", "is_deleted"),
        Index("ix_patient_phone_name",       "phone", "name"),
        Index("ix_patient_code",             "patient_code"),
        UniqueConstraint("hospital_id", "patient_code", name="uq_patient_hospital_code"),
    )

    user_id           = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    patient_code      = Column(String(20),  nullable=True,  index=True)
    name              = Column(String(200), nullable=False)
    date_of_birth     = Column(Date,                   nullable=True)
    gender            = Column(Enum(GenderEnum),        nullable=True)
    blood_group       = Column(Enum(BloodGroupEnum),    nullable=True)
    phone             = Column(String(20),  nullable=True)
    emergency_contact = Column(String(20),  nullable=True)
    address           = Column(String(500), nullable=True)
    allergies         = Column(Text,        nullable=True)
    notes             = Column(Text,        nullable=True)
    is_active         = Column(Boolean, default=True, server_default="true", nullable=False)

    user            = relationship("User",          back_populates="patient_profile", foreign_keys=[user_id])
    vitals          = relationship("Vital",         back_populates="patient")
    appointments    = relationship("Appointment",   back_populates="patient")
    medical_records = relationship("MedicalRecord", back_populates="patient")
    lab_records     = relationship("LabRecord",     back_populates="patient")
    billings        = relationship("Billing",       back_populates="patient")
    admissions      = relationship("Admission",     back_populates="patient")
    insurance       = relationship("Insurance",     back_populates="patient", uselist=False)


# ─────────────────────────────────────────────────────────────────────────────
# ── APPOINTMENTS & CLINICAL ───────────────────────────────────────────────────
# ─────────────────────────────────────────────────────────────────────────────

class Appointment(Base, BaseMixin, TenantMixin):
    __tablename__ = "appointments"
    __table_args__ = (
        Index("ix_appt_hospital_scheduled", "hospital_id", "scheduled_at"),
        Index("ix_appt_patient_id",         "patient_id"),
        Index("ix_appt_doctor_id",          "doctor_id"),
        Index("ix_appt_status",             "status"),
        Index("ix_appt_doctor_date",        "doctor_id", "scheduled_at"),
    )

    patient_id         = Column(UUID(as_uuid=True), ForeignKey("patients.id", ondelete="CASCADE"),  nullable=False)
    doctor_id          = Column(UUID(as_uuid=True), ForeignKey("doctors.id",  ondelete="SET NULL"), nullable=True)
    scheduled_at       = Column(DateTime(timezone=True), nullable=False)
    ended_at           = Column(DateTime(timezone=True), nullable=True)
    appointment_number = Column(String(30),  unique=True, index=True, nullable=True)
    type               = Column(Enum(AppointmentTypeEnum), default=AppointmentTypeEnum.in_person, nullable=False)
    reason             = Column(String(500), nullable=True)
    notes              = Column(Text,        nullable=True)
    duration_minutes   = Column(Integer,     nullable=True)
    status             = Column(Enum(AppointmentStatusEnum), default=AppointmentStatusEnum.scheduled, nullable=False)

    patient         = relationship("Patient",         back_populates="appointments")
    doctor          = relationship("Doctor",          back_populates="appointments")
    vitals          = relationship("Vital",           back_populates="appointment")
    medical_records = relationship("MedicalRecord",   back_populates="appointment")
    lab_records     = relationship("LabRecord",       back_populates="appointment")
    billings        = relationship("Billing",         back_populates="appointment")
    notes_list      = relationship("AppointmentNote", back_populates="appointment", cascade="all, delete-orphan")
    feedback        = relationship("Feedback",        back_populates="appointment", uselist=False, cascade="all, delete-orphan")
    tele_session    = relationship("TeleSession",     back_populates="appointment", uselist=False, cascade="all, delete-orphan")


class AppointmentNote(Base, BaseMixin, TenantMixin):
    __tablename__ = "appointment_notes"
    __table_args__ = (
        Index("ix_appt_note_appointment_id", "appointment_id"),
        Index("ix_appt_note_ref",            "ref_table", "ref_id"),
    )

    appointment_id = Column(UUID(as_uuid=True), ForeignKey("appointments.id", ondelete="CASCADE"), nullable=False)
    ref_table      = Column(String(50), nullable=True)
    ref_id         = Column(UUID(as_uuid=True), nullable=True)
    step           = Column(String(20), nullable=True)
    note           = Column(Text,       nullable=False)

    appointment = relationship("Appointment", back_populates="notes_list")


class Vital(Base, BaseMixin, TenantMixin):
    __tablename__ = "vitals"
    __table_args__ = (
        Index("ix_vital_hospital_patient", "hospital_id", "patient_id"),
        Index("ix_vital_appointment_id",   "appointment_id"),
    )

    patient_id        = Column(UUID(as_uuid=True), ForeignKey("patients.id",     ondelete="CASCADE"),  nullable=False)
    appointment_id    = Column(UUID(as_uuid=True), ForeignKey("appointments.id", ondelete="SET NULL"), nullable=True)
    measured_by       = Column(UUID(as_uuid=True), ForeignKey("users.id",        ondelete="SET NULL"), nullable=True)
    measured_at       = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    blood_pressure    = Column(String(20), nullable=True)
    temperature       = Column(Float,      nullable=True)
    heart_rate        = Column(Float,      nullable=True)
    oxygen_saturation = Column(Float,      nullable=True)
    weight            = Column(Float,      nullable=True)
    height            = Column(Float,      nullable=True)
    bmi               = Column(Float,      nullable=True)
    notes             = Column(Text,       nullable=True)

    patient     = relationship("Patient",     back_populates="vitals")
    appointment = relationship("Appointment", back_populates="vitals")
    recorder    = relationship("User",        foreign_keys=[measured_by])


class MedicalRecord(Base, BaseMixin, TenantMixin):
    __tablename__ = "medical_records"

    patient_id     = Column(UUID(as_uuid=True), ForeignKey("patients.id",     ondelete="CASCADE"),  nullable=False)
    doctor_id      = Column(UUID(as_uuid=True), ForeignKey("doctors.id",      ondelete="SET NULL"), nullable=True)
    appointment_id = Column(UUID(as_uuid=True), ForeignKey("appointments.id", ondelete="SET NULL"), nullable=True)
    diagnosis      = Column(Text, nullable=True)
    treatment      = Column(Text, nullable=True)
    notes          = Column(Text, nullable=True)
    follow_up_date = Column(Date, nullable=True)

    patient       = relationship("Patient",      back_populates="medical_records")
    doctor        = relationship("Doctor",       back_populates="medical_records")
    appointment   = relationship("Appointment",  back_populates="medical_records")
    prescriptions = relationship("Prescription", back_populates="medical_record", cascade="all, delete-orphan")


class Prescription(Base, BaseMixin, TenantMixin):
    __tablename__ = "prescriptions"

    medical_record_id    = Column(UUID(as_uuid=True), ForeignKey("medical_records.id", ondelete="CASCADE"), nullable=False)
    medication_name      = Column(String(200), nullable=True)
    dosage               = Column(String(100), nullable=True)
    frequency            = Column(String(100), nullable=True)
    duration_days        = Column(Integer,     nullable=True)
    instructions         = Column(Text,        nullable=True)
    prescription_details = Column(Text,        nullable=True)
    issued_at            = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    medical_record       = relationship("MedicalRecord", back_populates="prescriptions")
    dispensed_items      = relationship("DispensedMedication", back_populates="prescription")


class LabRecord(Base, BaseMixin, TenantMixin):
    __tablename__ = "lab_records"
    __table_args__ = (
        Index("ix_lab_hospital_patient",  "hospital_id", "patient_id"),
        Index("ix_lab_appointment_id",    "appointment_id"),
    )

    patient_id     = Column(UUID(as_uuid=True), ForeignKey("patients.id",     ondelete="CASCADE"),  nullable=False)
    doctor_id      = Column(UUID(as_uuid=True), ForeignKey("doctors.id",      ondelete="SET NULL"), nullable=True)
    appointment_id = Column(UUID(as_uuid=True), ForeignKey("appointments.id", ondelete="SET NULL"), nullable=True)
    test_type      = Column(Enum(LabTestTypeEnum), nullable=False)
    result         = Column(Text,        nullable=True)
    report_url     = Column(String,      nullable=True)
    file_name      = Column(String(255), nullable=True)
    mime_type      = Column(String(100), nullable=True)
    file_size      = Column(Integer,     nullable=True)
    collected_at   = Column(DateTime(timezone=True), nullable=True)
    reported_at    = Column(DateTime(timezone=True), nullable=True)

    patient     = relationship("Patient",     back_populates="lab_records")
    doctor      = relationship("Doctor",      back_populates="lab_records")
    appointment = relationship("Appointment", back_populates="lab_records")


# ─────────────────────────────────────────────────────────────────────────────
# ── INPATIENT ─────────────────────────────────────────────────────────────────
# ─────────────────────────────────────────────────────────────────────────────

class Room(Base, BaseMixin, TenantMixin):
    __tablename__ = "rooms"
    __table_args__ = (
        UniqueConstraint("hospital_id", "number", name="uq_room_hospital_number"),
    )

    number       = Column(String(20),         nullable=False)
    type         = Column(Enum(RoomTypeEnum),  nullable=True)
    floor        = Column(Integer,             nullable=True)
    description  = Column(String(500),         nullable=True)
    is_available = Column(Boolean, default=True, server_default="true", nullable=False)

    beds = relationship("Bed", back_populates="room", cascade="all, delete-orphan")


class Bed(Base, BaseMixin, TenantMixin):
    __tablename__ = "beds"
    __table_args__ = (
        UniqueConstraint("room_id", "bed_number", name="uq_bed_room_number"),
    )

    room_id    = Column(UUID(as_uuid=True), ForeignKey("rooms.id",    ondelete="CASCADE"),  nullable=False)
    patient_id = Column(UUID(as_uuid=True), ForeignKey("patients.id", ondelete="SET NULL"), nullable=True)
    bed_number = Column(String(10), nullable=False)
    status     = Column(Enum(BedStatusEnum), default=BedStatusEnum.available, nullable=False)

    room       = relationship("Room",      back_populates="beds")
    patient    = relationship("Patient",   foreign_keys=[patient_id])
    admissions = relationship("Admission", back_populates="bed")


class Admission(Base, BaseMixin, TenantMixin):
    """Tracks a patient's inpatient stay from admission to discharge."""
    __tablename__ = "admissions"
    __table_args__ = (
        Index("ix_admission_hospital_patient", "hospital_id", "patient_id"),
        Index("ix_admission_status",           "status"),
    )

    patient_id        = Column(UUID(as_uuid=True), ForeignKey("patients.id", ondelete="CASCADE"),  nullable=False)
    bed_id            = Column(UUID(as_uuid=True), ForeignKey("beds.id",     ondelete="SET NULL"), nullable=True)
    doctor_id         = Column(UUID(as_uuid=True), ForeignKey("doctors.id",  ondelete="SET NULL"), nullable=True)
    admitted_at       = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    expected_discharge= Column(DateTime(timezone=True), nullable=True)
    discharged_at     = Column(DateTime(timezone=True), nullable=True)
    discharge_notes   = Column(Text,        nullable=True)
    diagnosis         = Column(Text,        nullable=True)
    status            = Column(Enum(AdmissionStatusEnum), default=AdmissionStatusEnum.active, nullable=False)

    patient = relationship("Patient", back_populates="admissions")
    bed     = relationship("Bed",     back_populates="admissions")
    doctor  = relationship("Doctor",  foreign_keys=[doctor_id])


# ─────────────────────────────────────────────────────────────────────────────
# ── PHARMACY ──────────────────────────────────────────────────────────────────
# ─────────────────────────────────────────────────────────────────────────────

class Medicine(Base, BaseMixin, TenantMixin):
    """Medicine catalog — what drugs exist in this hospital."""
    __tablename__ = "medicines"
    __table_args__ = (
        UniqueConstraint("hospital_id", "name", name="uq_medicine_hospital_name"),
    )

    name          = Column(String(200),          nullable=False)
    generic_name  = Column(String(200),          nullable=True)
    category      = Column(String(100),          nullable=True)
    form          = Column(Enum(MedicineFormEnum), nullable=True)
    manufacturer  = Column(String(200),          nullable=True)
    unit          = Column(String(50),           nullable=True)   # "tablet", "ml", "mg"
    is_active     = Column(Boolean, default=True, server_default="true", nullable=False)

    inventory_items    = relationship("Inventory",           back_populates="medicine", cascade="all, delete-orphan")
    dispensed_items    = relationship("DispensedMedication", back_populates="medicine")


class Inventory(Base, BaseMixin, TenantMixin):
    """Stock levels per medicine per hospital — one row per batch."""
    __tablename__ = "inventory"

    medicine_id    = Column(UUID(as_uuid=True), ForeignKey("medicines.id", ondelete="CASCADE"), nullable=False)
    quantity       = Column(Integer,        default=0,  server_default="0",  nullable=False)
    reorder_level  = Column(Integer,        default=10, server_default="10", nullable=False)
    batch_number   = Column(String(100),    nullable=True)
    expiry_date    = Column(Date,           nullable=True)
    purchase_price = Column(Numeric(10, 2), nullable=True)
    selling_price  = Column(Numeric(10, 2), nullable=True)
    last_updated   = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=True)

    medicine = relationship("Medicine", back_populates="inventory_items")


class DispensedMedication(Base, BaseMixin, TenantMixin):
    """Records what was dispensed against a prescription."""
    __tablename__ = "dispensed_medications"

    prescription_id     = Column(UUID(as_uuid=True), ForeignKey("prescriptions.id", ondelete="SET NULL"), nullable=True)
    medicine_id         = Column(UUID(as_uuid=True), ForeignKey("medicines.id",     ondelete="SET NULL"), nullable=True)
    quantity_dispensed  = Column(Integer,     nullable=False)
    dispensed_by        = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    dispensed_at        = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    notes               = Column(Text, nullable=True)

    prescription = relationship("Prescription", back_populates="dispensed_items")
    medicine     = relationship("Medicine",     back_populates="dispensed_items")
    dispenser    = relationship("User",         foreign_keys=[dispensed_by])


# ─────────────────────────────────────────────────────────────────────────────
# ── BILLING ───────────────────────────────────────────────────────────────────
# ─────────────────────────────────────────────────────────────────────────────

class Billing(Base, BaseMixin, TenantMixin):
    """Invoice header — one per appointment."""
    __tablename__ = "billing"
    __table_args__ = (
        Index("ix_billing_hospital_patient", "hospital_id", "patient_id"),
    )

    patient_id      = Column(UUID(as_uuid=True), ForeignKey("patients.id",     ondelete="CASCADE"),  nullable=False)
    appointment_id  = Column(UUID(as_uuid=True), ForeignKey("appointments.id", ondelete="SET NULL"), nullable=True)
    invoice_number  = Column(String(30),  unique=True, index=True, nullable=True)
    total_amount    = Column(Numeric(10, 2), nullable=True)
    paid_amount     = Column(Numeric(10, 2), nullable=True, default=0, server_default="0")
    discount        = Column(Numeric(10, 2), nullable=True, default=0, server_default="0")
    tax             = Column(Numeric(10, 2), nullable=True, default=0, server_default="0")
    due_date        = Column(DateTime(timezone=True), nullable=True)
    paid_at         = Column(DateTime(timezone=True), nullable=True)
    payment_method  = Column(Enum(PaymentMethodEnum), nullable=True)
    notes           = Column(Text, nullable=True)
    status          = Column(Enum(BillingStatusEnum), default=BillingStatusEnum.pending, nullable=False)

    patient     = relationship("Patient",     back_populates="billings")
    appointment = relationship("Appointment", back_populates="billings")
    items       = relationship("BillingItem", back_populates="billing", cascade="all, delete-orphan")
    payments    = relationship("Payment",     back_populates="billing", cascade="all, delete-orphan")


class BillingItem(Base, BaseMixin, TenantMixin):
    """Line items on an invoice (consultation, lab, pharmacy, room, etc.)."""
    __tablename__ = "billing_items"

    billing_id  = Column(UUID(as_uuid=True), ForeignKey("billing.id", ondelete="CASCADE"), nullable=False)
    description = Column(String(300),               nullable=False)
    category    = Column(Enum(InvoiceItemCategoryEnum), nullable=True)
    quantity    = Column(Integer,        default=1, nullable=False)
    unit_price  = Column(Numeric(10, 2), nullable=False)
    total       = Column(Numeric(10, 2), nullable=False)

    billing = relationship("Billing", back_populates="items")


class Payment(Base, BaseMixin, TenantMixin):
    """Individual payment transactions against an invoice."""
    __tablename__ = "payments"

    billing_id       = Column(UUID(as_uuid=True), ForeignKey("billing.id",  ondelete="CASCADE"),  nullable=False)
    amount           = Column(Numeric(10, 2), nullable=False)
    method           = Column(Enum(PaymentMethodEnum), nullable=True)
    reference_number = Column(String(100), nullable=True)
    paid_at          = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    created_by_id    = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    billing    = relationship("Billing", back_populates="payments")
    created_by_user = relationship("User", foreign_keys=[created_by_id])


# ─────────────────────────────────────────────────────────────────────────────
# ── TELEMEDICINE ──────────────────────────────────────────────────────────────
# ─────────────────────────────────────────────────────────────────────────────

class TeleSession(Base, BaseMixin, TenantMixin):
    """Video consultation session linked to a tele-type appointment."""
    __tablename__ = "tele_sessions"

    appointment_id = Column(UUID(as_uuid=True), ForeignKey("appointments.id", ondelete="CASCADE"), nullable=False, unique=True)
    doctor_id      = Column(UUID(as_uuid=True), ForeignKey("doctors.id",      ondelete="SET NULL"), nullable=True)
    patient_id     = Column(UUID(as_uuid=True), ForeignKey("patients.id",     ondelete="SET NULL"), nullable=True)
    room_url       = Column(String(500), nullable=True)   # Daily.co / Jitsi room URL
    status         = Column(Enum(TeleSessionStatusEnum), default=TeleSessionStatusEnum.waiting, nullable=False)
    started_at     = Column(DateTime(timezone=True), nullable=True)
    ended_at       = Column(DateTime(timezone=True), nullable=True)
    recording_url  = Column(String(500), nullable=True)

    appointment = relationship("Appointment", back_populates="tele_session")
    doctor      = relationship("Doctor",      foreign_keys=[doctor_id])
    patient     = relationship("Patient",     foreign_keys=[patient_id])


# ─────────────────────────────────────────────────────────────────────────────
# ── SUPPORT & COMMS ───────────────────────────────────────────────────────────
# ─────────────────────────────────────────────────────────────────────────────

class Insurance(Base, BaseMixin, TenantMixin):
    __tablename__ = "insurances"

    patient_id       = Column(UUID(as_uuid=True), ForeignKey("patients.id", ondelete="CASCADE"), nullable=False)
    provider         = Column(String(200),    nullable=True)
    policy_number    = Column(String(100),    nullable=True, unique=True)
    coverage_details = Column(Text,           nullable=True)
    coverage_amount  = Column(Numeric(10, 2), nullable=True)
    valid_from       = Column(DateTime(timezone=True), nullable=True)
    valid_until      = Column(DateTime(timezone=True), nullable=True)

    patient = relationship("Patient", back_populates="insurance")


class Feedback(Base, BaseMixin, TenantMixin):
    __tablename__ = "feedbacks"
    __table_args__ = (
        UniqueConstraint("appointment_id", name="uq_feedback_appointment"),
        CheckConstraint("rating >= 1 AND rating <= 5", name="ck_feedback_rating"),
    )

    appointment_id = Column(UUID(as_uuid=True), ForeignKey("appointments.id", ondelete="CASCADE"), nullable=False)
    rating         = Column(Integer, nullable=True)
    comments       = Column(Text,    nullable=True)

    appointment = relationship("Appointment", back_populates="feedback")


class Notification(Base, BaseMixin):
    __tablename__ = "notifications"

    user_id     = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    hospital_id = Column(UUID(as_uuid=True), ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=True, index=True)
    type        = Column(Enum(NotificationTypeEnum), nullable=True)
    title       = Column(String(200), nullable=True)
    message     = Column(Text,        nullable=True)
    is_read     = Column(Boolean, default=False, server_default="false", nullable=False)
    read_at     = Column(DateTime(timezone=True), nullable=True)

    user = relationship("User", back_populates="notifications", foreign_keys=[user_id])


class UserActivity(Base, BaseMixin):
    __tablename__ = "user_activity_logs"

    user_id     = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    hospital_id = Column(UUID(as_uuid=True), ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=True, index=True)
    action      = Column(String(100), nullable=True)
    description = Column(Text,        nullable=True)
    ip_address  = Column(String(45),  nullable=True)
    user_agent  = Column(String(500), nullable=True)

    user = relationship("User", back_populates="activities", foreign_keys=[user_id])


class SupportTicket(Base, BaseMixin, TenantMixin):
    __tablename__ = "support_tickets"

    created_by_user_id = Column(UUID(as_uuid=True), ForeignKey("users.id",  ondelete="SET NULL"), nullable=True)
    assigned_to_id     = Column(UUID(as_uuid=True), ForeignKey("staff.id",  ondelete="SET NULL"), nullable=True)
    subject            = Column(String(300), nullable=True)
    message            = Column(Text,        nullable=True)
    status             = Column(Enum(SupportTicketStatusEnum),   default=SupportTicketStatusEnum.open,    nullable=False)
    priority           = Column(Enum(SupportTicketPriorityEnum), default=SupportTicketPriorityEnum.medium, nullable=False)
    resolved_at        = Column(DateTime(timezone=True), nullable=True)

    user        = relationship("User",  back_populates="support_tickets", foreign_keys=[created_by_user_id])
    assigned_to = relationship("Staff", foreign_keys=[assigned_to_id])


# ─────────────────────────────────────────────────────────────────────────────
# ── AUDIT ─────────────────────────────────────────────────────────────────────
# ─────────────────────────────────────────────────────────────────────────────

class AuditLog(Base):
    """Immutable — no BaseMixin, no soft delete, no update."""
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_table_record",  "table_name", "record_id"),
        Index("ix_audit_performed_by",  "performed_by"),
        Index("ix_audit_hospital_id",   "hospital_id"),
        Index("ix_audit_timestamp",     "timestamp"),
    )

    id           = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    hospital_id  = Column(UUID(as_uuid=True), nullable=True, index=True)  # nullable: system actions have no hospital
    table_name   = Column(String(100),           nullable=False)
    record_id    = Column(String(100),           nullable=False)
    action       = Column(Enum(AuditActionEnum), nullable=False)
    old_data     = Column(Text, nullable=True)
    new_data     = Column(Text, nullable=True)
    performed_by = Column(UUID(as_uuid=True), nullable=True)
    timestamp    = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)


# ─────────────────────────────────────────────────────────────────────────────
# ── FLUSH LISTENER CONFIG ─────────────────────────────────────────────────────
# ─────────────────────────────────────────────────────────────────────────────

AUDIT_EXEMPT = (AuditLog,)
HARD_DELETE  = (RolePermission, UserRole, UserActivity, Notification, UserHospital, DoctorSchedule)


# ─────────────────────────────────────────────────────────────────────────────
# ── SERIALISATION HELPERS ─────────────────────────────────────────────────────
# ─────────────────────────────────────────────────────────────────────────────

def _serialize_value(value):
    if isinstance(value, uuid.UUID): return str(value)
    if isinstance(value, datetime):  return value.isoformat()
    if isinstance(value, date):      return value.isoformat() 
    if isinstance(value, time):      return value.strftime("%H:%M")
    if isinstance(value, enum.Enum): return value.value
    if isinstance(value, Decimal):   return float(value)
    return value

def _serialize_instance(instance):
    return {
        col.name: _serialize_value(getattr(instance, col.name))
        for col in instance.__table__.columns
    }


# ─────────────────────────────────────────────────────────────────────────────
# ── SESSION LISTENERS ─────────────────────────────────────────────────────────
# ─────────────────────────────────────────────────────────────────────────────

@event.listens_for(Session, "before_flush")
def stamp_and_soft_delete(session: Session, flush_context, instances):
    now  = datetime.now(timezone.utc)
    uid  = current_user_id.get()
    hid  = current_hospital_id.get()

    for obj in list(session.new):
        if isinstance(obj, AUDIT_EXEMPT):
            continue
        if hasattr(obj, "created_by") and uid:
            obj.created_by = uid
        # Auto-stamp hospital_id from context if the model has it
        if isinstance(obj, TenantMixin) and hid and not getattr(obj, "hospital_id", None):
            obj.hospital_id = hid

    for obj in list(session.dirty):
        if isinstance(obj, AUDIT_EXEMPT):
            continue
        if session.is_modified(obj, include_collections=False):
            if hasattr(obj, "updated_by") and uid:
                obj.updated_by = uid

    for obj in list(session.deleted):
        if isinstance(obj, AUDIT_EXEMPT):
            continue
        if isinstance(obj, HARD_DELETE):
            continue
        if hasattr(obj, "is_deleted") and not getattr(obj, "is_deleted"):
            old_snapshot = _serialize_instance(obj)
            session.expunge(obj)
            obj.is_deleted = True
            obj.deleted_at = now
            if hasattr(obj, "deleted_by") and uid:
                obj.deleted_by = uid
            session.add(obj)
            session.add(AuditLog(
                hospital_id  = getattr(obj, "hospital_id", None),
                table_name   = obj.__tablename__,
                record_id    = str(getattr(obj, "id", None)),
                action       = AuditActionEnum.delete,
                old_data     = json.dumps(old_snapshot),
                performed_by = uid,
                timestamp    = now,
            ))


@event.listens_for(Session, "after_flush")
def log_inserts_and_updates(session: Session, flush_context):
    now = datetime.now(timezone.utc)
    uid = current_user_id.get()

    for obj in session.new:
        if isinstance(obj, (AuditLog,) + HARD_DELETE):
            continue
        if not hasattr(obj, "__tablename__"):
            continue
        session.add(AuditLog(
            hospital_id  = getattr(obj, "hospital_id", None),
            table_name   = obj.__tablename__,
            record_id    = str(getattr(obj, "id", None)),
            action       = AuditActionEnum.insert,
            new_data     = json.dumps(_serialize_instance(obj)),
            performed_by = uid,
            timestamp    = now,
        ))

    for obj in session.dirty:
        if isinstance(obj, (AuditLog,) + HARD_DELETE):
            continue
        if obj in session.new:
            continue
        if not hasattr(obj, "__tablename__"):
            continue
        if not session.is_modified(obj, include_collections=False):
            continue
        old_data, new_data = {}, {}
        for col in obj.__table__.columns:
            hist = inspect(obj).attrs[col.name].history
            if hist.has_changes():
                old_data[col.name] = _serialize_value(hist.deleted[0] if hist.deleted else None)
                new_data[col.name] = _serialize_value(hist.added[0]   if hist.added   else None)
        if old_data or new_data:
            session.add(AuditLog(
                hospital_id  = getattr(obj, "hospital_id", None),
                table_name   = obj.__tablename__,
                record_id    = str(getattr(obj, "id", None)),
                action       = AuditActionEnum.update,
                old_data     = json.dumps(old_data),
                new_data     = json.dumps(new_data),
                performed_by = uid,
                timestamp    = now,
            ))
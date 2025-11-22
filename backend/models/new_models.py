import uuid
from datetime import datetime, timezone
import enum
import json
from sqlalchemy import Column, String, Integer, Float, Boolean, Text, ForeignKey, DateTime, Enum, Time
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship, declarative_base
from models.enums import * 
from sqlalchemy import event
from sqlalchemy.orm import Session

Base = declarative_base()

# USERS
class User(Base):
    __tablename__ = 'users'

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    username = Column(String, unique=True, nullable=False)
    password_hash = Column(String, nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.now(timezone.utc))

    roles = relationship("UserRole", back_populates="user")
    notifications = relationship("Notification", back_populates="user")
    activities = relationship("UserActivity", back_populates="user")
    doctor_profile = relationship("Doctor", back_populates="user", uselist=False)
    staff_profile = relationship("Staff", back_populates="user", uselist=False)
    patient_profile = relationship("Patient", back_populates="user", uselist=False)
    support_ticket = relationship("SupportTicket", back_populates="user")

    @property
    def role_objects(self):
        return [user_role.role for user_role in self.roles]

    @property
    def permissions_object(self):
        user_permissions = []
        for user_role in self.roles:
            role = user_role.role
            for role_permission in role.permissions:
                permission = role_permission.permission
                user_permissions.append(permission)
        return user_permissions

# ROLES & PERMISSIONS
class Role(Base):
    __tablename__ = 'roles'

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String, unique=True, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)

    permissions = relationship("RolePermission", back_populates="role")
    users = relationship("UserRole", back_populates="role")

class Permission(Base):
    __tablename__ = 'permissions'

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    page = Column(String, nullable=False)
    action = Column(String, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)

    roles = relationship("RolePermission", back_populates="permission")

class UserRole(Base):
    __tablename__ = 'user_roles'

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey('users.id', ondelete='CASCADE'))
    role_id = Column(UUID(as_uuid=True), ForeignKey('roles.id', ondelete='CASCADE'))

    user = relationship("User", back_populates="roles")
    role = relationship("Role", back_populates="users")

class RolePermission(Base):
    __tablename__ = 'role_permissions'

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    role_id = Column(UUID(as_uuid=True), ForeignKey('roles.id', ondelete='CASCADE'))
    permission_id = Column(UUID(as_uuid=True), ForeignKey('permissions.id', ondelete='CASCADE'))

    role = relationship("Role", back_populates="permissions")
    permission = relationship("Permission", back_populates="roles")

    @property
    def permission_list(self):
        return [f"{pr.page}-{pr.action}" for pr in self.permission]
    def roles_list(self):
        return [ rl.name for rl in self.role]


# DEPARTMENTS
class Department(Base):
    __tablename__ = 'departments'

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)

    doctors = relationship("Doctor", back_populates="department")
    staff_members = relationship("Staff", back_populates="department")

# DOCTORS
class Doctor(Base):
    __tablename__ = 'doctors'

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey('users.id', ondelete='CASCADE'), unique=True)
    name = Column(String, nullable=False)
    specialization = Column(String)
    department_id = Column(UUID(as_uuid=True), ForeignKey('departments.id', ondelete='SET NULL'), nullable=True)
    phone = Column(String)
    email = Column(String)
    doctor_id = Column(String, unique=True)
    is_active = Column(Boolean, default=True, nullable=False)

    user = relationship("User", back_populates="doctor_profile")
    department = relationship("Department", back_populates="doctors")
    appointments = relationship("Appointment", back_populates="doctor")
    medical_records = relationship("MedicalRecord", back_populates="doctor")
    lab_records = relationship("LabRecord", back_populates="doctor")

class DoctorSchedule(Base):
    __tablename__ = "doctor_schedules"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    doctor_id = Column(UUID(as_uuid=True), ForeignKey("doctors.id", ondelete='CASCADE'))
    day_of_week = Column(String, nullable=False)
    start_time = Column(Time)
    end_time = Column(Time)
    break_start = Column(Time)
    break_end = Column(Time)
    interval_minutes = Column(Integer, default=15)

# STAFF
class Staff(Base):
    __tablename__ = 'staff'

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey('users.id', ondelete='CASCADE'), unique=True)
    name = Column(String)
    designation = Column(String)
    department_id = Column(UUID(as_uuid=True), ForeignKey('departments.id', ondelete='SET NULL'), nullable=True)
    phone = Column(String)
    email = Column(String)
    shift = Column(String)
    staff_id = Column(String, unique=True)
    is_active = Column(Boolean, default=True, nullable=False)
    joined_at = Column(DateTime, default=datetime.now(timezone.utc))

    user = relationship("User", back_populates="staff_profile")
    department = relationship("Department", back_populates="staff_members")

# PATIENTS
class Patient(Base):
    __tablename__ = 'patients'

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey('users.id', ondelete='CASCADE'), unique=True)
    name = Column(String, nullable=False)
    blood_group = Column(String)
    gender = Column(String)
    phone = Column(String)
    address = Column(String)
    emergency_contact = Column(String)
    patient_id = Column(String, unique=True)
    created_at = Column(DateTime, default=datetime.now(timezone.utc))
    is_active = Column(Boolean, default=True, nullable=False)

    user = relationship("User", back_populates="patient_profile")
    appointments = relationship("Appointment", back_populates="patient")
    medical_records = relationship("MedicalRecord", back_populates="patient")
    lab_records = relationship("LabRecord", back_populates="patient")
    billings = relationship("Billing", back_populates="patient")
    insurance = relationship("Insurance", back_populates="patient")

# APPOINTMENTS
class Appointment(Base):
    __tablename__ = 'appointments'

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    patient_id = Column(UUID(as_uuid=True), ForeignKey('patients.id', ondelete='CASCADE'))
    doctor_id = Column(UUID(as_uuid=True), ForeignKey('doctors.id', ondelete='SET NULL'), nullable=True)
    scheduled_at = Column(DateTime)
    appointment_number = Column(String, unique=True, index=True)
    reason = Column(String)
    status = Column(Enum(AppointmentStatusEnum), default=AppointmentStatusEnum.scheduled)
    created_at = Column(DateTime, default=datetime.now(timezone.utc))

    patient = relationship("Patient", back_populates="appointments")
    doctor = relationship("Doctor", back_populates="appointments")
    medical_records = relationship("MedicalRecord", back_populates="appointment")
    billings = relationship("Billing", back_populates="appointment")
    lab_records = relationship("LabRecord", back_populates="appointment")
    feedback = relationship("Feedback", back_populates="appointment")

class MedicalRecord(Base):
    __tablename__ = 'medical_records'

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    patient_id = Column(UUID(as_uuid=True), ForeignKey('patients.id', ondelete='CASCADE'))
    doctor_id = Column(UUID(as_uuid=True), ForeignKey('doctors.id', ondelete='SET NULL'), nullable=True)
    appointment_id = Column(UUID(as_uuid=True), ForeignKey('appointments.id', ondelete='SET NULL'), nullable=True)
    diagnosis = Column(Text)
    treatment = Column(Text)
    blood_pressure = Column(String)
    temperature = Column(Float)
    heart_rate = Column(Integer)
    oxygen_saturation = Column(Integer)
    weight = Column(Float)
    height = Column(Float)
    created_at = Column(DateTime, default=datetime.now(timezone.utc))

    patient = relationship("Patient", back_populates="medical_records")
    doctor = relationship("Doctor", back_populates="medical_records")
    appointment = relationship("Appointment", back_populates="medical_records")
    prescriptions = relationship("Prescription", back_populates="medical_record")

class Prescription(Base):
    __tablename__ = 'prescriptions'

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    medical_record_id = Column(UUID(as_uuid=True), ForeignKey('medical_records.id', ondelete='CASCADE'))
    prescription_details = Column(Text)
    issued_at = Column(DateTime, default=datetime.now(timezone.utc))

    medical_record = relationship("MedicalRecord", back_populates="prescriptions")

class LabRecord(Base):
    __tablename__ = 'lab_records'

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    patient_id = Column(UUID(as_uuid=True), ForeignKey('patients.id', ondelete='CASCADE'))
    doctor_id = Column(UUID(as_uuid=True), ForeignKey('doctors.id', ondelete='SET NULL'), nullable=True)
    appointment_id = Column(UUID(as_uuid=True), ForeignKey('appointments.id', ondelete='SET NULL'), nullable=True)
    test_type = Column(String)
    result = Column(Text)
    report_url = Column(String)
    collected_at = Column(DateTime)
    created_at = Column(DateTime, default=datetime.now(timezone.utc))

    patient = relationship("Patient", back_populates="lab_records")
    doctor = relationship("Doctor", back_populates="lab_records")
    appointment = relationship("Appointment", back_populates="lab_records")

class Billing(Base):
    __tablename__ = 'billing'

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    patient_id = Column(UUID(as_uuid=True), ForeignKey('patients.id', ondelete='CASCADE'))
    appointment_id = Column(UUID(as_uuid=True), ForeignKey('appointments.id', ondelete='SET NULL'), nullable=True)
    total_amount = Column(Float)
    paid_amount = Column(Float)
    status = Column(Enum(BillingStatusEnum), default=BillingStatusEnum.pending)
    created_at = Column(DateTime, default=datetime.now(timezone.utc))

    patient = relationship("Patient", back_populates="billings")
    appointment = relationship("Appointment", back_populates="billings")

class Notification(Base):
    __tablename__ = 'notifications'

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey('users.id', ondelete='CASCADE'))
    message = Column(Text)
    is_read = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.now(timezone.utc))

    user = relationship("User", back_populates="notifications")

class UserActivity(Base):
    __tablename__ = 'user_activity_logs'

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey('users.id', ondelete='CASCADE'))
    action = Column(String)
    description = Column(Text)
    timestamp = Column(DateTime, default=datetime.now(timezone.utc))

    user = relationship("User", back_populates="activities")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    table_name = Column(String, nullable=False)
    record_id = Column(String, nullable=False)  # UUID or PK as string
    action = Column(Enum(AuditActionEnum), nullable=False)
    old_data = Column(Text, nullable=True)
    new_data = Column(Text, nullable=True)
    performed_by = Column(String, nullable=True)  # username or user ID
    timestamp = Column(DateTime, default=datetime.now(timezone.utc), nullable=False)



class Room(Base):
    __tablename__ = 'rooms'
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    number = Column(String, unique=True, nullable=False)
    type = Column(String)
    is_available = Column(Boolean, default=True)

    beds = relationship("Bed", back_populates="room")


class Bed(Base):
    __tablename__ = 'beds'
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    room_id = Column(UUID(as_uuid=True), ForeignKey('rooms.id', ondelete="CASCADE"))
    bed_number = Column(String)
    is_occupied = Column(Boolean, default=False)

    room = relationship("Room", back_populates="beds")


class Insurance(Base):
    __tablename__ = 'insurances'
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    patient_id = Column(UUID(as_uuid=True), ForeignKey('patients.id', ondelete="CASCADE"))
    provider = Column(String)
    policy_number = Column(String)
    coverage_details = Column(Text)
    valid_until = Column(DateTime)

    patient = relationship("Patient", back_populates="insurance")


class InventoryItem(Base):
    __tablename__ = 'inventory_items'
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String, nullable=False)
    category = Column(String)
    quantity = Column(Integer, default=0)
    threshold = Column(Integer, default=10)
    unit = Column(String)
    last_updated = Column(DateTime, default=datetime.now(timezone.utc))


class Feedback(Base):
    __tablename__ = 'feedbacks'
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    appointment_id = Column(UUID(as_uuid=True), ForeignKey('appointments.id', ondelete="CASCADE"))
    rating = Column(Integer)
    comments = Column(Text)

    appointment = relationship("Appointment", back_populates="feedback")


class SupportTicket(Base):
    __tablename__ = 'support_tickets'
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    created_by = Column(UUID(as_uuid=True), ForeignKey('users.id'))
    subject = Column(String)
    message = Column(Text)
    status = Column(String, default="Open")
    created_at = Column(DateTime, default=datetime.now(timezone.utc))

    user = relationship("User")


def serialize_value(value):
    if isinstance(value, uuid.UUID):
        return str(value)
    elif isinstance(value, datetime):
        return value.isoformat()
    return value


def serialize_instance(instance):
    data = {}
    for col in instance.__table__.columns:
        value = getattr(instance, col.name)
        data[col.name] = serialize_value(value)
    return data



def log_audit(mapper, connection, target, action: AuditActionEnum, user=None):
    table_name = target.__tablename__
    record_id = str(getattr(target, "id", None))
    
    old_data = None
    new_data = None

    if action == AuditActionEnum.insert:
        new_data = serialize_instance(target)
    elif action == AuditActionEnum.update:
        session = Session.object_session(target)
        old_data = {}
        new_data = {}
        for attr in target.__table__.columns:
            hist = getattr(target, attr.name).history
            if hist.has_changes():
                old_val = hist.deleted[0] if hist.deleted else None
                new_val = hist.added[0] if hist.added else None
                old_data[attr.name] = serialize_value(old_val)
                new_data[attr.name] = serialize_value(new_val)
    elif action == AuditActionEnum.delete:
        old_data = serialize_instance(target)

    audit = AuditLog(
        table_name=table_name,
        record_id=record_id,
        action=action,
        old_data=json.dumps(old_data) if old_data else None,
        new_data=json.dumps(new_data) if new_data else None,
        performed_by=user or "system"
    )
    connection.execute(AuditLog.__table__.insert(), audit.__dict__)


# Register event listeners
def register_audit_listeners(Base, tracked_classes):
    for cls in tracked_classes:
        event.listen(cls, 'after_insert', lambda mapper, conn, target: log_audit(mapper, conn, target, AuditActionEnum.insert))
        event.listen(cls, 'after_update', lambda mapper, conn, target: log_audit(mapper, conn, target, AuditActionEnum.update))
        event.listen(cls, 'after_delete', lambda mapper, conn, target: log_audit(mapper, conn, target, AuditActionEnum.delete))

register_audit_listeners(Base, [
    User,
    Patient,
    Doctor,
    Appointment,
    Billing,
])

import enum


# ─────────────────────────────────────────────────────────────────────────────
# Auth / RBAC
# ─────────────────────────────────────────────────────────────────────────────

class ActionEnum(str, enum.Enum):
    view   = "view"
    create = "create"
    edit   = "edit"
    delete = "delete"
    manage = "manage"


# ─────────────────────────────────────────────────────────────────────────────
# Organisation / Tenancy
# ─────────────────────────────────────────────────────────────────────────────

class HospitalTypeEnum(str, enum.Enum):
    general    = "general"
    specialty  = "specialty"
    clinic     = "clinic"
    diagnostic = "diagnostic"


# ─────────────────────────────────────────────────────────────────────────────
# Clinical
# ─────────────────────────────────────────────────────────────────────────────

class GenderEnum(str, enum.Enum):
    male   = "male"
    female = "female"
    other  = "other"


class BloodGroupEnum(str, enum.Enum):
    A_pos  = "A+"
    A_neg  = "A-"
    B_pos  = "B+"
    B_neg  = "B-"
    AB_pos = "AB+"
    AB_neg = "AB-"
    O_pos  = "O+"
    O_neg  = "O-"


class LabTestTypeEnum(str, enum.Enum):
    blood_report = "blood_report"
    xray         = "xray"
    mri          = "mri"
    ct           = "ct"
    ultrasound   = "ultrasound"
    ecg          = "ecg"
    other        = "other"


# ─────────────────────────────────────────────────────────────────────────────
# Appointments
# ─────────────────────────────────────────────────────────────────────────────

class AppointmentStatusEnum(str, enum.Enum):
    scheduled   = "scheduled"
    confirmed   = "confirmed"
    waiting     = "waiting"    # ← add this if missing
    inprogress  = "inprogress"
    completed   = "completed"
    cancelled   = "cancelled"
    no_show     = "no_show"


class AppointmentTypeEnum(str, enum.Enum):
    in_person = "in_person"
    tele      = "tele"


class BookingTypeEnum(str, enum.Enum):
    today    = "today"
    upcoming = "upcoming"
    past     = "past"
    all      = "all"


# ─────────────────────────────────────────────────────────────────────────────
# Billing
# ─────────────────────────────────────────────────────────────────────────────

class BillingStatusEnum(str, enum.Enum):
    pending   = "pending"
    paid      = "paid"
    partial   = "partial"
    cancelled = "cancelled"
    refunded  = "refunded"


class InvoiceItemCategoryEnum(str, enum.Enum):
    consultation = "consultation"
    lab          = "lab"
    pharmacy     = "pharmacy"
    room         = "room"
    procedure    = "procedure"
    other        = "other"


class PaymentMethodEnum(str, enum.Enum):
    cash         = "cash"
    card         = "card"
    upi          = "upi"
    bank_transfer= "bank_transfer"
    insurance    = "insurance"
    other        = "other"


# ─────────────────────────────────────────────────────────────────────────────
# Facility
# ─────────────────────────────────────────────────────────────────────────────

class RoomTypeEnum(str, enum.Enum):
    general   = "general"
    private   = "private"
    icu       = "icu"
    emergency = "emergency"
    operation = "operation"
    maternity = "maternity"


class BedStatusEnum(str, enum.Enum):
    available   = "available"
    occupied    = "occupied"
    reserved    = "reserved"
    maintenance = "maintenance"


class AdmissionStatusEnum(str, enum.Enum):
    active     = "active"
    discharged = "discharged"
    transferred= "transferred"


# ─────────────────────────────────────────────────────────────────────────────
# Staff
# ─────────────────────────────────────────────────────────────────────────────

class ShiftEnum(str, enum.Enum):
    morning   = "morning"
    afternoon = "afternoon"
    evening   = "evening"
    night     = "night"


# ─────────────────────────────────────────────────────────────────────────────
# Pharmacy
# ─────────────────────────────────────────────────────────────────────────────

class MedicineFormEnum(str, enum.Enum):
    tablet    = "tablet"
    capsule   = "capsule"
    syrup     = "syrup"
    injection = "injection"
    drops     = "drops"
    cream     = "cream"
    inhaler   = "inhaler"
    other     = "other"


# ─────────────────────────────────────────────────────────────────────────────
# Telemedicine
# ─────────────────────────────────────────────────────────────────────────────

class TeleSessionStatusEnum(str, enum.Enum):
    waiting  = "waiting"
    active   = "active"
    ended    = "ended"
    missed   = "missed"


# ─────────────────────────────────────────────────────────────────────────────
# System
# ─────────────────────────────────────────────────────────────────────────────

class AuditActionEnum(str, enum.Enum):
    insert = "INSERT"
    update = "UPDATE"
    delete = "DELETE"


class NotificationTypeEnum(str, enum.Enum):
    appointment = "appointment"
    billing     = "billing"
    lab_result  = "lab_result"
    system      = "system"
    reminder    = "reminder"


class SupportTicketStatusEnum(str, enum.Enum):
    open       = "open"
    inprogress = "inprogress"
    resolved   = "resolved"
    closed     = "closed"


class SupportTicketPriorityEnum(str, enum.Enum):
    low    = "low"
    medium = "medium"
    high   = "high"
    urgent = "urgent"
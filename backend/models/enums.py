import enum


# ENUMS

class AppointmentStatusEnum(str, enum.Enum):
    cancelled = "Cancelled"
    completed = "Completed"
    inprogress = "Inprogress"
    pending = "Pending"
    scheduled = "Scheduled"

class BillingStatusEnum(str, enum.Enum):
    paid = "Paid"
    partially_paid = "Partially Paid"
    pending = "Pending"

class ActionEnum(str, enum.Enum):
    create = "create"
    delete = "delete"
    edit = "edit"
    view = "view"
    manage = "manage"

class AuditActionEnum(str, enum.Enum):
    insert = "INSERT"
    update = "UPDATE"
    delete = "DELETE"

class BookingTypeEnum(str, enum.Enum):
    today = "today"
    upcoming = "upcoming"
    past = "past"
    all='all'
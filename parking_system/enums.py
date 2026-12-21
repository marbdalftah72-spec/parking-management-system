"""Enumerations for the Parking Management System."""
from enum import Enum


class SpotType(str, Enum):
    COMPACT = "compact"
    STANDARD = "standard"
    LARGE = "large"
    EV = "ev"
    DISABLED = "disabled"
    MOTORCYCLE = "motorcycle"

    @classmethod
    def from_value(cls, value):
        if isinstance(value, cls):
            return value
        try:
            return cls(str(value).strip().lower())
        except ValueError:
            raise ValueError(f"unknown spot type: {value!r}") from None


class VehicleType(str, Enum):
    COMPACT = "compact"
    STANDARD = "standard"
    LARGE = "large"
    EV = "ev"
    MOTORCYCLE = "motorcycle"

    @classmethod
    def from_value(cls, value):
        if isinstance(value, cls):
            return value
        try:
            return cls(str(value).strip().lower())
        except ValueError:
            raise ValueError(f"unknown vehicle type: {value!r}") from None


class SpotStatus(str, Enum):
    AVAILABLE = "available"
    OCCUPIED = "occupied"
    RESERVED = "reserved"
    MAINTENANCE = "maintenance"


class TicketStatus(str, Enum):
    ACTIVE = "active"
    CLOSED = "closed"
    LOST = "lost"
    VOID = "void"


class ReservationStatus(str, Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"
    COMPLETED = "completed"
    EXPIRED = "expired"
    NO_SHOW = "no_show"


class PaymentMethod(str, Enum):
    CASH = "cash"
    CARD = "card"
    WALLET = "wallet"
    TRANSFER = "transfer"
    PERMIT = "permit"

    @classmethod
    def from_value(cls, value):
        if isinstance(value, cls):
            return value
        try:
            return cls(str(value).strip().lower())
        except ValueError:
            raise ValueError(f"unknown payment method: {value!r}") from None


class PaymentStatus(str, Enum):
    PENDING = "pending"
    PAID = "paid"
    REFUNDED = "refunded"
    FAILED = "failed"


class PermitType(str, Enum):
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    ANNUAL = "annual"
    STAFF = "staff"
    VISITOR = "visitor"

    @property
    def default_days(self):
        return {"daily": 1, "weekly": 7, "monthly": 30, "annual": 365,
                "staff": 365, "visitor": 1}[self.value]


class ZoneKind(str, Enum):
    INDOOR = "indoor"
    OUTDOOR = "outdoor"
    ROOFTOP = "rooftop"
    BASEMENT = "basement"

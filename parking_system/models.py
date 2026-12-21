"""Core dataclass models with serialization."""
from dataclasses import dataclass, field, asdict
from datetime import datetime
from .enums import (SpotType, VehicleType, SpotStatus, TicketStatus,
                    ReservationStatus, PaymentMethod, PaymentStatus,
                    PermitType, ZoneKind)
from .utils import format_datetime, parse_datetime, new_id


@dataclass
class Zone:
    id: str
    name: str
    kind: ZoneKind = ZoneKind.OUTDOOR
    description: str = ""

    def to_dict(self):
        d = asdict(self); d["kind"] = self.kind.value; return d

    @classmethod
    def from_dict(cls, d):
        return cls(id=d["id"], name=d["name"], kind=ZoneKind(d.get("kind", "outdoor")),
                   description=d.get("description", ""))


@dataclass
class ParkingSpot:
    id: str
    code: str
    zone_id: str = "main"
    floor: int = 0
    spot_type: SpotType = SpotType.STANDARD
    status: SpotStatus = SpotStatus.AVAILABLE
    has_charger: bool = False
    notes: str = ""

    @property
    def is_available(self):
        return self.status == SpotStatus.AVAILABLE

    def to_dict(self):
        d = asdict(self); d["spot_type"] = self.spot_type.value; d["status"] = self.status.value; return d

    @classmethod
    def from_dict(cls, d):
        return cls(id=d["id"], code=d["code"], zone_id=d.get("zone_id", "main"),
                   floor=int(d.get("floor", 0)), spot_type=SpotType(d.get("spot_type", "standard")),
                   status=SpotStatus(d.get("status", "available")),
                   has_charger=bool(d.get("has_charger", False)), notes=d.get("notes", ""))


@dataclass
class Vehicle:
    plate: str
    vehicle_type: VehicleType = VehicleType.STANDARD
    owner_name: str = ""
    owner_email: str = ""
    color: str = ""
    make: str = ""
    model: str = ""
    is_ev: bool = False
    needs_accessible: bool = False

    def to_dict(self):
        d = asdict(self); d["vehicle_type"] = self.vehicle_type.value; return d

    @classmethod
    def from_dict(cls, d):
        return cls(plate=d["plate"], vehicle_type=VehicleType(d.get("vehicle_type", "standard")),
                   owner_name=d.get("owner_name", ""), owner_email=d.get("owner_email", ""),
                   color=d.get("color", ""), make=d.get("make", ""), model=d.get("model", ""),
                   is_ev=bool(d.get("is_ev", False)), needs_accessible=bool(d.get("needs_accessible", False)))


@dataclass
class Ticket:
    id: str
    plate: str
    spot_id: str
    entry_time: datetime
    exit_time: datetime = None
    status: TicketStatus = TicketStatus.ACTIVE
    amount_due: float = 0.0
    amount_paid: float = 0.0
    permit_id: str = None
    reservation_id: str = None

    @property
    def is_active(self):
        return self.status == TicketStatus.ACTIVE

    @property
    def balance(self):
        return round(self.amount_due - self.amount_paid, 2)

    def duration_hours(self, at=None):
        end = self.exit_time or at
        if end is None:
            return 0.0
        return max(0.0, (end - self.entry_time).total_seconds() / 3600.0)

    def to_dict(self):
        return {"id": self.id, "plate": self.plate, "spot_id": self.spot_id,
                "entry_time": format_datetime(self.entry_time),
                "exit_time": format_datetime(self.exit_time),
                "status": self.status.value, "amount_due": self.amount_due,
                "amount_paid": self.amount_paid, "permit_id": self.permit_id,
                "reservation_id": self.reservation_id}

    @classmethod
    def from_dict(cls, d):
        return cls(id=d["id"], plate=d["plate"], spot_id=d["spot_id"],
                   entry_time=parse_datetime(d["entry_time"]),
                   exit_time=parse_datetime(d["exit_time"]) if d.get("exit_time") else None,
                   status=TicketStatus(d.get("status", "active")),
                   amount_due=float(d.get("amount_due", 0)), amount_paid=float(d.get("amount_paid", 0)),
                   permit_id=d.get("permit_id"), reservation_id=d.get("reservation_id"))


@dataclass
class Reservation:
    id: str
    plate: str
    spot_id: str
    start_time: datetime
    end_time: datetime
    status: ReservationStatus = ReservationStatus.CONFIRMED
    created_at: datetime = None
    owner_email: str = ""

    def overlaps(self, start, end):
        return self.start_time < end and start < self.end_time

    def to_dict(self):
        return {"id": self.id, "plate": self.plate, "spot_id": self.spot_id,
                "start_time": format_datetime(self.start_time),
                "end_time": format_datetime(self.end_time),
                "status": self.status.value,
                "created_at": format_datetime(self.created_at),
                "owner_email": self.owner_email}

    @classmethod
    def from_dict(cls, d):
        return cls(id=d["id"], plate=d["plate"], spot_id=d["spot_id"],
                   start_time=parse_datetime(d["start_time"]), end_time=parse_datetime(d["end_time"]),
                   status=ReservationStatus(d.get("status", "confirmed")),
                   created_at=parse_datetime(d["created_at"]) if d.get("created_at") else None,
                   owner_email=d.get("owner_email", ""))


@dataclass
class Permit:
    id: str
    plate: str
    permit_type: PermitType
    valid_from: datetime
    valid_until: datetime
    owner_name: str = ""
    price: float = 0.0
    active: bool = True

    def is_valid_at(self, at):
        return self.active and self.valid_from <= at <= self.valid_until

    def to_dict(self):
        return {"id": self.id, "plate": self.plate, "permit_type": self.permit_type.value,
                "valid_from": format_datetime(self.valid_from),
                "valid_until": format_datetime(self.valid_until),
                "owner_name": self.owner_name, "price": self.price, "active": self.active}

    @classmethod
    def from_dict(cls, d):
        return cls(id=d["id"], plate=d["plate"], permit_type=PermitType(d["permit_type"]),
                   valid_from=parse_datetime(d["valid_from"]), valid_until=parse_datetime(d["valid_until"]),
                   owner_name=d.get("owner_name", ""), price=float(d.get("price", 0)),
                   active=bool(d.get("active", True)))


@dataclass
class Payment:
    id: str
    ticket_id: str
    amount: float
    method: PaymentMethod = PaymentMethod.CARD
    status: PaymentStatus = PaymentStatus.PAID
    paid_at: datetime = None
    reference: str = ""

    def to_dict(self):
        return {"id": self.id, "ticket_id": self.ticket_id, "amount": self.amount,
                "method": self.method.value, "status": self.status.value,
                "paid_at": format_datetime(self.paid_at), "reference": self.reference}

    @classmethod
    def from_dict(cls, d):
        return cls(id=d["id"], ticket_id=d["ticket_id"], amount=float(d["amount"]),
                   method=PaymentMethod(d.get("method", "card")),
                   status=PaymentStatus(d.get("status", "paid")),
                   paid_at=parse_datetime(d["paid_at"]) if d.get("paid_at") else None,
                   reference=d.get("reference", ""))

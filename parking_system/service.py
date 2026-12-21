"""ParkingManagementSystem: the API-like service facade.

All subsystems (zones, spots, vehicles, tickets, reservations, permits,
payments, reports, analytics, audit, notifications, persistence) are
coordinated here. Times are timezone-aware UTC; naive datetimes are
treated as UTC. Money is rounded to cents.
"""
from datetime import timedelta
from .allocation import choose_spot, is_compatible
from .analytics import (average_stay_by_type, busiest_hour, entries_by_day,
                        forecast_occupancy, peak_entry_hours, repeat_vehicles,
                        revenue_by_spot)
from .audit import AuditLog
from .enums import (PaymentMethod, PaymentStatus, PermitType,
                    ReservationStatus, SpotStatus, SpotType, TicketStatus,
                    VehicleType, ZoneKind)
from .errors import (DuplicateError, InvalidStateError, NotFoundError,
                     PaymentError, PermitError, ReservationError,
                     SpotUnavailableError, ValidationError)
from .models import ParkingSpot, Payment, Permit, Reservation, Ticket, Vehicle, Zone
from .notifications import NotificationOutbox
from .persistence import JsonStore
from .pricing import PricingPolicy
from .reports import occupancy_report, revenue_report, spots_to_csv, ticket_summary, tickets_to_csv
from .utils import ensure_aware, new_id, round_money, slugify, utcnow
from .validation import (validate_code, validate_email, validate_floor,
                         validate_name, validate_plate, validate_positive,
                         validate_time_window)


class ParkingManagementSystem:
    def __init__(self, name="Central Parking", pricing=None):
        self.name = validate_name(name, "facility name")
        self.pricing = pricing or PricingPolicy()
        self.zones = {}
        self.spots = {}
        self.vehicles = {}
        self.tickets = {}
        self.reservations = {}
        self.permits = {}
        self.payments = {}
        self.audit = AuditLog()
        self.outbox = NotificationOutbox()
        self.add_zone("Main", kind="outdoor", zone_id="main")

    # ---------- zones & spots ----------
    def add_zone(self, name, kind="outdoor", description="", zone_id=None):
        zid = zone_id or slugify(name) or new_id("zone")
        if zid in self.zones:
            raise DuplicateError(f"zone already exists: {zid}")
        try:
            zkind = ZoneKind(str(kind).lower())
        except ValueError:
            raise ValidationError(f"unknown zone kind: {kind!r}") from None
        zone = Zone(id=zid, name=validate_name(name, "zone name"), kind=zkind, description=description)
        self.zones[zid] = zone
        self.audit.record("create", "zone", zid, zone.name)
        return zone

    def get_zone(self, zone_id):
        if zone_id not in self.zones:
            raise NotFoundError(f"zone not found: {zone_id}")
        return self.zones[zone_id]

    def list_zones(self):
        return sorted(self.zones.values(), key=lambda z: z.id)

    def add_spot(self, code, zone_id="main", floor=0, spot_type="standard",
                 has_charger=False, notes=""):
        code = validate_code(code, "spot code")
        if any(s.code == code for s in self.spots.values()):
            raise DuplicateError(f"spot code already exists: {code}")
        self.get_zone(zone_id)
        stype = SpotType.from_value(spot_type)
        spot = ParkingSpot(id=new_id("spot"), code=code, zone_id=zone_id,
                           floor=validate_floor(floor), spot_type=stype,
                           has_charger=bool(has_charger or stype == SpotType.EV), notes=notes)
        self.spots[spot.id] = spot
        self.audit.record("create", "spot", spot.id, code)
        return spot

    def add_spots_bulk(self, prefix, count, zone_id="main", floor=0, spot_type="standard", start=1):
        if int(count) <= 0:
            raise ValidationError("count must be positive")
        return [self.add_spot(f"{prefix}{i}", zone_id=zone_id, floor=floor, spot_type=spot_type)
                for i in range(start, start + int(count))]

    def get_spot(self, spot_id_or_code):
        if spot_id_or_code in self.spots:
            return self.spots[spot_id_or_code]
        for spot in self.spots.values():
            if spot.code == spot_id_or_code:
                return spot
        raise NotFoundError(f"spot not found: {spot_id_or_code}")

    def list_spots(self, zone_id=None, spot_type=None, status=None, floor=None):
        result = list(self.spots.values())
        if zone_id:
            result = [s for s in result if s.zone_id == zone_id]
        if spot_type:
            st = SpotType.from_value(spot_type)
            result = [s for s in result if s.spot_type == st]
        if status:
            st = status if isinstance(status, SpotStatus) else SpotStatus(str(status).lower())
            result = [s for s in result if s.status == st]
        if floor is not None:
            result = [s for s in result if s.floor == int(floor)]
        return sorted(result, key=lambda s: (s.zone_id, s.floor, s.code))

    def available_spots(self, vehicle=None, **filters):
        spots = self.list_spots(status=SpotStatus.AVAILABLE, **filters)
        if vehicle is not None:
            v = self._coerce_vehicle(vehicle)
            spots = [s for s in spots if is_compatible(v, s)]
        return spots

    def set_spot_maintenance(self, spot_id_or_code, maintenance=True):
        spot = self.get_spot(spot_id_or_code)
        if spot.status == SpotStatus.OCCUPIED:
            raise InvalidStateError("cannot set an occupied spot to maintenance")
        spot.status = SpotStatus.MAINTENANCE if maintenance else SpotStatus.AVAILABLE
        self.audit.record("maintenance" if maintenance else "restore", "spot", spot.id, spot.code)
        return spot

    def remove_spot(self, spot_id_or_code):
        spot = self.get_spot(spot_id_or_code)
        if spot.status == SpotStatus.OCCUPIED:
            raise InvalidStateError("cannot remove an occupied spot")
        del self.spots[spot.id]
        self.audit.record("delete", "spot", spot.id, spot.code)
        return spot

    # ---------- vehicles ----------
    def register_vehicle(self, plate, vehicle_type="standard", owner_name="",
                         owner_email="", color="", make="", model="",
                         is_ev=False, needs_accessible=False):
        plate = validate_plate(plate)
        if owner_email:
            owner_email = validate_email(owner_email)
        vtype = VehicleType.from_value(vehicle_type)
        vehicle = Vehicle(plate=plate, vehicle_type=vtype, owner_name=owner_name,
                          owner_email=owner_email, color=color, make=make, model=model,
                          is_ev=bool(is_ev or vtype == VehicleType.EV),
                          needs_accessible=bool(needs_accessible))
        self.vehicles[plate] = vehicle
        self.audit.record("register", "vehicle", plate)
        return vehicle

    def get_vehicle(self, plate):
        plate = validate_plate(plate)
        if plate not in self.vehicles:
            raise NotFoundError(f"vehicle not found: {plate}")
        return self.vehicles[plate]

    def list_vehicles(self):
        return sorted(self.vehicles.values(), key=lambda v: v.plate)

    def _coerce_vehicle(self, vehicle_or_plate):
        if isinstance(vehicle_or_plate, Vehicle):
            return vehicle_or_plate
        plate = validate_plate(vehicle_or_plate)
        return self.vehicles.get(plate) or self.register_vehicle(plate)

    # ---------- permits ----------
    def create_permit(self, plate, permit_type="monthly", valid_from=None,
                      days=None, owner_name="", price=None):
        plate = validate_plate(plate)
        ptype = permit_type if isinstance(permit_type, PermitType) else PermitType(str(permit_type).lower())
        start = ensure_aware(valid_from) if valid_from else utcnow()
        span = int(days) if days else ptype.default_days
        if span <= 0:
            raise ValidationError("permit days must be positive")
        permit = Permit(id=new_id("permit"), plate=plate, permit_type=ptype,
                        valid_from=start, valid_until=start + timedelta(days=span),
                        owner_name=owner_name,
                        price=round_money(price if price is not None else self.pricing.permit_price(ptype)))
        self.permits[permit.id] = permit
        self.audit.record("create", "permit", permit.id, f"{plate} {ptype.value}")
        return permit

    def active_permit_for(self, plate, at=None):
        plate = validate_plate(plate)
        at = ensure_aware(at) if at else utcnow()
        for permit in self.permits.values():
            if permit.plate == plate and permit.is_valid_at(at):
                return permit
        return None

    def revoke_permit(self, permit_id):
        if permit_id not in self.permits:
            raise NotFoundError(f"permit not found: {permit_id}")
        permit = self.permits[permit_id]
        permit.active = False
        self.audit.record("revoke", "permit", permit_id)
        return permit

    def list_permits(self, plate=None, active_only=False, at=None):
        result = list(self.permits.values())
        if plate:
            plate = validate_plate(plate)
            result = [p for p in result if p.plate == plate]
        if active_only:
            at = ensure_aware(at) if at else utcnow()
            result = [p for p in result if p.is_valid_at(at)]
        return sorted(result, key=lambda p: p.valid_from)

    # ---------- reservations ----------
    def reserve(self, plate, start_time, end_time, spot=None, owner_email=""):
        vehicle = self._coerce_vehicle(plate)
        start, end = ensure_aware(start_time), ensure_aware(end_time)
        validate_time_window(start, end)
        if owner_email:
            owner_email = validate_email(owner_email)
        if spot is not None:
            chosen = self.get_spot(spot)
            if not is_compatible(vehicle, chosen):
                raise ReservationError(f"spot {chosen.code} is not compatible with vehicle")
            if chosen.status == SpotStatus.MAINTENANCE:
                raise ReservationError(f"spot {chosen.code} is under maintenance")
        else:
            chosen = None
            for candidate in self.available_spots(vehicle=vehicle):
                if not self._has_reservation_conflict(candidate.id, start, end):
                    chosen = candidate
                    break
            if chosen is None:
                # fall back to any compatible spot without a time conflict
                for candidate in self.list_spots():
                    if (is_compatible(vehicle, candidate)
                            and candidate.status != SpotStatus.MAINTENANCE
                            and not self._has_reservation_conflict(candidate.id, start, end)):
                        chosen = candidate
                        break
            if chosen is None:
                raise SpotUnavailableError("no spot available for the requested window")
        if self._has_reservation_conflict(chosen.id, start, end):
            raise ReservationError(f"spot {chosen.code} already reserved for that window")
        reservation = Reservation(id=new_id("res"), plate=vehicle.plate, spot_id=chosen.id,
                                  start_time=start, end_time=end, created_at=utcnow(),
                                  owner_email=owner_email or vehicle.owner_email)
        self.reservations[reservation.id] = reservation
        self.audit.record("create", "reservation", reservation.id, f"{vehicle.plate} -> {chosen.code}")
        if reservation.owner_email:
            self.outbox.enqueue(reservation.owner_email, "Reservation confirmed",
                                f"Spot {chosen.code} reserved from {start.isoformat()} to {end.isoformat()}.")
        return reservation

    def _has_reservation_conflict(self, spot_id, start, end, exclude_id=None):
        for r in self.reservations.values():
            if r.spot_id != spot_id or r.id == exclude_id:
                continue
            if r.status in (ReservationStatus.CONFIRMED, ReservationStatus.PENDING) and r.overlaps(start, end):
                return True
        return False

    def get_reservation(self, reservation_id):
        if reservation_id not in self.reservations:
            raise NotFoundError(f"reservation not found: {reservation_id}")
        return self.reservations[reservation_id]

    def cancel_reservation(self, reservation_id):
        reservation = self.get_reservation(reservation_id)
        if reservation.status == ReservationStatus.CANCELLED:
            raise InvalidStateError("reservation already cancelled")
        if reservation.status == ReservationStatus.COMPLETED:
            raise InvalidStateError("cannot cancel a completed reservation")
        reservation.status = ReservationStatus.CANCELLED
        self.audit.record("cancel", "reservation", reservation_id)
        return reservation

    def list_reservations(self, plate=None, status=None):
        result = list(self.reservations.values())
        if plate:
            plate = validate_plate(plate)
            result = [r for r in result if r.plate == plate]
        if status:
            st = status if isinstance(status, ReservationStatus) else ReservationStatus(str(status).lower())
            result = [r for r in result if r.status == st]
        return sorted(result, key=lambda r: r.start_time)

    def expire_reservations(self, at=None):
        at = ensure_aware(at) if at else utcnow()
        expired = []
        for r in self.reservations.values():
            if r.status == ReservationStatus.CONFIRMED and r.end_time < at:
                r.status = ReservationStatus.EXPIRED
                expired.append(r)
        return expired

    # ---------- check-in / check-out ----------
    def check_in(self, plate, spot=None, at=None, reservation_id=None,
                 preferred_zone=None, preferred_floor=None):
        vehicle = self._coerce_vehicle(plate)
        entry = ensure_aware(at) if at else utcnow()
        if self.active_ticket_for(vehicle.plate):
            raise InvalidStateError(f"vehicle {vehicle.plate} is already parked")
        reservation = None
        if reservation_id:
            reservation = self.get_reservation(reservation_id)
            if reservation.plate != vehicle.plate:
                raise ReservationError("reservation belongs to a different vehicle")
            if reservation.status != ReservationStatus.CONFIRMED:
                raise ReservationError("reservation is not confirmed")
            spot = reservation.spot_id
        if spot is not None:
            chosen = self.get_spot(spot)
            if chosen.status != SpotStatus.AVAILABLE:
                raise SpotUnavailableError(f"spot {chosen.code} is not available")
            if not is_compatible(vehicle, chosen):
                raise SpotUnavailableError(f"spot {chosen.code} is not compatible with vehicle")
        else:
            chosen = choose_spot(vehicle, list(self.spots.values()),
                                 preferred_zone=preferred_zone, preferred_floor=preferred_floor)
            if chosen is None:
                raise SpotUnavailableError("no compatible spot available")
        permit = self.active_permit_for(vehicle.plate, at=entry)
        ticket = Ticket(id=new_id("ticket"), plate=vehicle.plate, spot_id=chosen.id,
                        entry_time=entry, permit_id=permit.id if permit else None,
                        reservation_id=reservation.id if reservation else None)
        chosen.status = SpotStatus.OCCUPIED
        self.tickets[ticket.id] = ticket
        self.audit.record("check_in", "ticket", ticket.id, f"{vehicle.plate} -> {chosen.code}")
        return ticket

    def get_ticket(self, ticket_id):
        if ticket_id not in self.tickets:
            raise NotFoundError(f"ticket not found: {ticket_id}")
        return self.tickets[ticket_id]

    def active_ticket_for(self, plate):
        plate = validate_plate(plate)
        for ticket in self.tickets.values():
            if ticket.plate == plate and ticket.is_active:
                return ticket
        return None

    def list_tickets(self, plate=None, status=None):
        result = list(self.tickets.values())
        if plate:
            plate = validate_plate(plate)
            result = [t for t in result if t.plate == plate]
        if status:
            st = status if isinstance(status, TicketStatus) else TicketStatus(str(status).lower())
            result = [t for t in result if t.status == st]
        return sorted(result, key=lambda t: t.entry_time)

    def quote(self, ticket_id, at=None, lost=False):
        ticket = self.get_ticket(ticket_id)
        spot = self.get_spot(ticket.spot_id)
        exit_time = ensure_aware(at) if at else utcnow()
        if ticket.permit_id:
            return 0.0
        vehicle = self.vehicles.get(ticket.plate)
        charging = bool(vehicle and vehicle.is_ev and spot.has_charger)
        return self.pricing.quote(spot.spot_type, ticket.entry_time, exit_time,
                                  lost=lost, charging=charging)

    def check_out(self, ticket_id=None, plate=None, at=None, lost=False,
                  payment_method="card", pay=True):
        if ticket_id:
            ticket = self.get_ticket(ticket_id)
        elif plate:
            ticket = self.active_ticket_for(plate)
            if ticket is None:
                raise NotFoundError(f"no active ticket for plate {plate}")
        else:
            raise ValidationError("ticket_id or plate is required")
        if not ticket.is_active:
            raise InvalidStateError("ticket is not active")
        exit_time = ensure_aware(at) if at else utcnow()
        if exit_time < ticket.entry_time:
            raise ValidationError("exit time is before entry time")
        amount = self.quote(ticket.id, at=exit_time, lost=lost)
        ticket.exit_time = exit_time
        ticket.amount_due = amount
        ticket.status = TicketStatus.LOST if lost else TicketStatus.CLOSED
        spot = self.get_spot(ticket.spot_id)
        spot.status = SpotStatus.AVAILABLE
        if ticket.reservation_id and ticket.reservation_id in self.reservations:
            self.reservations[ticket.reservation_id].status = ReservationStatus.COMPLETED
        payment = None
        if pay and amount > 0:
            payment = self.pay(ticket.id, amount, method=payment_method, at=exit_time)
        elif amount == 0:
            ticket.amount_paid = 0.0
        self.audit.record("check_out", "ticket", ticket.id, f"due={amount}")
        vehicle = self.vehicles.get(ticket.plate)
        if vehicle and vehicle.owner_email:
            self.outbox.enqueue(vehicle.owner_email, "Parking receipt",
                                f"Ticket {ticket.id}: {amount:.2f} {self.pricing.currency}.")
        return {"ticket": ticket, "amount_due": amount, "payment": payment,
                "spot_code": spot.code, "duration_hours": round(ticket.duration_hours(), 3)}

    def void_ticket(self, ticket_id):
        ticket = self.get_ticket(ticket_id)
        if not ticket.is_active:
            raise InvalidStateError("only an active ticket can be voided")
        ticket.status = TicketStatus.VOID
        ticket.exit_time = utcnow()
        self.get_spot(ticket.spot_id).status = SpotStatus.AVAILABLE
        self.audit.record("void", "ticket", ticket_id)
        return ticket

    # ---------- payments ----------
    def pay(self, ticket_id, amount, method="card", at=None, reference=""):
        ticket = self.get_ticket(ticket_id)
        amount = round_money(validate_positive(amount, "amount"))
        pm = PaymentMethod.from_value(method)
        payment = Payment(id=new_id("pay"), ticket_id=ticket_id, amount=amount,
                          method=pm, paid_at=ensure_aware(at) if at else utcnow(),
                          reference=reference)
        self.payments[payment.id] = payment
        ticket.amount_paid = round_money(ticket.amount_paid + amount)
        self.audit.record("pay", "payment", payment.id, f"{amount} for {ticket_id}")
        return payment

    def refund(self, payment_id):
        if payment_id not in self.payments:
            raise NotFoundError(f"payment not found: {payment_id}")
        payment = self.payments[payment_id]
        if payment.status == PaymentStatus.REFUNDED:
            raise PaymentError("payment already refunded")
        payment.status = PaymentStatus.REFUNDED
        ticket = self.tickets.get(payment.ticket_id)
        if ticket:
            ticket.amount_paid = round_money(max(0.0, ticket.amount_paid - payment.amount))
        self.audit.record("refund", "payment", payment_id)
        return payment

    def list_payments(self, ticket_id=None):
        result = list(self.payments.values())
        if ticket_id:
            result = [p for p in result if p.ticket_id == ticket_id]
        return sorted(result, key=lambda p: p.paid_at or utcnow())

    # ---------- search & reports ----------
    def search(self, query):
        q = str(query).strip().lower()
        if not q:
            return {"spots": [], "vehicles": [], "tickets": []}
        return {
            "spots": [s.to_dict() for s in self.spots.values()
                      if q in s.code.lower() or q in s.zone_id.lower()],
            "vehicles": [v.to_dict() for v in self.vehicles.values()
                         if q in v.plate.lower() or q in v.owner_name.lower()],
            "tickets": [t.to_dict() for t in self.tickets.values()
                        if q in t.id.lower() or q in t.plate.lower()],
        }

    def occupancy(self):
        return occupancy_report(list(self.spots.values()))

    def revenue(self):
        return revenue_report(list(self.payments.values()), list(self.tickets.values()))

    def summary(self):
        return {"facility": self.name, "occupancy": self.occupancy(),
                "revenue": self.revenue(),
                "tickets": ticket_summary(list(self.tickets.values())),
                "vehicles": len(self.vehicles), "permits": len(self.permits),
                "reservations": len(self.reservations)}

    def analytics(self, expected_arrivals=0, expected_departures=0):
        tickets = list(self.tickets.values())
        return {
            "peak_entry_hours": peak_entry_hours(tickets),
            "busiest_hour": busiest_hour(tickets),
            "entries_by_day": entries_by_day(tickets),
            "repeat_vehicles": repeat_vehicles(tickets),
            "revenue_by_spot": revenue_by_spot(tickets, self.spots),
            "average_stay_by_type": average_stay_by_type(tickets, self.spots),
            "forecast": forecast_occupancy(list(self.spots.values()),
                                           expected_arrivals, expected_departures),
        }

    def export_spots_csv(self):
        return spots_to_csv(self.list_spots())

    def export_tickets_csv(self):
        return tickets_to_csv(self.list_tickets())

    # ---------- persistence ----------
    def snapshot(self):
        return {
            "name": self.name,
            "pricing": self.pricing.to_dict(),
            "zones": [z.to_dict() for z in self.zones.values()],
            "spots": [s.to_dict() for s in self.spots.values()],
            "vehicles": [v.to_dict() for v in self.vehicles.values()],
            "tickets": [t.to_dict() for t in self.tickets.values()],
            "reservations": [r.to_dict() for r in self.reservations.values()],
            "permits": [p.to_dict() for p in self.permits.values()],
            "payments": [p.to_dict() for p in self.payments.values()],
            "audit": self.audit.to_list(),
            "notifications": self.outbox.to_list(),
        }

    @classmethod
    def from_snapshot(cls, data):
        system = cls.__new__(cls)
        system.name = data.get("name", "Central Parking")
        system.pricing = PricingPolicy.from_dict(data.get("pricing"))
        system.zones = {z["id"]: Zone.from_dict(z) for z in data.get("zones", [])}
        system.spots = {s["id"]: ParkingSpot.from_dict(s) for s in data.get("spots", [])}
        system.vehicles = {v["plate"]: Vehicle.from_dict(v) for v in data.get("vehicles", [])}
        system.tickets = {t["id"]: Ticket.from_dict(t) for t in data.get("tickets", [])}
        system.reservations = {r["id"]: Reservation.from_dict(r) for r in data.get("reservations", [])}
        system.permits = {p["id"]: Permit.from_dict(p) for p in data.get("permits", [])}
        system.payments = {p["id"]: Payment.from_dict(p) for p in data.get("payments", [])}
        system.audit = AuditLog.from_list(data.get("audit"))
        system.outbox = NotificationOutbox.from_list(data.get("notifications"))
        if "main" not in system.zones:
            system.zones["main"] = Zone(id="main", name="Main")
        return system

    def save(self, path):
        return JsonStore(path).save(self.snapshot())

    @classmethod
    def load(cls, path):
        return cls.from_snapshot(JsonStore(path).load())


def build_demo_system():
    """Deterministic demo facility used by the CLI and examples."""
    system = ParkingManagementSystem("Central Parking")
    system.add_zone("Basement", kind="basement", zone_id="basement")
    system.add_zone("Rooftop", kind="rooftop", zone_id="rooftop")
    system.add_spots_bulk("A", 20, zone_id="main", floor=0, spot_type="standard")
    system.add_spots_bulk("C", 10, zone_id="main", floor=0, spot_type="compact")
    system.add_spots_bulk("E", 6, zone_id="main", floor=1, spot_type="ev")
    system.add_spots_bulk("D", 4, zone_id="main", floor=0, spot_type="disabled")
    system.add_spots_bulk("M", 8, zone_id="basement", floor=-1, spot_type="motorcycle")
    system.add_spots_bulk("L", 6, zone_id="rooftop", floor=5, spot_type="large")
    return system

"""API-like interface: dict-in / dict-out facade over the service.

This mirrors a REST API without needing a web framework: ``handle``
takes a method, a path such as ``/spots`` or ``/tickets/<id>/checkout``
and a payload dict, and returns ``(status_code, body_dict)``.
"""
from .errors import NotFoundError, ParkingError, ValidationError
from .service import ParkingManagementSystem


class ParkingAPI:
    def __init__(self, system=None):
        self.system = system or ParkingManagementSystem()

    # -- routing -----------------------------------------------------
    def handle(self, method, path, payload=None, query=None):
        method = str(method).upper()
        payload = payload or {}
        query = query or {}
        parts = [p for p in str(path).strip("/").split("/") if p]
        try:
            return self._dispatch(method, parts, payload, query)
        except NotFoundError as exc:
            return 404, {"error": str(exc)}
        except ValidationError as exc:
            return 400, {"error": str(exc)}
        except ParkingError as exc:
            return 409, {"error": str(exc)}
        except (KeyError, ValueError) as exc:
            return 400, {"error": str(exc)}

    def _dispatch(self, method, parts, payload, query):
        s = self.system
        if parts == ["health"] and method == "GET":
            return 200, {"status": "ok", "facility": s.name}
        if parts == ["summary"] and method == "GET":
            return 200, s.summary()
        if parts == ["occupancy"] and method == "GET":
            return 200, s.occupancy()
        if parts == ["revenue"] and method == "GET":
            return 200, s.revenue()
        if parts == ["analytics"] and method == "GET":
            return 200, s.analytics()
        if parts == ["search"] and method == "GET":
            return 200, s.search(query.get("q", ""))
        if parts == ["zones"]:
            if method == "GET":
                return 200, {"zones": [z.to_dict() for z in s.list_zones()]}
            if method == "POST":
                zone = s.add_zone(payload["name"], kind=payload.get("kind", "outdoor"),
                                  description=payload.get("description", ""),
                                  zone_id=payload.get("id"))
                return 201, zone.to_dict()
        if parts == ["spots"]:
            if method == "GET":
                spots = s.list_spots(zone_id=query.get("zone_id"),
                                     spot_type=query.get("spot_type"),
                                     status=query.get("status"))
                return 200, {"spots": [sp.to_dict() for sp in spots]}
            if method == "POST":
                spot = s.add_spot(payload["code"], zone_id=payload.get("zone_id", "main"),
                                  floor=payload.get("floor", 0),
                                  spot_type=payload.get("spot_type", "standard"),
                                  has_charger=payload.get("has_charger", False))
                return 201, spot.to_dict()
        if len(parts) == 2 and parts[0] == "spots" and method == "GET":
            return 200, s.get_spot(parts[1]).to_dict()
        if parts == ["vehicles"]:
            if method == "GET":
                return 200, {"vehicles": [v.to_dict() for v in s.list_vehicles()]}
            if method == "POST":
                vehicle = s.register_vehicle(
                    payload["plate"], vehicle_type=payload.get("vehicle_type", "standard"),
                    owner_name=payload.get("owner_name", ""), owner_email=payload.get("owner_email", ""),
                    is_ev=payload.get("is_ev", False),
                    needs_accessible=payload.get("needs_accessible", False))
                return 201, vehicle.to_dict()
        if parts == ["check-in"] and method == "POST":
            ticket = s.check_in(payload["plate"], spot=payload.get("spot"),
                                at=payload.get("at"), reservation_id=payload.get("reservation_id"))
            return 201, ticket.to_dict()
        if parts == ["check-out"] and method == "POST":
            result = s.check_out(ticket_id=payload.get("ticket_id"), plate=payload.get("plate"),
                                 at=payload.get("at"), lost=payload.get("lost", False),
                                 payment_method=payload.get("payment_method", "card"))
            return 200, {"ticket": result["ticket"].to_dict(),
                         "amount_due": result["amount_due"],
                         "spot_code": result["spot_code"],
                         "duration_hours": result["duration_hours"]}
        if parts == ["tickets"] and method == "GET":
            return 200, {"tickets": [t.to_dict() for t in s.list_tickets(status=query.get("status"))]}
        if len(parts) == 2 and parts[0] == "tickets" and method == "GET":
            return 200, s.get_ticket(parts[1]).to_dict()
        if len(parts) == 3 and parts[0] == "tickets" and parts[2] == "quote" and method == "GET":
            return 200, {"ticket_id": parts[1], "amount": s.quote(parts[1], at=query.get("at"))}
        if parts == ["reservations"]:
            if method == "GET":
                return 200, {"reservations": [r.to_dict() for r in s.list_reservations()]}
            if method == "POST":
                r = s.reserve(payload["plate"], payload["start_time"], payload["end_time"],
                              spot=payload.get("spot"), owner_email=payload.get("owner_email", ""))
                return 201, r.to_dict()
        if len(parts) == 3 and parts[0] == "reservations" and parts[2] == "cancel" and method == "POST":
            return 200, s.cancel_reservation(parts[1]).to_dict()
        if parts == ["permits"]:
            if method == "GET":
                return 200, {"permits": [p.to_dict() for p in s.list_permits()]}
            if method == "POST":
                p = s.create_permit(payload["plate"], permit_type=payload.get("permit_type", "monthly"),
                                    valid_from=payload.get("valid_from"), days=payload.get("days"))
                return 201, p.to_dict()
        if parts == ["payments"] and method == "GET":
            return 200, {"payments": [p.to_dict() for p in s.list_payments()]}
        if parts == ["pricing"] and method == "GET":
            return 200, s.pricing.to_dict()
        return 404, {"error": f"no route for {method} /{'/'.join(parts)}"}

    # convenience wrappers
    def get(self, path, query=None):
        return self.handle("GET", path, query=query)

    def post(self, path, payload=None):
        return self.handle("POST", path, payload=payload)

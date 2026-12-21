"""Command-line interface.

Examples:
    python -m parking_system demo
    python -m parking_system init --db parking.json
    python -m parking_system --db parking.json add-spot A1 --type standard
    python -m parking_system --db parking.json check-in ABC123
    python -m parking_system --db parking.json check-out --plate ABC123
    python -m parking_system --db parking.json report
    python -m parking_system quote --type standard --hours 3
"""
import argparse
import json
import os
import sys
from datetime import timedelta

from .errors import ParkingError
from .pricing import PricingPolicy
from .service import ParkingManagementSystem, build_demo_system
from .utils import parse_datetime, utcnow


def _load(db):
    if db and os.path.exists(db):
        return ParkingManagementSystem.load(db)
    return build_demo_system()


def _save(system, db):
    if db:
        system.save(db)


def _print(data):
    print(json.dumps(data, indent=2, sort_keys=True, default=str))


def build_parser():
    parser = argparse.ArgumentParser(prog="parking", description="Parking Management System")
    parser.add_argument("--db", default=None, help="JSON database file")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("demo", help="run a self-contained demo scenario")
    sub.add_parser("init", help="create a demo facility database")
    sub.add_parser("report", help="print occupancy + revenue report")
    sub.add_parser("occupancy", help="print occupancy report")
    sub.add_parser("analytics", help="print analytics")
    sub.add_parser("list-spots", help="list spots")
    sub.add_parser("list-tickets", help="list tickets")

    p = sub.add_parser("add-spot", help="add a parking spot")
    p.add_argument("code")
    p.add_argument("--zone", default="main")
    p.add_argument("--floor", type=int, default=0)
    p.add_argument("--type", dest="spot_type", default="standard")

    p = sub.add_parser("add-zone", help="add a zone")
    p.add_argument("name")
    p.add_argument("--kind", default="outdoor")

    p = sub.add_parser("register", help="register a vehicle")
    p.add_argument("plate")
    p.add_argument("--type", dest="vehicle_type", default="standard")
    p.add_argument("--owner", default="")
    p.add_argument("--email", default="")

    p = sub.add_parser("check-in", help="check a vehicle in")
    p.add_argument("plate")
    p.add_argument("--spot", default=None)
    p.add_argument("--at", default=None, help="ISO datetime")

    p = sub.add_parser("check-out", help="check a vehicle out")
    p.add_argument("--plate", default=None)
    p.add_argument("--ticket", default=None)
    p.add_argument("--at", default=None)
    p.add_argument("--lost", action="store_true")
    p.add_argument("--method", default="card")

    p = sub.add_parser("reserve", help="reserve a spot")
    p.add_argument("plate")
    p.add_argument("--start", required=True)
    p.add_argument("--end", required=True)
    p.add_argument("--spot", default=None)

    p = sub.add_parser("permit", help="create a permit")
    p.add_argument("plate")
    p.add_argument("--type", dest="permit_type", default="monthly")
    p.add_argument("--days", type=int, default=None)

    p = sub.add_parser("quote", help="price quote for a stay length")
    p.add_argument("--type", dest="spot_type", default="standard")
    p.add_argument("--hours", type=float, default=1.0)
    p.add_argument("--lost", action="store_true")

    p = sub.add_parser("search", help="search spots/vehicles/tickets")
    p.add_argument("query")
    return parser


def run_demo():
    system = build_demo_system()
    start = utcnow().replace(minute=0, second=0, microsecond=0)
    system.register_vehicle("ABC123", owner_name="Alex Driver", owner_email="alex@example.com")
    system.register_vehicle("EV9999", vehicle_type="ev", owner_name="Eve Volt")
    t1 = system.check_in("ABC123", at=start)
    t2 = system.check_in("EV9999", at=start)
    permit = system.create_permit("PERM01", permit_type="monthly", valid_from=start)
    t3 = system.check_in("PERM01", at=start)
    r1 = system.check_out(ticket_id=t1.id, at=start + timedelta(hours=3))
    r2 = system.check_out(ticket_id=t2.id, at=start + timedelta(hours=2))
    r3 = system.check_out(ticket_id=t3.id, at=start + timedelta(hours=5))
    return {
        "facility": system.name,
        "checkouts": [
            {"plate": "ABC123", "spot": r1["spot_code"], "amount_due": r1["amount_due"]},
            {"plate": "EV9999", "spot": r2["spot_code"], "amount_due": r2["amount_due"]},
            {"plate": "PERM01", "spot": r3["spot_code"], "amount_due": r3["amount_due"],
             "permit": permit.id},
        ],
        "summary": system.summary(),
    }


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        if args.command == "demo":
            _print(run_demo())
            return 0
        if args.command == "quote":
            policy = PricingPolicy()
            entry = utcnow()
            _print(policy.breakdown(args.spot_type, entry,
                                    entry + timedelta(hours=args.hours), lost=args.lost))
            return 0
        system = _load(args.db)
        mutating = True
        if args.command == "init":
            system = build_demo_system()
            _print({"created": True, "db": args.db, "occupancy": system.occupancy()})
        elif args.command == "report":
            _print(system.summary()); mutating = False
        elif args.command == "occupancy":
            _print(system.occupancy()); mutating = False
        elif args.command == "analytics":
            _print(system.analytics()); mutating = False
        elif args.command == "list-spots":
            _print({"spots": [s.to_dict() for s in system.list_spots()]}); mutating = False
        elif args.command == "list-tickets":
            _print({"tickets": [t.to_dict() for t in system.list_tickets()]}); mutating = False
        elif args.command == "add-spot":
            _print(system.add_spot(args.code, zone_id=args.zone, floor=args.floor,
                                   spot_type=args.spot_type).to_dict())
        elif args.command == "add-zone":
            _print(system.add_zone(args.name, kind=args.kind).to_dict())
        elif args.command == "register":
            _print(system.register_vehicle(args.plate, vehicle_type=args.vehicle_type,
                                           owner_name=args.owner, owner_email=args.email).to_dict())
        elif args.command == "check-in":
            _print(system.check_in(args.plate, spot=args.spot, at=args.at).to_dict())
        elif args.command == "check-out":
            result = system.check_out(ticket_id=args.ticket, plate=args.plate, at=args.at,
                                      lost=args.lost, payment_method=args.method)
            _print({"ticket": result["ticket"].to_dict(), "amount_due": result["amount_due"],
                    "spot_code": result["spot_code"]})
        elif args.command == "reserve":
            _print(system.reserve(args.plate, parse_datetime(args.start),
                                  parse_datetime(args.end), spot=args.spot).to_dict())
        elif args.command == "permit":
            _print(system.create_permit(args.plate, permit_type=args.permit_type,
                                        days=args.days).to_dict())
        elif args.command == "search":
            _print(system.search(args.query)); mutating = False
        else:  # pragma: no cover
            return 2
        if mutating:
            _save(system, args.db)
        return 0
    except ParkingError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

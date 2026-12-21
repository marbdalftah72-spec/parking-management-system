"""Basic usage: build a facility, park, pay, report."""
import os
import sys
from datetime import datetime, timezone, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from parking_system import build_demo_system  # noqa: E402


def main():
    system = build_demo_system()
    start = datetime(2026, 1, 5, 9, 0, tzinfo=timezone.utc)
    system.register_vehicle("ABC123", owner_name="Alex Driver",
                            owner_email="alex@example.com")
    ticket = system.check_in("ABC123", at=start)
    print("parked at", system.get_spot(ticket.spot_id).code)
    result = system.check_out(ticket_id=ticket.id, at=start + timedelta(hours=3))
    print("amount due:", result["amount_due"])
    print("occupancy:", system.occupancy()["occupied"], "occupied")
    print("revenue:", system.revenue()["total_revenue"])


if __name__ == "__main__":
    main()

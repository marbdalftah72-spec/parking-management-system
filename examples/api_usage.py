"""API-like usage: reservations, permits, reports via ParkingAPI."""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from parking_system import ParkingAPI, build_demo_system  # noqa: E402


def main():
    api = ParkingAPI(build_demo_system())
    for method, path, payload in [
        ("GET", "/health", None),
        ("POST", "/permits", {"plate": "PERM01", "permit_type": "monthly"}),
        ("POST", "/reservations", {
            "plate": "XYZ789",
            "start_time": "2026-01-06T09:00:00+00:00",
            "end_time": "2026-01-06T13:00:00+00:00",
        }),
        ("GET", "/occupancy", None),
    ]:
        status, body = api.handle(method, path, payload)
        print(method, path, status, json.dumps(body)[:160])


if __name__ == "__main__":
    main()

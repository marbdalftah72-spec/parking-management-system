import os
import tempfile
import unittest
from datetime import datetime, timezone, timedelta

from parking_system import ParkingAPI, ParkingManagementSystem, build_demo_system
from parking_system.cli import main as cli_main, run_demo

T0 = datetime(2026, 1, 5, 9, 0, tzinfo=timezone.utc)


def seeded():
    s = ParkingManagementSystem("Test Lot")
    s.add_spots_bulk("A", 5, spot_type="standard")
    s.add_spots_bulk("E", 2, spot_type="ev")
    return s


class ApiTests(unittest.TestCase):
    def test_health(self):
        status, body = ParkingAPI(seeded()).get("/health")
        self.assertEqual(status, 200)
        self.assertEqual(body["status"], "ok")

    def test_create_spot_via_api(self):
        api = ParkingAPI(seeded())
        status, body = api.post("/spots", {"code": "B1", "spot_type": "compact"})
        self.assertEqual(status, 201)
        self.assertEqual(body["code"], "B1")

    def test_check_in_out_via_api(self):
        api = ParkingAPI(seeded())
        status, ticket = api.post("/check-in", {"plate": "ABC123", "at": T0.isoformat()})
        self.assertEqual(status, 201)
        status, result = api.post("/check-out", {
            "ticket_id": ticket["id"], "at": (T0 + timedelta(hours=2)).isoformat()})
        self.assertEqual(status, 200)
        self.assertEqual(result["amount_due"], 6.0)

    def test_unknown_route_404(self):
        status, _ = ParkingAPI(seeded()).get("/nope")
        self.assertEqual(status, 404)

    def test_validation_error_400(self):
        status, body = ParkingAPI(seeded()).post("/vehicles", {"plate": "A"})
        self.assertEqual(status, 400)
        self.assertIn("error", body)

    def test_conflict_409(self):
        api = ParkingAPI(seeded())
        api.post("/spots", {"code": "B1"})
        status, _ = api.post("/spots", {"code": "B1"})
        self.assertEqual(status, 409)

    def test_reservation_and_permit_via_api(self):
        api = ParkingAPI(seeded())
        status, r = api.post("/reservations", {
            "plate": "ABC123", "start_time": T0.isoformat(),
            "end_time": (T0 + timedelta(hours=3)).isoformat()})
        self.assertEqual(status, 201)
        status, cancelled = api.post(f"/reservations/{r['id']}/cancel")
        self.assertEqual(cancelled["status"], "cancelled")
        status, permit = api.post("/permits", {"plate": "PERM01", "permit_type": "weekly"})
        self.assertEqual(status, 201)
        self.assertEqual(permit["price"], 70.0)

    def test_summary_and_pricing_endpoints(self):
        api = ParkingAPI(seeded())
        self.assertEqual(api.get("/summary")[0], 200)
        self.assertEqual(api.get("/pricing")[1]["currency"], "USD")
        self.assertEqual(api.get("/occupancy")[1]["total_spots"], 7)


class ReportAnalyticsTests(unittest.TestCase):
    def _with_activity(self):
        s = seeded()
        s.check_in("ABC123", at=T0)
        s.check_out(plate="ABC123", at=T0 + timedelta(hours=2))
        s.check_in("ABC123", at=T0 + timedelta(hours=3))
        s.check_out(plate="ABC123", at=T0 + timedelta(hours=4))
        s.check_in("XYZ789", at=T0)
        return s

    def test_occupancy_report(self):
        report = self._with_activity().occupancy()
        self.assertEqual(report["occupied"], 1)
        self.assertEqual(report["by_type"]["standard"]["total"], 5)

    def test_revenue_report(self):
        report = self._with_activity().revenue()
        self.assertEqual(report["total_revenue"], 9.0)
        self.assertEqual(report["payment_count"], 2)
        self.assertEqual(report["by_method"]["card"], 9.0)

    def test_analytics(self):
        data = self._with_activity().analytics(expected_arrivals=2, expected_departures=1)
        self.assertEqual(data["busiest_hour"]["hour"], 9)
        self.assertEqual(data["repeat_vehicles"][0]["plate"], "ABC123")
        self.assertEqual(data["forecast"]["projected_occupied"], 2)
        self.assertEqual(len(data["peak_entry_hours"]), 24)

    def test_csv_exports(self):
        s = self._with_activity()
        self.assertIn("code", s.export_spots_csv().splitlines()[0])
        self.assertGreaterEqual(len(s.export_tickets_csv().splitlines()), 4)

    def test_audit_and_notifications(self):
        s = seeded()
        s.register_vehicle("ABC123", owner_email="alex@example.com")
        s.check_in("ABC123", at=T0)
        s.check_out(plate="ABC123", at=T0 + timedelta(hours=1))
        self.assertGreater(len(s.audit.entries), 3)
        self.assertEqual(len(s.outbox.pending()), 1)
        drained = s.outbox.drain()
        self.assertEqual(len(drained), 1)
        self.assertEqual(len(s.outbox.pending()), 0)


class PersistenceCliTests(unittest.TestCase):
    def test_save_and_load_round_trip(self):
        s = seeded()
        s.check_in("ABC123", at=T0)
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "parking.json")
            s.save(path)
            restored = ParkingManagementSystem.load(path)
        self.assertEqual(restored.occupancy()["occupied"], 1)
        self.assertIsNotNone(restored.active_ticket_for("ABC123"))
        result = restored.check_out(plate="ABC123", at=T0 + timedelta(hours=2))
        self.assertEqual(result["amount_due"], 6.0)

    def test_snapshot_round_trip(self):
        s = build_demo_system()
        restored = ParkingManagementSystem.from_snapshot(s.snapshot())
        self.assertEqual(restored.occupancy()["total_spots"], 54)

    def test_cli_demo_and_quote(self):
        self.assertEqual(cli_main(["demo"]), 0)
        self.assertEqual(cli_main(["quote", "--type", "standard", "--hours", "3"]), 0)

    def test_cli_db_flow(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = os.path.join(tmp, "db.json")
            self.assertEqual(cli_main(["--db", db, "init"]), 0)
            self.assertEqual(cli_main(["--db", db, "check-in", "ABC123"]), 0)
            self.assertEqual(cli_main(["--db", db, "report"]), 0)
            self.assertEqual(cli_main(["--db", db, "check-out", "--plate", "ABC123"]), 0)
            self.assertEqual(cli_main(["--db", db, "check-out", "--plate", "ABC123"]), 1)

    def test_run_demo_amounts(self):
        demo = run_demo()
        amounts = {c["plate"]: c["amount_due"] for c in demo["checkouts"]}
        self.assertEqual(amounts["ABC123"], 9.0)
        self.assertEqual(amounts["EV9999"], 9.0)
        self.assertEqual(amounts["PERM01"], 0.0)


if __name__ == "__main__":
    unittest.main()

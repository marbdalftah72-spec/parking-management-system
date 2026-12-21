import unittest
from datetime import datetime, timezone, timedelta

from parking_system import ParkingManagementSystem, build_demo_system
from parking_system.errors import (DuplicateError, InvalidStateError,
                                   NotFoundError, SpotUnavailableError,
                                   ValidationError)

T0 = datetime(2026, 1, 5, 9, 0, tzinfo=timezone.utc)


def small_system():
    s = ParkingManagementSystem("Test Lot")
    s.add_spots_bulk("A", 3, spot_type="standard")
    s.add_spots_bulk("C", 2, spot_type="compact")
    s.add_spots_bulk("E", 1, spot_type="ev")
    s.add_spots_bulk("L", 1, spot_type="large")
    s.add_spots_bulk("M", 1, spot_type="motorcycle")
    s.add_spots_bulk("D", 1, spot_type="disabled")
    return s


class SpotAndZoneTests(unittest.TestCase):
    def test_add_and_get_spot_by_code(self):
        s = small_system()
        self.assertEqual(s.get_spot("A1").code, "A1")

    def test_duplicate_spot_code_rejected(self):
        s = small_system()
        with self.assertRaises(DuplicateError):
            s.add_spot("A1")

    def test_unknown_zone_rejected(self):
        s = small_system()
        with self.assertRaises(NotFoundError):
            s.add_spot("Z9", zone_id="nope")

    def test_add_zone_and_duplicate(self):
        s = small_system()
        zone = s.add_zone("North Wing", kind="indoor")
        self.assertEqual(zone.id, "north-wing")
        with self.assertRaises(DuplicateError):
            s.add_zone("North Wing", kind="indoor")

    def test_list_spots_filters(self):
        s = small_system()
        self.assertEqual(len(s.list_spots(spot_type="compact")), 2)
        self.assertEqual(len(s.available_spots()), 9)

    def test_maintenance_toggle(self):
        s = small_system()
        s.set_spot_maintenance("A1", True)
        self.assertEqual(len(s.available_spots()), 8)
        s.set_spot_maintenance("A1", False)
        self.assertEqual(len(s.available_spots()), 9)

    def test_remove_occupied_spot_rejected(self):
        s = small_system()
        s.check_in("ABC123", spot="A1", at=T0)
        with self.assertRaises(InvalidStateError):
            s.remove_spot("A1")

    def test_demo_system_size(self):
        s = build_demo_system()
        self.assertEqual(s.occupancy()["total_spots"], 54)


class CheckInOutTests(unittest.TestCase):
    def test_check_in_assigns_standard_spot(self):
        s = small_system()
        ticket = s.check_in("ABC123", at=T0)
        self.assertEqual(s.get_spot(ticket.spot_id).spot_type.value, "standard")
        self.assertEqual(s.occupancy()["occupied"], 1)

    def test_compact_vehicle_gets_compact_spot(self):
        s = small_system()
        s.register_vehicle("SMALL1", vehicle_type="compact")
        ticket = s.check_in("SMALL1", at=T0)
        self.assertEqual(s.get_spot(ticket.spot_id).code, "C1")

    def test_ev_vehicle_gets_ev_spot(self):
        s = small_system()
        s.register_vehicle("EV1000", vehicle_type="ev")
        ticket = s.check_in("EV1000", at=T0)
        self.assertEqual(s.get_spot(ticket.spot_id).code, "E1")

    def test_large_vehicle_only_large_spot(self):
        s = small_system()
        s.register_vehicle("BIG100", vehicle_type="large")
        ticket = s.check_in("BIG100", at=T0)
        self.assertEqual(s.get_spot(ticket.spot_id).code, "L1")
        s.register_vehicle("BIG200", vehicle_type="large")
        with self.assertRaises(SpotUnavailableError):
            s.check_in("BIG200", at=T0)

    def test_accessible_vehicle_gets_disabled_spot(self):
        s = small_system()
        s.register_vehicle("ACC100", needs_accessible=True)
        ticket = s.check_in("ACC100", at=T0)
        self.assertEqual(s.get_spot(ticket.spot_id).code, "D1")

    def test_double_check_in_rejected(self):
        s = small_system()
        s.check_in("ABC123", at=T0)
        with self.assertRaises(InvalidStateError):
            s.check_in("ABC123", at=T0)

    def test_check_out_charges_and_frees_spot(self):
        s = small_system()
        ticket = s.check_in("ABC123", at=T0)
        result = s.check_out(ticket_id=ticket.id, at=T0 + timedelta(hours=3))
        self.assertEqual(result["amount_due"], 9.0)
        self.assertEqual(result["ticket"].amount_paid, 9.0)
        self.assertEqual(s.occupancy()["occupied"], 0)

    def test_check_out_by_plate(self):
        s = small_system()
        s.check_in("ABC123", at=T0)
        result = s.check_out(plate="ABC123", at=T0 + timedelta(hours=1))
        self.assertEqual(result["amount_due"], 3.0)

    def test_grace_period_checkout_free(self):
        s = small_system()
        s.check_in("ABC123", at=T0)
        result = s.check_out(plate="ABC123", at=T0 + timedelta(minutes=10))
        self.assertEqual(result["amount_due"], 0.0)

    def test_lost_ticket_checkout(self):
        s = small_system()
        s.check_in("ABC123", at=T0)
        result = s.check_out(plate="ABC123", at=T0 + timedelta(hours=1), lost=True)
        self.assertEqual(result["amount_due"], 50.0)
        self.assertEqual(result["ticket"].status.value, "lost")

    def test_checkout_unknown_plate(self):
        s = small_system()
        with self.assertRaises(NotFoundError):
            s.check_out(plate="NOPE99", at=T0)

    def test_checkout_before_entry_rejected(self):
        s = small_system()
        s.check_in("ABC123", at=T0)
        with self.assertRaises(ValidationError):
            s.check_out(plate="ABC123", at=T0 - timedelta(hours=1))

    def test_void_ticket_frees_spot(self):
        s = small_system()
        ticket = s.check_in("ABC123", at=T0)
        s.void_ticket(ticket.id)
        self.assertEqual(s.occupancy()["occupied"], 0)

    def test_incompatible_explicit_spot_rejected(self):
        s = small_system()
        s.register_vehicle("BIG100", vehicle_type="large")
        with self.assertRaises(SpotUnavailableError):
            s.check_in("BIG100", spot="C1", at=T0)


class PermitReservationPaymentTests(unittest.TestCase):
    def test_permit_holder_parks_free(self):
        s = small_system()
        s.create_permit("PERM01", permit_type="monthly", valid_from=T0)
        s.check_in("PERM01", at=T0)
        result = s.check_out(plate="PERM01", at=T0 + timedelta(hours=5))
        self.assertEqual(result["amount_due"], 0.0)

    def test_expired_permit_not_active(self):
        s = small_system()
        s.create_permit("PERM01", permit_type="daily", valid_from=T0)
        self.assertIsNone(s.active_permit_for("PERM01", at=T0 + timedelta(days=3)))

    def test_revoke_permit(self):
        s = small_system()
        permit = s.create_permit("PERM01", valid_from=T0)
        s.revoke_permit(permit.id)
        self.assertIsNone(s.active_permit_for("PERM01", at=T0))

    def test_reservation_and_check_in_with_it(self):
        s = small_system()
        r = s.reserve("ABC123", T0, T0 + timedelta(hours=4), spot="A2")
        ticket = s.check_in("ABC123", at=T0, reservation_id=r.id)
        self.assertEqual(s.get_spot(ticket.spot_id).code, "A2")
        s.check_out(plate="ABC123", at=T0 + timedelta(hours=2))
        self.assertEqual(s.get_reservation(r.id).status.value, "completed")

    def test_reservation_conflict_rejected(self):
        s = small_system()
        s.reserve("ABC123", T0, T0 + timedelta(hours=4), spot="A2")
        with self.assertRaises(Exception):
            s.reserve("XYZ789", T0 + timedelta(hours=1), T0 + timedelta(hours=3), spot="A2")

    def test_reservation_non_overlapping_ok(self):
        s = small_system()
        s.reserve("ABC123", T0, T0 + timedelta(hours=2), spot="A2")
        r2 = s.reserve("XYZ789", T0 + timedelta(hours=2), T0 + timedelta(hours=4), spot="A2")
        self.assertIsNotNone(r2.id)

    def test_cancel_reservation_frees_window(self):
        s = small_system()
        r = s.reserve("ABC123", T0, T0 + timedelta(hours=4), spot="A2")
        s.cancel_reservation(r.id)
        r2 = s.reserve("XYZ789", T0, T0 + timedelta(hours=4), spot="A2")
        self.assertIsNotNone(r2.id)

    def test_reservation_bad_window(self):
        s = small_system()
        with self.assertRaises(ValidationError):
            s.reserve("ABC123", T0, T0)

    def test_expire_reservations(self):
        s = small_system()
        s.reserve("ABC123", T0, T0 + timedelta(hours=2), spot="A2")
        expired = s.expire_reservations(at=T0 + timedelta(hours=3))
        self.assertEqual(len(expired), 1)

    def test_partial_payment_and_refund(self):
        s = small_system()
        ticket = s.check_in("ABC123", at=T0)
        result = s.check_out(ticket_id=ticket.id, at=T0 + timedelta(hours=2), pay=False)
        self.assertEqual(result["amount_due"], 6.0)
        payment = s.pay(ticket.id, 6.0, method="cash")
        self.assertEqual(s.get_ticket(ticket.id).balance, 0.0)
        s.refund(payment.id)
        self.assertEqual(s.get_ticket(ticket.id).balance, 6.0)
        self.assertEqual(s.revenue()["total_revenue"], 0.0)

    def test_search(self):
        s = small_system()
        s.register_vehicle("ABC123", owner_name="Alex Driver")
        found = s.search("alex")
        self.assertEqual(len(found["vehicles"]), 1)
        self.assertEqual(len(s.search("A1")["spots"]), 1)


if __name__ == "__main__":
    unittest.main()

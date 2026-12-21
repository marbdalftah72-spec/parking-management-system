import unittest
from datetime import datetime, timezone, timedelta

from parking_system.pricing import PricingPolicy
from parking_system.enums import SpotType
from parking_system.validation import validate_plate, validate_email, validate_code
from parking_system.errors import ValidationError
from parking_system.utils import ceil_hours, normalize_plate, parse_datetime

T0 = datetime(2026, 1, 5, 9, 0, tzinfo=timezone.utc)  # Monday


class PricingTests(unittest.TestCase):
    def setUp(self):
        self.policy = PricingPolicy()

    def test_grace_period_free(self):
        self.assertEqual(self.policy.quote("standard", T0, T0 + timedelta(minutes=15)), 0.0)

    def test_one_hour_standard(self):
        self.assertEqual(self.policy.quote("standard", T0, T0 + timedelta(hours=1)), 3.0)

    def test_partial_hour_rounds_up(self):
        self.assertEqual(self.policy.quote("standard", T0, T0 + timedelta(minutes=61)), 6.0)

    def test_three_hours(self):
        self.assertEqual(self.policy.quote(SpotType.STANDARD, T0, T0 + timedelta(hours=3)), 9.0)

    def test_daily_cap(self):
        self.assertEqual(self.policy.quote("standard", T0, T0 + timedelta(hours=20)), 24.0)

    def test_two_days(self):
        self.assertEqual(self.policy.quote("standard", T0, T0 + timedelta(days=2)), 48.0)

    def test_day_plus_hours_capped_remainder(self):
        self.assertEqual(self.policy.quote("standard", T0, T0 + timedelta(days=1, hours=3)), 33.0)

    def test_lost_ticket_fee(self):
        self.assertEqual(self.policy.quote("standard", T0, T0 + timedelta(hours=1), lost=True), 50.0)

    def test_ev_charging_surcharge(self):
        self.assertEqual(self.policy.quote("ev", T0, T0 + timedelta(hours=2), charging=True), 9.0)

    def test_motorcycle_rate(self):
        self.assertEqual(self.policy.quote("motorcycle", T0, T0 + timedelta(hours=4)), 4.0)

    def test_disabled_rate(self):
        self.assertEqual(self.policy.quote("disabled", T0, T0 + timedelta(hours=2)), 3.0)

    def test_exit_before_entry_rejected(self):
        with self.assertRaises(ValueError):
            self.policy.quote("standard", T0, T0 - timedelta(hours=1))

    def test_breakdown_fields(self):
        b = self.policy.breakdown("large", T0, T0 + timedelta(hours=2))
        self.assertEqual(b["hourly_rate"], 4.5)
        self.assertEqual(b["total"], 9.0)
        self.assertEqual(b["currency"], "USD")

    def test_permit_prices(self):
        self.assertEqual(self.policy.permit_price("monthly"), 200.0)
        self.assertEqual(self.policy.permit_price("staff"), 0.0)

    def test_policy_round_trip(self):
        restored = PricingPolicy.from_dict(self.policy.to_dict())
        self.assertEqual(restored.quote("standard", T0, T0 + timedelta(hours=2)), 6.0)

    def test_weekend_multiplier(self):
        policy = PricingPolicy(weekend_multiplier=2.0)
        saturday = datetime(2026, 1, 3, 9, 0, tzinfo=timezone.utc)
        self.assertEqual(policy.quote("standard", saturday, saturday + timedelta(hours=1)), 6.0)


class ValidationTests(unittest.TestCase):
    def test_plate_normalized(self):
        self.assertEqual(validate_plate("ab-c 123"), "ABC123")

    def test_plate_too_short(self):
        with self.assertRaises(ValidationError):
            validate_plate("A")

    def test_plate_empty(self):
        with self.assertRaises(ValidationError):
            validate_plate("  ")

    def test_email_valid(self):
        self.assertEqual(validate_email("Alex@Example.COM"), "alex@example.com")

    def test_email_invalid(self):
        with self.assertRaises(ValidationError):
            validate_email("not-an-email")

    def test_code_valid_and_invalid(self):
        self.assertEqual(validate_code("A-1"), "A-1")
        with self.assertRaises(ValidationError):
            validate_code("bad code!")

    def test_ceil_hours(self):
        self.assertEqual(ceil_hours(timedelta(minutes=1)), 1)
        self.assertEqual(ceil_hours(timedelta(hours=2)), 2)
        self.assertEqual(ceil_hours(timedelta(0)), 0)

    def test_normalize_and_parse(self):
        self.assertEqual(normalize_plate("xy-99"), "XY99")
        parsed = parse_datetime("2026-01-05T09:00:00Z")
        self.assertEqual(parsed.hour, 9)
        self.assertIsNotNone(parsed.tzinfo)


if __name__ == "__main__":
    unittest.main()

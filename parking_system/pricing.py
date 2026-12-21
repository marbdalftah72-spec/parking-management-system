"""Pricing engine: hourly rates, grace period, daily cap, surcharges."""
from dataclasses import dataclass, field
from datetime import timedelta
from .enums import SpotType
from .utils import ceil_hours, round_money

DEFAULT_RATES = {
    SpotType.COMPACT: 2.0,
    SpotType.STANDARD: 3.0,
    SpotType.LARGE: 4.5,
    SpotType.EV: 3.5,
    SpotType.DISABLED: 1.5,
    SpotType.MOTORCYCLE: 1.0,
}


@dataclass
class PricingPolicy:
    rates: dict = field(default_factory=lambda: dict(DEFAULT_RATES))
    grace_minutes: int = 15
    daily_cap_multiplier: float = 8.0
    lost_ticket_fee: float = 50.0
    ev_charging_fee_per_hour: float = 1.0
    weekend_multiplier: float = 1.0
    reservation_fee: float = 2.0
    currency: str = "USD"

    def rate_for(self, spot_type):
        spot_type = SpotType.from_value(spot_type)
        return float(self.rates.get(spot_type, 3.0))

    def daily_cap(self, spot_type):
        return round_money(self.rate_for(spot_type) * self.daily_cap_multiplier)

    def quote(self, spot_type, entry, exit_time, lost=False, charging=False):
        if exit_time < entry:
            raise ValueError("exit_time must not be before entry")
        if lost:
            return round_money(self.lost_ticket_fee)
        duration = exit_time - entry
        if duration <= timedelta(minutes=self.grace_minutes):
            return 0.0
        rate = self.rate_for(spot_type)
        if entry.weekday() >= 5:
            rate *= self.weekend_multiplier
        total_days = duration.days
        remainder = duration - timedelta(days=total_days)
        amount = total_days * self.daily_cap(spot_type)
        remainder_amount = ceil_hours(remainder) * rate
        amount += min(remainder_amount, self.daily_cap(spot_type))
        if charging:
            amount += ceil_hours(duration) * self.ev_charging_fee_per_hour
        return round_money(amount)

    def breakdown(self, spot_type, entry, exit_time, lost=False, charging=False):
        total = self.quote(spot_type, entry, exit_time, lost=lost, charging=charging)
        hours = ceil_hours(exit_time - entry)
        return {
            "spot_type": SpotType.from_value(spot_type).value,
            "hourly_rate": self.rate_for(spot_type),
            "billable_hours": hours,
            "grace_minutes": self.grace_minutes,
            "daily_cap": self.daily_cap(spot_type),
            "lost_ticket": lost,
            "charging": charging,
            "total": total,
            "currency": self.currency,
        }

    def permit_price(self, permit_type):
        prices = {"daily": 15.0, "weekly": 70.0, "monthly": 200.0,
                  "annual": 1800.0, "staff": 0.0, "visitor": 10.0}
        key = permit_type.value if hasattr(permit_type, "value") else str(permit_type)
        return prices.get(key, 0.0)

    def to_dict(self):
        return {"rates": {k.value: v for k, v in self.rates.items()},
                "grace_minutes": self.grace_minutes,
                "daily_cap_multiplier": self.daily_cap_multiplier,
                "lost_ticket_fee": self.lost_ticket_fee,
                "ev_charging_fee_per_hour": self.ev_charging_fee_per_hour,
                "weekend_multiplier": self.weekend_multiplier,
                "reservation_fee": self.reservation_fee, "currency": self.currency}

    @classmethod
    def from_dict(cls, d):
        if not d:
            return cls()
        rates = {SpotType(k): float(v) for k, v in d.get("rates", {}).items()} or dict(DEFAULT_RATES)
        return cls(rates=rates, grace_minutes=int(d.get("grace_minutes", 15)),
                   daily_cap_multiplier=float(d.get("daily_cap_multiplier", 8.0)),
                   lost_ticket_fee=float(d.get("lost_ticket_fee", 50.0)),
                   ev_charging_fee_per_hour=float(d.get("ev_charging_fee_per_hour", 1.0)),
                   weekend_multiplier=float(d.get("weekend_multiplier", 1.0)),
                   reservation_fee=float(d.get("reservation_fee", 2.0)),
                   currency=d.get("currency", "USD"))

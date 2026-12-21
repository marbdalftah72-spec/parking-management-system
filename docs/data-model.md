# Data model

All entities serialize to JSON-compatible dicts; a full snapshot is
`{name, pricing, zones, spots, vehicles, tickets, reservations, permits,
payments, audit, notifications}` wrapped by the store as
`{schema_version, data}`.

## Zone
`id`, `name`, `kind` (`indoor`/`outdoor`/`rooftop`/`basement`), `description`.

## ParkingSpot
`id`, `code` (unique, e.g. `A12`), `zone_id`, `floor`, `spot_type`
(`compact`/`standard`/`large`/`ev`/`disabled`/`motorcycle`), `status`
(`available`/`occupied`/`reserved`/`maintenance`), `has_charger`, `notes`.

## Vehicle
`plate` (normalized: upper-case alphanumerics), `vehicle_type`,
`owner_name`, `owner_email`, `color`, `make`, `model`, `is_ev`,
`needs_accessible`.

## Ticket
`id`, `plate`, `spot_id`, `entry_time`, `exit_time`, `status`
(`active`/`closed`/`lost`/`void`), `amount_due`, `amount_paid`,
`permit_id`, `reservation_id`. Derived: `balance`, `duration_hours()`.

## Reservation
`id`, `plate`, `spot_id`, `start_time`, `end_time`, `status`
(`pending`/`confirmed`/`cancelled`/`completed`/`expired`/`no_show`),
`created_at`, `owner_email`.

## Permit
`id`, `plate`, `permit_type`
(`daily`/`weekly`/`monthly`/`annual`/`staff`/`visitor`), `valid_from`,
`valid_until`, `owner_name`, `price`, `active`.

## Payment
`id`, `ticket_id`, `amount`, `method`
(`cash`/`card`/`wallet`/`transfer`/`permit`), `status`
(`pending`/`paid`/`refunded`/`failed`), `paid_at`, `reference`.

## Pricing policy
`rates` per spot type, `grace_minutes`, `daily_cap_multiplier`,
`lost_ticket_fee`, `ev_charging_fee_per_hour`, `weekend_multiplier`,
`reservation_fee`, `currency`. Charge rule: free inside the grace
period; otherwise whole hours rounded up, capped per 24-hour day;
charging adds a per-hour fee; a lost ticket is a flat fee; a valid
permit at entry makes the stay free.

# Architecture

## Layers

1. **Domain primitives** — `enums`, `errors`, `validation`, `utils`.
   No state; every other module may depend on them.
2. **Models** — dataclasses in `models.py` with `to_dict` / `from_dict`
   round-trips. Models hold data and tiny derived properties only.
3. **Engines** — `pricing` (rates, grace period, daily cap, surcharges)
   and `allocation` (vehicle/spot compatibility, best-fit ranking) are
   pure functions over models, so they are trivial to test.
4. **Service facade** — `ParkingManagementSystem` owns all collections
   (zones, spots, vehicles, tickets, reservations, permits, payments),
   enforces cross-entity invariants (a vehicle cannot be parked twice,
   a reserved window cannot overlap, an occupied spot cannot be removed),
   writes audit entries and queues notifications.
5. **Reporting** — `reports` and `analytics` read collections and return
   plain dicts / CSV text; they never mutate state.
6. **Interfaces** — `api.ParkingAPI` (REST-like routing returning
   `(status, body)`) and `cli.main` (argparse) are thin adapters over the
   service. Swapping in a real web framework only requires translating
   HTTP requests into `ParkingAPI.handle(...)` calls.
7. **Persistence** — `persistence.JsonStore` writes snapshots atomically
   (temp file + rename) with a schema version; the service converts to
   and from snapshots.

## Key invariants

- A spot is in exactly one status: available, occupied, reserved,
  maintenance.
- At most one active ticket per plate.
- Confirmed reservations for one spot never overlap in time.
- Permit holders with a valid permit at entry are charged 0.
- Payments adjust `ticket.amount_paid`; refunds reverse them.
- Money is rounded to cents; times are timezone-aware UTC (naive
  datetimes are interpreted as UTC).

## Allocation policy

Best-fit first: a compact vehicle prefers a compact spot, an EV prefers a
charging spot, an accessible-needs vehicle prefers an accessible spot,
and a large vehicle only fits a large spot. Ties break by lowest floor,
then natural spot-code order. Callers may override with an explicit spot,
preferred zone or preferred floor.

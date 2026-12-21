# API reference

`ParkingAPI.handle(method, path, payload=None, query=None)` returns
`(status_code, body_dict)`. Convenience wrappers: `api.get(path, query)`,
`api.post(path, payload)`.

| Method | Path | Body / query | Success |
| --- | --- | --- | --- |
| GET | `/health` | — | 200 status |
| GET | `/summary` | — | 200 occupancy + revenue + tickets |
| GET | `/occupancy` | — | 200 occupancy report |
| GET | `/revenue` | — | 200 revenue report |
| GET | `/analytics` | — | 200 analytics |
| GET | `/search` | `?q=text` | 200 matches |
| GET | `/zones` | — | 200 list |
| POST | `/zones` | `{name, kind?, id?}` | 201 zone |
| GET | `/spots` | `?zone_id=&spot_type=&status=` | 200 list |
| POST | `/spots` | `{code, zone_id?, floor?, spot_type?}` | 201 spot |
| GET | `/spots/<code-or-id>` | — | 200 spot |
| GET | `/vehicles` | — | 200 list |
| POST | `/vehicles` | `{plate, vehicle_type?, owner_name?, owner_email?}` | 201 vehicle |
| POST | `/check-in` | `{plate, spot?, at?, reservation_id?}` | 201 ticket |
| POST | `/check-out` | `{ticket_id? , plate?, at?, lost?, payment_method?}` | 200 receipt |
| GET | `/tickets` | `?status=` | 200 list |
| GET | `/tickets/<id>` | — | 200 ticket |
| GET | `/tickets/<id>/quote` | `?at=` | 200 amount |
| GET | `/reservations` | — | 200 list |
| POST | `/reservations` | `{plate, start_time, end_time, spot?}` | 201 reservation |
| POST | `/reservations/<id>/cancel` | — | 200 reservation |
| GET | `/permits` | — | 200 list |
| POST | `/permits` | `{plate, permit_type?, valid_from?, days?}` | 201 permit |
| GET | `/payments` | — | 200 list |
| GET | `/pricing` | — | 200 policy |

## Errors

- `400 {"error": ...}` — validation failures and malformed payloads.
- `404 {"error": ...}` — unknown route or missing entity.
- `409 {"error": ...}` — conflicts: duplicate codes, unavailable or
  incompatible spots, overlapping reservations, invalid state changes.

## Service methods (direct Python use)

Zones/spots: `add_zone`, `add_spot`, `add_spots_bulk`, `get_spot`,
`list_spots`, `available_spots`, `set_spot_maintenance`, `remove_spot`.
Vehicles: `register_vehicle`, `get_vehicle`, `list_vehicles`.
Flow: `check_in`, `check_out`, `quote`, `void_ticket`, `active_ticket_for`.
Reservations: `reserve`, `cancel_reservation`, `list_reservations`,
`expire_reservations`. Permits: `create_permit`, `active_permit_for`,
`revoke_permit`, `list_permits`. Payments: `pay`, `refund`, `list_payments`.
Insight: `search`, `occupancy`, `revenue`, `summary`, `analytics`,
`export_spots_csv`, `export_tickets_csv`. Persistence: `snapshot`,
`from_snapshot`, `save`, `load`.

# Parking Management System

Author: Ammar — AI Engineer

A runnable parking facility platform written in **Python 3.10+
standard library only** — no third-party dependencies. It models zones,
floors and typed spots; vehicles; check-in / check-out tickets; advance
reservations; permits; payments and refunds; pricing with grace periods,
daily caps, EV-charging surcharges and lost-ticket fees; occupancy and
revenue reporting; analytics; an audit log; a notification outbox; JSON
persistence; a command-line interface; and an API-like dict-in/dict-out
facade that mirrors a REST API.

## Quick start

```bash
python3 -m parking_system demo
python3 -m parking_system quote --type standard --hours 3
python3 -m parking_system --db parking.json init
python3 -m parking_system --db parking.json check-in ABC123
python3 -m parking_system --db parking.json report
python3 -m parking_system --db parking.json check-out --plate ABC123
```

## Library usage

```python
from datetime import datetime, timezone, timedelta
from parking_system import build_demo_system

system = build_demo_system()                 # 54 spots, 3 zones
start = datetime(2026, 1, 5, 9, 0, tzinfo=timezone.utc)
ticket = system.check_in("ABC123", at=start) # best-fit spot is chosen
result = system.check_out(ticket_id=ticket.id, at=start + timedelta(hours=3))
print(result["amount_due"])                  # 9.0
print(system.occupancy(), system.revenue())
system.save("parking.json")
```

## API-like interface

```python
from parking_system import ParkingAPI, build_demo_system

api = ParkingAPI(build_demo_system())
status, body = api.post("/check-in", {"plate": "ABC123"})
status, body = api.get("/occupancy")
status, body = api.post("/reservations", {
    "plate": "XYZ789",
    "start_time": "2026-01-06T09:00:00+00:00",
    "end_time": "2026-01-06T13:00:00+00:00",
})
```

Routes: `GET /health`, `/summary`, `/occupancy`, `/revenue`, `/analytics`,
`/search?q=`, `/zones`, `/spots`, `/spots/<code>`, `/vehicles`, `/tickets`,
`/tickets/<id>`, `/tickets/<id>/quote`, `/reservations`, `/permits`,
`/payments`, `/pricing`; `POST /zones`, `/spots`, `/vehicles`, `/check-in`,
`/check-out`, `/reservations`, `/reservations/<id>/cancel`, `/permits`.
Errors return `400` (validation), `404` (not found) or `409` (conflict)
with an `{"error": ...}` body.

## Subsystems

| Module | Responsibility |
| --- | --- |
| `enums` | Spot/vehicle/ticket/reservation/payment/permit types |
| `errors` | Domain exception hierarchy |
| `validation` | Plate, email, code, floor, time-window checks |
| `models` | Zone, spot, vehicle, ticket, reservation, permit, payment |
| `pricing` | Hourly rates, grace period, daily cap, surcharges, permit prices |
| `allocation` | Vehicle-to-spot compatibility and best-fit ranking |
| `service` | `ParkingManagementSystem` facade coordinating everything |
| `api` | REST-like routing over the service |
| `cli` | `argparse` command-line interface |
| `reports` | Occupancy, revenue, ticket summaries, CSV export |
| `analytics` | Peak hours, repeat vehicles, revenue by spot, forecast |
| `persistence` | Atomic JSON save/load with schema version |
| `audit` | Append-only audit log |
| `notifications` | Notification outbox (queued, never sent externally) |
| `utils` | Time, money and identifier helpers |

## Pricing defaults

Compact 2.00, standard 3.00, large 4.50, EV 3.50, accessible 1.50,
motorcycle 1.00 per hour; 15-minute grace period; daily cap of 8× the
hourly rate; EV charging adds 1.00/hour; lost ticket 50.00; permit
holders park free. All values are configurable via `PricingPolicy`.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

## Documentation

See [`docs/`](docs/) for architecture, the API reference, the CLI guide
and the data model. Runnable scripts live in [`examples/`](examples/).

## License

MIT — see [LICENSE](LICENSE).

---

## 🖼️ Project Snapshot

![Parking Management System cover](https://capsule-render.vercel.app/api?type=waving&color=0:0f2027,50:203a43,100:2c5364&height=160&section=header&text=Parking%20Management&fontSize=38&fontColor=ffffff&animation=fadeIn)

![Parking Management System repository card](https://github-readme-stats.vercel.app/api/pin/?username=marbdalftah72-spec&repo=parking-management-system&theme=tokyonight&hide_border=true)

[🌐 Portfolio](https://marbdalftah72-spec.github.io/portfolio/) · [💼 LinkedIn](https://www.linkedin.com/in/ammar-abdelfttah-4279b0325/) · [🐙 GitHub Profile](https://github.com/marbdalftah72-spec)

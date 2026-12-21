# CLI guide

Run as `python3 -m parking_system ...` (or `parking ...` after install).
All output is JSON; errors go to stderr with exit code 1.

```bash
# Self-contained scenario (54-spot demo facility, three check-outs)
python3 -m parking_system demo

# Price quote without a database
python3 -m parking_system quote --type ev --hours 2.5
python3 -m parking_system quote --type standard --hours 1 --lost

# Persistent database flow
python3 -m parking_system --db parking.json init
python3 -m parking_system --db parking.json add-zone "North Wing" --kind indoor
python3 -m parking_system --db parking.json add-spot N1 --zone north-wing --type compact
python3 -m parking_system --db parking.json register ABC123 --owner "Alex Driver" --email alex@example.com
python3 -m parking_system --db parking.json check-in ABC123
python3 -m parking_system --db parking.json list-spots
python3 -m parking_system --db parking.json occupancy
python3 -m parking_system --db parking.json check-out --plate ABC123 --method card
python3 -m parking_system --db parking.json report
python3 -m parking_system --db parking.json analytics
python3 -m parking_system --db parking.json search ABC

# Reservations and permits
python3 -m parking_system --db parking.json reserve XYZ789 \
  --start 2026-01-06T09:00:00+00:00 --end 2026-01-06T13:00:00+00:00
python3 -m parking_system --db parking.json permit PERM01 --type monthly
```

Notes:

- Without `--db`, read commands operate on a fresh demo facility and
  mutations are not persisted.
- `--at` accepts ISO-8601 datetimes on check-in / check-out, which makes
  scripted scenarios and back-dated entries deterministic.
- Spot types: `compact`, `standard`, `large`, `ev`, `disabled`,
  `motorcycle`. Vehicle types: `compact`, `standard`, `large`, `ev`,
  `motorcycle`. Payment methods: `cash`, `card`, `wallet`, `transfer`.

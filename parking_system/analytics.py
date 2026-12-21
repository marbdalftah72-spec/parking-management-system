"""Analytics over tickets and payments."""
from collections import Counter, defaultdict
from .utils import round_money


def peak_entry_hours(tickets):
    counts = Counter(t.entry_time.hour for t in tickets)
    return [{"hour": h, "entries": counts.get(h, 0)} for h in range(24)]


def busiest_hour(tickets):
    if not tickets:
        return None
    counts = Counter(t.entry_time.hour for t in tickets)
    hour, count = max(counts.items(), key=lambda kv: kv[1])
    return {"hour": hour, "entries": count}


def entries_by_day(tickets):
    counts = Counter(t.entry_time.date().isoformat() for t in tickets)
    return dict(sorted(counts.items()))


def repeat_vehicles(tickets, minimum=2):
    counts = Counter(t.plate for t in tickets)
    return [{"plate": p, "visits": c} for p, c in counts.most_common() if c >= minimum]


def revenue_by_spot(tickets, spots_by_id):
    totals = defaultdict(float)
    for t in tickets:
        spot = spots_by_id.get(t.spot_id)
        key = spot.code if spot else t.spot_id
        totals[key] += t.amount_paid
    return {k: round_money(v) for k, v in sorted(totals.items(), key=lambda kv: -kv[1])}


def average_stay_by_type(tickets, spots_by_id):
    groups = defaultdict(list)
    for t in tickets:
        if t.exit_time:
            spot = spots_by_id.get(t.spot_id)
            groups[spot.spot_type.value if spot else "unknown"].append(t.duration_hours())
    return {k: round(sum(v) / len(v), 3) for k, v in sorted(groups.items())}


def forecast_occupancy(spots, expected_arrivals, expected_departures):
    occupied = sum(1 for s in spots if s.status.value == "occupied")
    total = len(spots)
    projected = max(0, min(total, occupied + expected_arrivals - expected_departures))
    return {"current_occupied": occupied, "projected_occupied": projected,
            "total_spots": total,
            "projected_rate": round(projected / total, 4) if total else 0.0}

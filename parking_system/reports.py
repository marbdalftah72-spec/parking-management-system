"""Reporting: occupancy, revenue, utilization, exports."""
import csv
import io
import json
from collections import Counter, defaultdict
from .enums import SpotStatus, TicketStatus
from .utils import round_money


def occupancy_report(spots):
    total = len(spots)
    by_status = Counter(s.status.value for s in spots)
    by_type = {}
    for spot in spots:
        bucket = by_type.setdefault(spot.spot_type.value, {"total": 0, "available": 0, "occupied": 0})
        bucket["total"] += 1
        if spot.status == SpotStatus.AVAILABLE:
            bucket["available"] += 1
        if spot.status == SpotStatus.OCCUPIED:
            bucket["occupied"] += 1
    by_zone = {}
    for spot in spots:
        bucket = by_zone.setdefault(spot.zone_id, {"total": 0, "available": 0, "occupied": 0})
        bucket["total"] += 1
        if spot.status == SpotStatus.AVAILABLE:
            bucket["available"] += 1
        if spot.status == SpotStatus.OCCUPIED:
            bucket["occupied"] += 1
    occupied = by_status.get("occupied", 0)
    return {
        "total_spots": total,
        "available": by_status.get("available", 0),
        "occupied": occupied,
        "reserved": by_status.get("reserved", 0),
        "maintenance": by_status.get("maintenance", 0),
        "occupancy_rate": round(occupied / total, 4) if total else 0.0,
        "by_type": by_type,
        "by_zone": by_zone,
    }


def revenue_report(payments, tickets=None):
    paid = [p for p in payments if p.status.value == "paid"]
    refunded = [p for p in payments if p.status.value == "refunded"]
    by_method = defaultdict(float)
    by_day = defaultdict(float)
    for p in paid:
        by_method[p.method.value] += p.amount
        if p.paid_at:
            by_day[p.paid_at.date().isoformat()] += p.amount
    total = round_money(sum(p.amount for p in paid))
    return {
        "total_revenue": total,
        "payment_count": len(paid),
        "average_payment": round_money(total / len(paid)) if paid else 0.0,
        "refunded_total": round_money(sum(p.amount for p in refunded)),
        "by_method": {k: round_money(v) for k, v in sorted(by_method.items())},
        "by_day": {k: round_money(v) for k, v in sorted(by_day.items())},
        "open_tickets": sum(1 for t in (tickets or []) if t.status == TicketStatus.ACTIVE),
        "closed_tickets": sum(1 for t in (tickets or []) if t.status == TicketStatus.CLOSED),
    }


def ticket_summary(tickets):
    by_status = Counter(t.status.value for t in tickets)
    durations = [t.duration_hours() for t in tickets if t.exit_time]
    return {
        "total": len(tickets),
        "by_status": dict(by_status),
        "average_stay_hours": round(sum(durations) / len(durations), 3) if durations else 0.0,
        "longest_stay_hours": round(max(durations), 3) if durations else 0.0,
        "outstanding_balance": round_money(sum(t.balance for t in tickets if t.balance > 0)),
    }


def spots_to_csv(spots):
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["id", "code", "zone_id", "floor", "spot_type", "status", "has_charger"])
    for s in spots:
        writer.writerow([s.id, s.code, s.zone_id, s.floor, s.spot_type.value, s.status.value, s.has_charger])
    return buf.getvalue()


def tickets_to_csv(tickets):
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["id", "plate", "spot_id", "entry_time", "exit_time", "status", "amount_due", "amount_paid"])
    for t in tickets:
        d = t.to_dict()
        writer.writerow([d["id"], d["plate"], d["spot_id"], d["entry_time"], d["exit_time"] or "",
                         d["status"], d["amount_due"], d["amount_paid"]])
    return buf.getvalue()


def report_to_json(report):
    return json.dumps(report, indent=2, sort_keys=True)

"""Append-only audit log."""
from dataclasses import dataclass
from .utils import utcnow, format_datetime, parse_datetime, new_id


@dataclass
class AuditEntry:
    id: str
    action: str
    entity: str
    entity_id: str
    details: str = ""
    at: object = None
    actor: str = "system"

    def to_dict(self):
        return {"id": self.id, "action": self.action, "entity": self.entity,
                "entity_id": self.entity_id, "details": self.details,
                "at": format_datetime(self.at), "actor": self.actor}

    @classmethod
    def from_dict(cls, d):
        return cls(id=d["id"], action=d["action"], entity=d["entity"],
                   entity_id=d["entity_id"], details=d.get("details", ""),
                   at=parse_datetime(d["at"]) if d.get("at") else None,
                   actor=d.get("actor", "system"))


class AuditLog:
    def __init__(self, entries=None):
        self.entries = list(entries or [])

    def record(self, action, entity, entity_id, details="", actor="system", at=None):
        entry = AuditEntry(id=new_id("audit"), action=action, entity=entity,
                           entity_id=str(entity_id), details=details,
                           at=at or utcnow(), actor=actor)
        self.entries.append(entry)
        return entry

    def for_entity(self, entity, entity_id):
        return [e for e in self.entries if e.entity == entity and e.entity_id == str(entity_id)]

    def recent(self, limit=20):
        return self.entries[-limit:]

    def to_list(self):
        return [e.to_dict() for e in self.entries]

    @classmethod
    def from_list(cls, data):
        return cls([AuditEntry.from_dict(d) for d in (data or [])])

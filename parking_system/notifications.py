"""In-memory notification outbox (no external sending)."""
from dataclasses import dataclass
from .utils import utcnow, format_datetime, parse_datetime, new_id


@dataclass
class Notification:
    id: str
    recipient: str
    subject: str
    body: str
    channel: str = "email"
    created_at: object = None
    sent: bool = False

    def to_dict(self):
        return {"id": self.id, "recipient": self.recipient, "subject": self.subject,
                "body": self.body, "channel": self.channel,
                "created_at": format_datetime(self.created_at), "sent": self.sent}

    @classmethod
    def from_dict(cls, d):
        return cls(id=d["id"], recipient=d["recipient"], subject=d["subject"],
                   body=d["body"], channel=d.get("channel", "email"),
                   created_at=parse_datetime(d["created_at"]) if d.get("created_at") else None,
                   sent=bool(d.get("sent", False)))


class NotificationOutbox:
    def __init__(self, items=None):
        self.items = list(items or [])

    def enqueue(self, recipient, subject, body, channel="email"):
        if not recipient:
            return None
        note = Notification(id=new_id("note"), recipient=recipient, subject=subject,
                            body=body, channel=channel, created_at=utcnow())
        self.items.append(note)
        return note

    def pending(self):
        return [n for n in self.items if not n.sent]

    def mark_sent(self, notification_id):
        for n in self.items:
            if n.id == notification_id:
                n.sent = True
                return n
        return None

    def drain(self):
        pending = self.pending()
        for n in pending:
            n.sent = True
        return pending

    def to_list(self):
        return [n.to_dict() for n in self.items]

    @classmethod
    def from_list(cls, data):
        return cls([Notification.from_dict(d) for d in (data or [])])

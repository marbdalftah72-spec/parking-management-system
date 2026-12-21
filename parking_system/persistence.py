"""JSON persistence with atomic writes."""
import json
import os
import tempfile
from .errors import PersistenceError

SCHEMA_VERSION = 1


def save_json(path, data):
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=directory, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, sort_keys=True)
            fh.write("\n")
        os.replace(tmp, path)
    except OSError as exc:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise PersistenceError(f"could not save {path}: {exc}") from exc
    return path


def load_json(path):
    if not os.path.exists(path):
        raise PersistenceError(f"file not found: {path}")
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        raise PersistenceError(f"could not load {path}: {exc}") from exc


class JsonStore:
    """Thin wrapper binding a system snapshot to a file path."""

    def __init__(self, path):
        self.path = path

    def exists(self):
        return os.path.exists(self.path)

    def save(self, snapshot):
        payload = {"schema_version": SCHEMA_VERSION, "data": snapshot}
        return save_json(self.path, payload)

    def load(self):
        payload = load_json(self.path)
        if isinstance(payload, dict) and "data" in payload:
            if payload.get("schema_version", SCHEMA_VERSION) > SCHEMA_VERSION:
                raise PersistenceError("unsupported schema version")
            return payload["data"]
        return payload

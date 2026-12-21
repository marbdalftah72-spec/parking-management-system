"""Input validation helpers."""
import re
from .errors import ValidationError
from .utils import normalize_plate

PLATE_RE = re.compile(r"^[A-Z0-9]{2,10}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
CODE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9\-_]{0,31}$")


def require_non_empty(value, field):
    if value is None or str(value).strip() == "":
        raise ValidationError(f"{field} must not be empty")
    return str(value).strip()


def validate_plate(plate):
    normalized = normalize_plate(require_non_empty(plate, "plate"))
    if not PLATE_RE.match(normalized):
        raise ValidationError(f"invalid license plate: {plate!r}")
    return normalized


def validate_email(email):
    email = require_non_empty(email, "email").lower()
    if not EMAIL_RE.match(email):
        raise ValidationError(f"invalid email: {email!r}")
    return email


def validate_code(code, field="code"):
    code = require_non_empty(code, field)
    if not CODE_RE.match(code):
        raise ValidationError(f"invalid {field}: {code!r}")
    return code


def validate_positive(value, field, allow_zero=False):
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValidationError(f"{field} must be a number") from None
    if allow_zero:
        if number < 0:
            raise ValidationError(f"{field} must be >= 0")
    elif number <= 0:
        raise ValidationError(f"{field} must be > 0")
    return number


def validate_floor(value):
    try:
        floor = int(value)
    except (TypeError, ValueError):
        raise ValidationError("floor must be an integer") from None
    if floor < -10 or floor > 200:
        raise ValidationError("floor out of supported range")
    return floor


def validate_name(name, field="name"):
    name = require_non_empty(name, field)
    if len(name) < 2 or len(name) > 120:
        raise ValidationError(f"{field} length must be 2..120")
    return name


def validate_time_window(start, end):
    if start is None or end is None:
        raise ValidationError("start and end are required")
    if end <= start:
        raise ValidationError("end must be after start")
    return True

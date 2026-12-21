"""Domain exceptions."""


class ParkingError(Exception):
    """Base error for all parking domain failures."""


class ValidationError(ParkingError, ValueError):
    pass


class NotFoundError(ParkingError, LookupError):
    pass


class DuplicateError(ParkingError):
    pass


class SpotUnavailableError(ParkingError):
    pass


class InvalidStateError(ParkingError):
    pass


class PaymentError(ParkingError):
    pass


class ReservationError(ParkingError):
    pass


class PermitError(ParkingError):
    pass


class PersistenceError(ParkingError):
    pass

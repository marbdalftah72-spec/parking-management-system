"""Spot allocation / compatibility rules."""
import re
from .enums import SpotType, VehicleType

# Which spot types a vehicle type may use, best-fit first.
COMPATIBILITY = {
    VehicleType.MOTORCYCLE: [SpotType.MOTORCYCLE, SpotType.COMPACT, SpotType.STANDARD],
    VehicleType.COMPACT: [SpotType.COMPACT, SpotType.STANDARD, SpotType.LARGE],
    VehicleType.STANDARD: [SpotType.STANDARD, SpotType.LARGE],
    VehicleType.LARGE: [SpotType.LARGE],
    VehicleType.EV: [SpotType.EV, SpotType.STANDARD, SpotType.LARGE],
}


def compatible_spot_types(vehicle):
    if getattr(vehicle, "needs_accessible", False):
        return [SpotType.DISABLED, SpotType.LARGE, SpotType.STANDARD]
    if getattr(vehicle, "is_ev", False) or vehicle.vehicle_type == VehicleType.EV:
        return COMPATIBILITY[VehicleType.EV]
    return COMPATIBILITY[vehicle.vehicle_type]


def is_compatible(vehicle, spot):
    return spot.spot_type in compatible_spot_types(vehicle)


def rank_spots(vehicle, spots):
    """Best-fit ordering: preferred type first, then lowest floor, then code."""
    prefs = compatible_spot_types(vehicle)

    def key(spot):
        try:
            rank = prefs.index(spot.spot_type)
        except ValueError:
            rank = 99
        return (rank, spot.floor, [int(x) if x.isdigit() else x for x in re.split(r'(\d+)', spot.code)])

    return sorted([s for s in spots if is_compatible(vehicle, s)], key=key)


def choose_spot(vehicle, spots, preferred_zone=None, preferred_floor=None):
    candidates = rank_spots(vehicle, [s for s in spots if s.is_available])
    if preferred_zone:
        zoned = [s for s in candidates if s.zone_id == preferred_zone]
        if zoned:
            candidates = zoned
    if preferred_floor is not None:
        floored = [s for s in candidates if s.floor == preferred_floor]
        if floored:
            candidates = floored
    return candidates[0] if candidates else None

"""Which vehicles get a powered frunk or a tonneau cover.

Tesla's Cybertruck service manual encodes the line in VIN digit 4 as ``C``.
The truck this integration was checked against is ``7G2C…`` (Austin). A
latch-only frunk never reports opening or closing; those two states are the
powered-frunk signal when the VIN is not a Cybertruck.
"""

from __future__ import annotations

from typing import Any

CYBERTRUCK_VIN_PREFIX = "7G2C"
# VCSEC ClosureState: open, opening, closing.
_OPEN = 1
_OPENING = 5
_CLOSING = 6
_TONNEAU_FIELDS = ("tonneau_percent_open", "tonneau_state", "tonneau_in_motion")


def is_cybertruck(vin: str) -> bool:
    return vin.upper().startswith(CYBERTRUCK_VIN_PREFIX)


def powered_frunk(vin: str, front_trunk_raw: int | None, *, seen_motion: bool = False) -> bool:
    return is_cybertruck(vin) or seen_motion or front_trunk_raw in (_OPENING, _CLOSING)


def frunk_close_available(powered: bool, front_trunk_raw: int | None) -> bool:
    """Close only when the frunk is known open, not ajar or still moving."""
    return powered and front_trunk_raw == _OPEN


def frunk_stop_available(powered: bool, front_trunk_raw: int | None) -> bool:
    return powered and front_trunk_raw in (_OPENING, _CLOSING)


def preferred_sample(
    vcsec_value: Any,
    vcsec_at: Any,
    car_value: Any,
    car_at: Any,
    *,
    vcsec_fresh: bool,
) -> Any:
    """Pick a closure reading.

    VCSEC VehicleStatus is the authority while it is fresh (vehicle-command
    ``BodyControllerState``). Carserver ClosuresState is only a fallback, and
    an older sample never replaces a newer one.
    """
    if vcsec_value is not None and vcsec_fresh:
        return vcsec_value
    if vcsec_value is not None and car_value is not None and vcsec_at is not None and car_at is not None:
        return vcsec_value if vcsec_at >= car_at else car_value
    if vcsec_value is not None:
        return vcsec_value
    return car_value


def trunk_close_available(vin: str) -> bool:
    """Cybertruck tailgate releases and is closed by hand. Other models keep a powered close."""
    return not is_cybertruck(vin)


def reports_tonneau(vin: str, closures_state: dict[str, Any], vehicle_status: dict[str, Any]) -> bool:
    if is_cybertruck(vin):
        return True
    if any(key in closures_state for key in _TONNEAU_FIELDS):
        return True
    return "tonneau_percent_open" in vehicle_status

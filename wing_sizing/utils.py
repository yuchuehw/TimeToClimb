"""Small utility helpers"""
from .types import AircraftInputs


def validate_inputs(inputs: AircraftInputs) -> None:
    """Basic validation of inputs."""
    if inputs.nacelle_count < 0:
        raise ValueError("nacelle_count must be >= 0")
    if inputs.engine_count <= 0:
        raise ValueError("engine_count must be > 0")
    for name in ("fuselage_sf", "nacelle_sf", "vert_tail_sf", "horiz_tail_sf", "engine_thrust"):
        val = getattr(inputs, name)
        if val is None:
            raise ValueError(f"{name} must be provided")
        if isinstance(val, (int, float)) and val < 0:
            raise ValueError(f"{name} must be non-negative")


def m2_ft2(v: float) -> float:
    return v * 10.7639


def ft2_m2(v: float) -> float:
    return v / 10.7639


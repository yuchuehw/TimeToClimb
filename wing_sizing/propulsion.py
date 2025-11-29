"""Propulsion helpers: thrust lapse (ENGLISH ENGINEERING UNITS)

All units:
- Thrust: lbs
- Altitude: ft
- Temperature: °R
- Density: slug/ft^3
"""


def total_thrust(engine_thrust: float, engine_count: int) -> float:
    """Return total static thrust (lbs)."""
    return float(engine_thrust) * int(engine_count)


def engine_nominal_thrust(engine_thrust: float, altitude: float = 0.0, mach: float = 0.0) -> float:
    """Thrust lapse with altitude for turbofan.

    Using simplified model: T/T0 ≈ (rho/rho0)^0.7 for turbofans
    altitude in ft, returns thrust in lbs
    """
    # ISA sea level density
    rho0 = 0.002377  # slug/ft^3
    # ISA density at altitude using standard atmosphere
    from .performance import density_at_altitude
    rho = density_at_altitude(altitude)
    # Turbofan thrust lapse: T ~ rho^0.7
    return engine_thrust * (rho / rho0) ** 0.7

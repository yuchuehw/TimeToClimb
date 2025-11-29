"""Physical and unit constants (ENGLISH ENGINEERING UNITS)"""

# English Engineering Units (lbs, ft, slugs, °R)
g = 32.174  # ft/s^2
R_air = 1716.0  # ft·lb/(slug·°R)

SEA_LEVEL_DENSITY = 0.002377  # slug/ft^3
SEA_LEVEL_PRESSURE = 2116.22  # lb/ft^2
SEA_LEVEL_TEMP = 518.67  # °R (Rankine)

def sea_level_density() -> float:
    """Return air density at sea level in slug/ft^3."""
    return SEA_LEVEL_DENSITY

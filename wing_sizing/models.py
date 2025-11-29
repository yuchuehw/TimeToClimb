"""Aircraft geometry model helpers (ENGLISH ENGINEERING UNITS)

All units:
- Area: ft^2
- Weight: lbs
- Length: ft
"""
from .types import AircraftInputs
from typing import Optional


def compute_total_fuselage_area(inputs: AircraftInputs) -> float:
    """Return fuselage wetted area (ft^2). Treat fuselage_sf as wetted area directly."""
    return float(inputs.fuselage_sf)


def compute_total_nacelle_area(inputs: AircraftInputs) -> float:
    """Return total nacelle wetted area (ft^2)."""
    return float(inputs.nacelle_sf) * int(inputs.nacelle_count)


def compute_total_wetted_area(inputs: AircraftInputs, wing_area: float) -> float:
    """Sum of wing wetted (approx 2x wing area) + fuselage + nacelles + tails. Returns ft^2."""
    wing_wet = 2.0 * wing_area
    return wing_wet + compute_total_fuselage_area(inputs) + compute_total_nacelle_area(inputs) + float(inputs.vert_tail_sf) + float(inputs.horiz_tail_sf)


class AircraftModel:
    def __init__(self, inputs: AircraftInputs, wing_area: float, aspect_ratio: Optional[float] = None):
        self.inputs = inputs
        self.wing_area = float(wing_area)
        # default aspect ratio (typical airliner ~ 8-10)
        self.aspect_ratio = float(aspect_ratio) if aspect_ratio is not None else 9.0

    @property
    def wetted_area(self) -> float:
        """Total wetted area in ft^2."""
        return compute_total_wetted_area(self.inputs, self.wing_area)

    @property
    def total_thrust(self) -> float:
        """Total thrust in lbs."""
        return float(self.inputs.engine_thrust) * int(self.inputs.engine_count)

    def wing_loading(self, weight_lbs: Optional[float] = None) -> float:
        """Return wing loading in lb/ft^2. If weight_lbs is None, use inputs.weight."""
        W = weight_lbs if weight_lbs is not None else self.inputs.weight
        if W is None:
            W = 50000.0  # lbs default
        return float(W) / float(self.wing_area)

    def span(self) -> float:
        """Estimate wingspan (ft) from aspect ratio AR = b^2 / S -> b = sqrt(AR * S)"""
        return (self.aspect_ratio * self.wing_area) ** 0.5

    def mean_chord(self) -> float:
        """Mean aerodynamic chord (ft) approx S / b"""
        b = self.span()
        return self.wing_area / b if b > 0 else 0.0

    def structural_check(self, max_wing_area: Optional[float] = None, max_wl_lb_ft2: Optional[float] = None) -> bool:
        """Simple structural feasibility check.

        - If max_wing_area is provided, ensure wing_area <= max_wing_area.
        - If max_wl_lb_ft2 (maximum allowable wing loading in lb/ft^2) is provided, ensure wing_loading <= max_wl_lb_ft2.
        Returns True if passes checks, False otherwise.
        """
        if max_wing_area is not None and self.wing_area > float(max_wing_area):
            return False
        if max_wl_lb_ft2 is not None:
            wl = self.wing_loading()
            if wl > float(max_wl_lb_ft2):
                return False
        return True



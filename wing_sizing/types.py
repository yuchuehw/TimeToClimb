"""Lightweight dataclasses for inputs and results"""
from dataclasses import dataclass
from typing import Optional, Dict

@dataclass
class AircraftInputs:
    fuselage_sf: float
    nacelle_sf: float
    nacelle_count: int
    vert_tail_sf: float
    horiz_tail_sf: float
    engine_thrust: float
    engine_count: int
    weight: Optional[float] = None  # Newtons or kg? assume N by default
    # optional performance envelope
    climb_from: float = 0.0  # m
    climb_to: float = 9144.0  # 30000 ft default
    climb_speed: Optional[float] = None  # m/s
    Cd0: float = 0.02
    k: float = 0.045

    # Optional constraints / additional parameters (fill in sample input)
    min_weight_kg: Optional[float] = None
    max_weight_kg: Optional[float] = None
    min_payload_kg: Optional[float] = None
    target_height_m: Optional[float] = None
    sfc: Optional[float] = None  # kg per N per second (fuel consumption per thrust)
    CL_max: Optional[float] = None
    max_wing_area: Optional[float] = None
    cruise_speed: Optional[float] = None

@dataclass
class SizingResult:
    wing_area: float
    climb_time: float
    details: Optional[Dict] = None

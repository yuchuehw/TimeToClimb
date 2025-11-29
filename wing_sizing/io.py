"""Input/output helpers"""
import json
from .types import AircraftInputs, SizingResult


def read_inputs(path: str) -> AircraftInputs:
    with open(path, 'r', encoding='utf-8') as f:
        j = json.load(f)
    return AircraftInputs(**j)


def write_results(result: SizingResult, path: str) -> None:
    data = {
        'wing_area': result.wing_area,
        'climb_time': result.climb_time,
        'details': result.details,
    }
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2)


def sample_input(path: str) -> None:
    sample = {
        'fuselage_sf': 150.0,
        'nacelle_sf': 6.0,
        'nacelle_count': 2,
        'vert_tail_sf': 12.0,
        'horiz_tail_sf': 18.0,
        'engine_thrust': 12000.0,
        'engine_count': 2,
        'weight': 70000.0 * 9.80665,
        'climb_from': 0.0,
        'climb_to': 9144.0,
        'climb_speed': 120.0,
        'Cd0': 0.02,
        'k': 0.045,
    }
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(sample, f, indent=2)

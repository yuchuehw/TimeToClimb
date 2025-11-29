"""
wing_sizing package - small API exports
"""
from .types import AircraftInputs, SizingResult
from .optimizer import find_best_wing, scan_wing_area
from .io import read_inputs, write_results
from .cli import main

__all__ = [
    "AircraftInputs",
    "SizingResult",
    "find_best_wing",
    "scan_wing_area",
    "read_inputs",
    "write_results",
    "main",
]


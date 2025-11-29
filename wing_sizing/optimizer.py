"""Simple optimizer scanning wing area to minimize climb time

Enhancements:
- Model extra wing area as added structural mass and fuel influence.
- Enforce min/max total mass (kg) and a minimum payload.
- Penalize high-speed (Mach) operation by increasing climb time.
- Replace infinite climb times with a large finite penalty so results are comparable.
- Add structural limit (max wing area) and mark infeasible designs.
- Add a progressive optimization method that steps gradually and reverts when a candidate is infeasible.
"""
from dataclasses import replace
import math
from typing import Optional
import os

from .types import AircraftInputs, SizingResult
from .performance import estimate_climb_time
from .utils import validate_inputs
from .constants import g
from .models import AircraftModel

# Enable debug mode via environment variable
DEBUG = os.getenv('WING_SIZING_DEBUG', '').lower() in ('1', 'true', 'yes')

def _debug_print(*args, **kwargs):
    """Print debug messages if DEBUG is enabled."""
    if DEBUG:
        print("[DEBUG]", *args, **kwargs)


def _interpret_mass_kg(weight_field) -> float:
    """Interpret the inputs.weight field. Returns mass in lbs.

    If weight_field is provided, assume it's already in lbs.
    Otherwise return default.
    """
    if weight_field is None:
        return 50000.0  # lbs default
    return float(weight_field)  # assume lbs


def scan_wing_area(
    inputs: AircraftInputs,
    wing_area_range=(100.0, 2000.0),
    step=50.0,
    env=None,
    # realism parameters (masses in lbs, areas in ft^2)
    min_weight_kg: float = 25000.0,
    max_weight_kg: float = 35000.0,
    min_payload_kg: float = 1000.0,
    target_height_m: float = 9000.0,
    wing_struct_density: float = 5.0,  # lb per ft^2 of wing
    base_fuel_mass_kg: float = 1000.0,
    fuel_area_factor: float = 0.1,  # lb fuel per ft^2 added
    max_wing_area: float = 3000.0,
    mach_penalty_threshold: float = 0.7,
    mach_penalty_scale: float = 10.0,
    large_penalty: float = 1e7,
    max_wl_N_m2: float = None,
):
    """Scan wing area and return list of SizingResult with diagnostics.

    Notes:
    - All weights in lbs, areas in ft^2, altitudes in ft
    - Convert kg constraints to lbs: 1 kg = 2.20462 lbs
    - If a design is infeasible we assign a large finite penalty.
    """
    validate_inputs(inputs)

    # Convert kg constraints to lbs
    min_weight_lbs = min_weight_kg * 2.20462
    max_weight_lbs = max_weight_kg * 2.20462
    min_payload_lbs = min_payload_kg * 2.20462
    base_fuel_lbs = base_fuel_mass_kg * 2.20462
    target_height_ft = target_height_m * 3.28084

    results = []
    a = float(wing_area_range[0])
    while a <= wing_area_range[1] + 1e-9:
        detail = {}
        # quick structural limit check (global cap)
        structural_max_area = getattr(inputs, 'max_wing_area', None) or max_wing_area
        if a <= 0 or (structural_max_area is not None and a > float(structural_max_area)):
            results.append(
                SizingResult(wing_area=a, climb_time=large_penalty, details={
                    'feasible': False,
                    'reason': 'wing_area_out_of_structural_bounds',
                    'wing_area': a,
                })
            )
            a += step
            continue

        # base mass interpretation (lbs)
        base_mass_lbs = _interpret_mass_kg(inputs.weight)
        # compute wing structural mass and fuel mass (lbs)
        wing_struct_mass_lbs = a * wing_struct_density
        fuel_mass_lbs = base_fuel_lbs + a * fuel_area_factor
        total_mass_lbs = base_mass_lbs + wing_struct_mass_lbs + fuel_mass_lbs + float(min_payload_lbs)

        # enforce min/max
        if total_mass_lbs < min_weight_lbs:
            total_mass_lbs = min_weight_lbs
        feasible = True
        if total_mass_lbs > max_weight_lbs:
            feasible = False

        # Weight is already in lbs (English Engineering units)
        W_lbs = total_mass_lbs
        # prepare a modified inputs copy with updated weight and target climb height
        temp_inputs = replace(inputs, weight=W_lbs, climb_to=target_height_ft)

        # structural check using AircraftModel
        model = AircraftModel(temp_inputs, a)
        # convert optional max wing loading from N/m^2 to lb/ft^2 for structural check
        max_wl_lb_ft2 = None
        if max_wl_N_m2 is not None:
            # 1 N = 0.224808943 lb_f; 1 m^2 = 10.76391041671 ft^2
            # therefore 1 N/m^2 = 0.224808943 / 10.76391041671 lb/ft^2 = ~0.020885434233512
            max_wl_lb_ft2 = float(max_wl_N_m2) * 0.020885434233512
        if not model.structural_check(max_wing_area=structural_max_area, max_wl_lb_ft2=max_wl_lb_ft2):
            results.append(
                SizingResult(wing_area=a, climb_time=large_penalty, details={
                    'feasible': False,
                    'reason': 'structural_check_failed',
                    'wing_area': a,
                })
            )
            a += step
            continue

        # compute climb time (may return inf)
        climb_time_raw = estimate_climb_time(temp_inputs, a, env=env)

        # handle non-climbable designs
        if not math.isfinite(climb_time_raw) or climb_time_raw <= 0.0:
            climb_time = large_penalty
            feasible = False
        else:
            climb_time = float(climb_time_raw)

        # Mach penalty based on climb speed
        V = temp_inputs.climb_speed or 400.0  # ft/s
        # approximate speed of sound (ft/s) near sea level
        a0 = 1116.0  # ft/s
        Mach = V / a0
        mach_excess = max(0.0, Mach - mach_penalty_threshold)
        mach_penalty_factor = 1.0 + mach_penalty_scale * (mach_excess ** 2)
        climb_time *= mach_penalty_factor

        # add extra penalty for infeasibility
        if not feasible:
            climb_time = max(climb_time, large_penalty)

        detail.update({
            'base_mass_lbs': base_mass_lbs,
            'wing_struct_mass_lbs': wing_struct_mass_lbs,
            'fuel_mass_lbs': fuel_mass_lbs,
            'total_mass_lbs': total_mass_lbs,
            'total_mass_kg': total_mass_lbs / 2.20462,
            'W_lbs': W_lbs,
            'Mach': Mach,
            'mach_penalty_factor': mach_penalty_factor,
            'feasible': feasible,
            'climb_time_raw': climb_time_raw,
            'climb_time_final': climb_time,
        })

        results.append(SizingResult(wing_area=a, climb_time=climb_time, details=detail))
        a += step
    return results



def _evaluate_single(inputs: AircraftInputs, wing_area: float, env: dict = None, **scan_kwargs) -> SizingResult:
    """Helper to evaluate a single wing area using the existing scan logic (returns single SizingResult)."""
    res = scan_wing_area(inputs, wing_area_range=(wing_area, wing_area), step=1.0, env=env, **scan_kwargs)
    if res:
        return res[0]
    # fallback
    return SizingResult(wing_area=wing_area, climb_time=float('inf'), details={'feasible': False, 'reason': 'no_result'})


def _attempt_expand_to_structural_limit(inputs: AircraftInputs, start_area: float, max_area: float, step: float, env=None, **scan_kwargs) -> Optional[SizingResult]:
    """Try increasing wing area from start_area up to max_area in steps to find a feasible design.

    Returns the first feasible SizingResult found, or None if none found.
    """
    a = start_area + step
    while a <= max_area:
        candidate = _evaluate_single(inputs, a, env=env, **scan_kwargs)
        if candidate.details and candidate.details.get('feasible'):
            return candidate
        a += step
    return None


def _attempt_design_variations(inputs: AircraftInputs, base_best: SizingResult, bounds, initial_step, min_step, env=None, **scan_kwargs) -> Optional[SizingResult]:
    """Try simple design variations to achieve feasibility when the base search fails.

    Variations tried (in order):
    1. Reduce assumed payload to inputs.min_payload_kg (if provided and lower than scan min_payload_kg).
    2. Increase engine thrust by factors (1.1, 1.25, 1.5) to simulate higher-thrust engines or uprates.
    3. Combine reduced payload + increased thrust.

    For each variation we attempt an expansion of wing area up to structural limit.
    Returns the first feasible SizingResult found, annotated in details with 'variation'.
    """
    structural_max_area = getattr(inputs, 'max_wing_area', None) or scan_kwargs.get('max_wing_area', None) or max(bounds[1] * 2, bounds[1] + 100.0)
    expansion_step = max(min_step, initial_step)

    # 1) try reducing payload to the declared minimum in inputs (if present)
    declared_min_payload = getattr(inputs, 'min_payload_kg', None)
    if declared_min_payload is not None:
        # try with a reduced min_payload passed into scan kwargs
        try_scan_kwargs = dict(scan_kwargs)
        try_scan_kwargs['min_payload_kg'] = float(declared_min_payload)
        candidate = _attempt_expand_to_structural_limit(inputs, base_best.wing_area, structural_max_area, expansion_step, env=env, **try_scan_kwargs)
        if candidate is not None and candidate.details and candidate.details.get('feasible'):
            candidate.details = dict(candidate.details)
            candidate.details['variation'] = f'reduced_payload_to_{declared_min_payload}_kg'
            return candidate

    # 2) try increasing thrust (simulate higher-thrust engine or more engines)
    thrust_factors = [1.1, 1.25, 1.5]
    for f in thrust_factors:
        # create a modified inputs object with scaled engine_thrust
        try:
            from dataclasses import replace as dc_replace
            mod_inputs = dc_replace(inputs, engine_thrust=float(inputs.engine_thrust) * f)
        except Exception:
            mod_inputs = inputs
        candidate = _attempt_expand_to_structural_limit(mod_inputs, base_best.wing_area, structural_max_area, expansion_step, env=env, **scan_kwargs)
        if candidate is not None and candidate.details and candidate.details.get('feasible'):
            candidate.details = dict(candidate.details)
            candidate.details['variation'] = f'increased_thrust_x{f}'
            return candidate

    # 3) combine reduced payload + increased thrust
    if declared_min_payload is not None:
        for f in thrust_factors:
            try_scan_kwargs = dict(scan_kwargs)
            try_scan_kwargs['min_payload_kg'] = float(declared_min_payload)
            try:
                from dataclasses import replace as dc_replace
                mod_inputs = dc_replace(inputs, engine_thrust=float(inputs.engine_thrust) * f)
            except Exception:
                mod_inputs = inputs
            candidate = _attempt_expand_to_structural_limit(mod_inputs, base_best.wing_area, structural_max_area, expansion_step, env=env, **try_scan_kwargs)
            if candidate is not None and candidate.details and candidate.details.get('feasible'):
                candidate.details = dict(candidate.details)
                candidate.details['variation'] = f'reduced_payload_to_{declared_min_payload}_kg_and_increased_thrust_x{f}'
                return candidate

    return None


def progressive_optimize(
    inputs: AircraftInputs,
    bounds=(20.0, 200.0),
    initial_step: float = 10.0,
    min_step: float = 0.5,
    max_iter: int = 200,
    env=None,
    **scan_kwargs,
) -> SizingResult:
    """Progressive optimization that walks wing area and reverts on infeasible steps.

    Algorithm:
    - Start at midpoint (or a heuristic midpoint) within bounds.
    - Evaluate current point. If infeasible, try stepping up to find a feasible starting point.
    - Perform hill-climb: try step increase/decrease; accept moves that improve climb_time and are feasible.
    - If a candidate is infeasible, revert to last feasible and reduce step size.
    - Continue until step < min_step or max_iter reached.

    This prevents returning an infeasible design as the optimum; if no feasible design is found, returns the least-worst candidate but marks feasible=False.
    """
    low, high = float(bounds[0]), float(bounds[1])
    # clamp
    low = max(low, 0.1)
    high = max(high, low + 0.1)
    # initial guess: midpoint
    current = max(low, min(high, 0.5 * (low + high)))
    step = float(initial_step)
    best = _evaluate_single(inputs, current, env=env, **scan_kwargs)

    # if starting point infeasible, try to find a feasible nearby by scanning outwards
    if not (best.details and best.details.get('feasible')):
        found = None
        # try moving up and down
        for direction in (1, -1):
            a = current
            while low <= a <= high:
                a += direction * step
                candidate = _evaluate_single(inputs, a, env=env, **scan_kwargs)
                if candidate.details and candidate.details.get('feasible'):
                    found = candidate
                    current = a
                    break
            if found:
                best = found
                break
        # if still not found, perform a coarse grid scan to find any feasible
        if not found:
            grid = scan_wing_area(inputs, wing_area_range=(low, high), step=max(step, 1.0), env=env, **scan_kwargs)
            feasible = [r for r in grid if r.details and r.details.get('feasible')]
            if feasible:
                best = min(feasible, key=lambda r: r.climb_time)
                current = best.wing_area

    iterations = 0
    last_improvement_iter = 0
    # hill-climb loop
    while step >= min_step and iterations < max_iter:
        iterations += 1
        improved = False
        # try increase
        up = current + step
        down = current - step
        candidates = []
        if up <= high:
            candidates.append(up)
        if down >= low:
            candidates.append(down)
        # evaluate candidates
        for a in candidates:
            candidate = _evaluate_single(inputs, a, env=env, **scan_kwargs)
            # if infeasible, reject this move and continue
            if not (candidate.details and candidate.details.get('feasible')):
                # revert implicit: do nothing
                continue
            # accept if better than current best
            if candidate.climb_time < best.climb_time:
                best = candidate
                current = candidate.wing_area
                improved = True
                last_improvement_iter = iterations
                break
        if not improved:
            # reduce step size
            step /= 2.0
    # If no feasible found at all, ensure best is flagged
    if not (best.details and best.details.get('feasible')):
        # attempt to pick least bad finite result from a coarse grid
        grid = scan_wing_area(inputs, wing_area_range=(low, high), step=max(initial_step, 1.0), env=env, **scan_kwargs)
        if grid:
            # pick smallest climb_time (even if it's the large_penalty)
            best = min(grid, key=lambda r: r.climb_time)
        # Attempt to expand wing area up to structural limit to find feasibility
        structural_max_area = getattr(inputs, 'max_wing_area', None) or scan_kwargs.get('max_wing_area', None) or max(high * 2, high + 100.0)
        expansion_step = max(min_step, initial_step)
        expanded_candidate = _attempt_expand_to_structural_limit(inputs, best.wing_area, structural_max_area, expansion_step, env=env, **scan_kwargs)
        if expanded_candidate is not None:
            # annotate why this candidate was returned
            if expanded_candidate.details is None:
                expanded_candidate.details = {}
            expanded_candidate.details['suggestion'] = 'increased_wing_area_to_reach_feasibility'
            expanded_candidate.details['suggestion_note'] = f'increased wing area searched up to {structural_max_area} m^2'
            return expanded_candidate
        # If still no feasible design, try simple design variations (reduce payload or increase thrust)
        variation_candidate = _attempt_design_variations(inputs, best, (low, structural_max_area), initial_step, min_step, env=env, **scan_kwargs)
        if variation_candidate is not None:
            if variation_candidate.details is None:
                variation_candidate.details = {}
            variation_candidate.details['suggestion'] = 'design_variation_found'
            return variation_candidate
        # Final fallback: annotate best attempt with actionable suggestions so the CLI can present them
        if best.details is None:
            best.details = {}
        best.details.setdefault('suggestions', [])
        # Recommend increasing wing area up to structural limit
        best.details['suggestions'].append({
            'action': 'increase_wing_area',
            'note': f'Try increasing wing area up to {structural_max_area} m^2 (structural limit)'
        })
        # Recommend reducing payload if possible
        declared_min_payload = getattr(inputs, 'min_payload_kg', None)
        if declared_min_payload is not None:
            best.details['suggestions'].append({
                'action': 'reduce_payload',
                'note': f'Try reducing payload to {declared_min_payload} kg or lower'
            })
        else:
            best.details['suggestions'].append({
                'action': 'reduce_payload',
                'note': 'Consider reducing payload to improve climb performance'
            })
        # Recommend increasing thrust
        best.details['suggestions'].append({
            'action': 'increase_thrust',
            'note': 'Consider higher-thrust engines or engine uprates (e.g. +10% or +25%)'
        })
    return best


def find_best_wing(
    inputs: AircraftInputs,
    bounds=(20.0, 200.0),
    method: str = "progressive",
    step: float = 5.0,
    env=None,
    **scan_kwargs,
) -> SizingResult:
    if method == 'grid':
        results = scan_wing_area(inputs, wing_area_range=bounds, step=step, env=env, **scan_kwargs)
        feasible = [r for r in results if r.details and r.details.get('feasible')]
        if feasible:
            best = min(feasible, key=lambda r: r.climb_time)
        else:
            best = min(results, key=lambda r: r.climb_time)
        return best
    else:
        # progressive hill-climb
        return progressive_optimize(inputs, bounds=bounds, initial_step=step, env=env, **scan_kwargs)

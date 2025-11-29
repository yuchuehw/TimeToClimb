"""Performance estimation helpers and key equations (ENGLISH ENGINEERING UNITS)

This module uses ENGLISH ENGINEERING UNITS throughout:
- Length: feet (ft)
- Force: pounds (lbs)
- Mass: slugs
- Temperature: Rankine (°R)
- Density: slug/ft^3
- Pressure: lb/ft^2

This module includes:
- ISA approximations (troposphere) in English units
- Pitot/static relations for IAS/TAS and Mach
- Skin friction CF, parasite and induced drag calculations
- Best L/D and minimum power speed formulas
- An improved estimate_climb_time that searches for a positive ROC across speeds

Key equations (implemented):
- rho(h), P(h), T(h) in troposphere (English units)
- V_IAS = sqrt(2*(pt - ps)/rho0)
- V_TAS = sqrt(2*(pt - ps)/rho)
- M from pitot/static: M = sqrt(2/(gamma-1)*( (pt/ps)^((gamma-1)/gamma) - 1))
- Skin friction (turbulent): Cf = 0.074 / Re^{1/5}
- Induced drag: C_Di = C_L^2 / (pi * e * AR)
- Parasite drag (approx): C_Dp = (S_wet * Cf) / S
- Best L/D and V_{L/Dmax}
"""
from __future__ import annotations

import math
from .constants import g, R_air, SEA_LEVEL_DENSITY, SEA_LEVEL_PRESSURE, SEA_LEVEL_TEMP
from .aero import compute_lift_coefficient, total_drag

# Physical constants
G = 32.174  # ft/s^2 (duplicate for clarity)
G0 = G
GAMMA = 1.4

# ISA troposphere parameters (ENGLISH ENGINEERING UNITS)
T0 = 518.67  # °R (59°F = 518.67°R)
P0 = 2116.22  # lb/ft^2
LAPSE = -0.003566  # °R/ft (troposphere lapse rate)
TROPOPAUSE_ALT = 36089.0  # ft (11,000 m)


def temp_at_altitude(h: float) -> float:
    """ISA temperature at altitude h (ft) in troposphere. Returns °R."""
    if h < TROPOPAUSE_ALT:
        return T0 + LAPSE * h
    else:
        # isothermal stratosphere
        return T0 + LAPSE * TROPOPAUSE_ALT


def pressure_at_altitude(h: float) -> float:
    """ISA pressure at altitude h (ft) in troposphere. Returns lb/ft^2."""
    if h < TROPOPAUSE_ALT:
        exponent = -G0 / (LAPSE * R_air)
        return P0 * (1 + (LAPSE / T0) * h) ** exponent
    else:
        # stratosphere (isothermal)
        T_trop = T0 + LAPSE * TROPOPAUSE_ALT
        P_trop = P0 * (1 + (LAPSE / T0) * TROPOPAUSE_ALT) ** (-G0 / (LAPSE * R_air))
        return P_trop * math.exp(-G0 * (h - TROPOPAUSE_ALT) / (R_air * T_trop))


def density_at_altitude(h: float) -> float:
    """ISA density at altitude h (ft). Returns slug/ft^3."""
    T = temp_at_altitude(h)
    p = pressure_at_altitude(h)
    return p / (R_air * T)


def ias_from_pt_ps(pt: float, ps: float, rho0: float = SEA_LEVEL_DENSITY) -> float:
    """Indicated airspeed (ft/s) from pitot and static pressures using incompressible relation."""
    dp = float(pt) - float(ps)
    if dp <= 0.0:
        return 0.0
    return math.sqrt(2.0 * dp / rho0)


def tas_from_pt_ps(pt: float, ps: float, rho: float) -> float:
    """True airspeed (ft/s) from pitot and static pressures using local density."""
    dp = float(pt) - float(ps)
    if dp <= 0.0:
        return 0.0
    return math.sqrt(2.0 * dp / rho)


def mach_from_pt_ps(pt: float, ps: float, gamma: float = GAMMA) -> float:
    """Mach number from total and static pressures (isentropic relation)."""
    if ps <= 0 or pt <= ps:
        return 0.0
    ratio = pt / ps
    exponent = (gamma - 1.0) / gamma
    val = (ratio ** exponent - 1.0) * (2.0 / (gamma - 1.0))
    return math.sqrt(max(0.0, val))


def reynolds_number(rho: float, V: float, c: float, mu: float = 3.7373e-7) -> float:
    """Reynolds number (use dynamic viscosity mu in slug/(ft·s)). Default mu at 59°F."""
    if c <= 0 or V <= 0:
        return 0.0
    return rho * V * c / mu


def skin_friction_cf_turbulent(Re: float) -> float:
    """Turbulent flat-plate skin friction approximation: Cf = 0.074 / Re^{1/5} (valid for high Re)."""
    if Re <= 0:
        return 0.0
    return 0.074 / (Re ** 0.2)


def parasite_cd_from_wet(Cf: float, S_wet: float, S_ref: float) -> float:
    """Estimate parasite drag coefficient from wetted area and skin friction: C_Dp = (S_wet * Cf) / S_ref."""
    if S_ref <= 0:
        return 0.0
    return Cf * (S_wet / S_ref)


def induced_drag_coeff(CL: float, AR: float, e: float) -> float:
    """Induced drag coefficient: C_Di = CL^2 / (pi * e * AR)"""
    if AR <= 0 or e <= 0:
        return 0.0
    return (CL * CL) / (math.pi * e * AR)


def best_L_over_D_and_CL(Cd0: float, AR: float, e: float) -> tuple[float, float]:
    """Return (L/D)_max and the CL at which it occurs.

    Using: k = 1/(pi*e*AR); CL_best = sqrt(Cd0/k); (L/D)_max = 1/(2*sqrt(Cd0*k))
    """
    k = 1.0 / (math.pi * e * AR)
    CL_best = math.sqrt(max(0.0, Cd0 / k)) if k > 0 else 0.0
    L_over_D_max = 1.0 / (2.0 * math.sqrt(Cd0 * k)) if Cd0 > 0 and k > 0 else 0.0
    return L_over_D_max, CL_best


def speed_for_best_LD(W: float, rho: float, S: float, Cd0: float, AR: float, e: float) -> float:
    """V_{(L/D)max} = sqrt( (2W)/(rho S) * sqrt(k/Cd0) ). W in lbs, rho in slug/ft^3, S in ft^2."""
    if S <= 0 or rho <= 0:
        return 0.0
    k = 1.0 / (math.pi * e * AR)
    factor = math.sqrt(k / Cd0) if Cd0 > 0 else 1.0
    return math.sqrt((2.0 * W) / (rho * S) * factor)


def min_power_speed(V_LD_max: float) -> float:
    """V_min_power ≈ 0.76 * V_{(L/D)max} (empirical)"""
    return 0.76 * V_LD_max


def power_required(W: float, S: float, rho: float, V: float, Cd0: float, k: float) -> float:
    """Return power required (ft·lb/s) at speed V to overcome drag and produce lift for weight W.

    Using: CL = W/(qS), q = 0.5 rho V^2, D = C_D * q * S, P = D * V
    Here we approximate C_D = Cd0 + k CL^2
    W in lbs, S in ft^2, rho in slug/ft^3, V in ft/s
    """
    if V <= 0 or S <= 0 or rho <= 0:
        return float('inf')
    CL = W / (0.5 * rho * V * V * S)
    q = 0.5 * rho * V * V
    Cd = Cd0 + k * CL * CL
    D = Cd * q * S
    return D * V


def available_power_from_thrust(engine_thrust: float, engine_count: int, V: float, altitude: float = 0.0) -> float:
    """Available power (ft·lb/s) from thrust. engine_thrust in lbs, V in ft/s, altitude in ft."""
    t = engine_nominal_thrust(engine_thrust, altitude=altitude)
    total_t = t * engine_count
    return total_t * V


# bring in engine_nominal_thrust while avoiding circular import at top
from .propulsion import engine_nominal_thrust


def climb_rate(W: float, power_avail: float, power_req: float) -> float:
    """Vertical speed (ft/s) achievable given available and required power

    Using excess power: ROC = (P_avail - P_req) / W
    W is weight in lbs, power in ft·lb/s
    """
    if W <= 0:
        raise ValueError("W must be positive (lbs)")
    return max(0.0, (power_avail - power_req) / W)


def estimate_climb_time(inputs, wing_area: float, env: dict | None = None, dz: float = 1000.0) -> float:
    """Estimate time to climb from inputs.climb_from to inputs.climb_to (both in ft).

    Improvements over previous version:
    - At each altitude step, search over a speed grid to find the best (maximum) ROC
      within reasonable limits. This avoids returning inf when a different climb speed would allow a positive ROC.
    - If no positive ROC is found at any altitude, return float('inf') to indicate infeasible climb.

    Notes:
    - inputs.weight is expected to be in lbs
    - All distances in ft, speeds in ft/s
    """
    if env is None:
        env = {}
    rho0 = SEA_LEVEL_DENSITY
    # choose climb speed base (ft/s)
    V_cruise = inputs.cruise_speed or inputs.climb_speed or 400.0  # ft/s default
    # interpret weight (lbs)
    W = inputs.weight if inputs.weight is not None else 50000.0  # lbs

    z0 = inputs.climb_from
    z1 = inputs.climb_to
    z = z0
    time = 0.0
    # determine mean aerodynamic chord for Reynolds estimate (approx S/b)
    AR = getattr(inputs, 'aspect_ratio', 9.0)
    b = math.sqrt(AR * wing_area)
    c_mean = wing_area / b if b > 0 else 1.0

    # speed search bounds: from 1.05*V_stall to 2.0*V_cruise (expanded)
    CL_max = inputs.CL_max or 1.5
    rho = density_at_altitude(0.0)
    V_stall = math.sqrt(2.0 * W / (rho * wing_area * CL_max)) if wing_area > 0 else V_cruise * 0.2
    V_min_search = max(1.05 * V_stall, 0.5 * V_cruise)
    V_max_search = max(2.0 * V_cruise, V_min_search + 50.0)
    # fine speed grid
    speed_steps = max(12, int((V_max_search - V_min_search) // 10 + 1))
    speeds = [V_min_search + i * (V_max_search - V_min_search) / max(1, speed_steps - 1) for i in range(speed_steps)]

    while z < z1:
        rho = density_at_altitude(z)
        best_roc = -1.0
        best_speed = None
        # search speeds to maximize ROC
        for V in speeds:
            p_req = power_required(W, wing_area, rho, V, inputs.Cd0, inputs.k)
            p_avail = available_power_from_thrust(inputs.engine_thrust, inputs.engine_count, V, altitude=z)
            roc = climb_rate(W, p_avail, p_req)
            if roc > best_roc:
                best_roc = roc
                best_speed = V
        # if no positive roc, try expanding speed range
        if best_roc <= 0.0:
            V_max_expand = min(3.0 * V_cruise, 1000.0)
            extra_steps = 10
            for j in range(extra_steps):
                V_try = V_max_search + (j + 1) * (V_max_expand - V_max_search) / extra_steps
                p_req = power_required(W, wing_area, rho, V_try, inputs.Cd0, inputs.k)
                p_avail = available_power_from_thrust(inputs.engine_thrust, inputs.engine_count, V_try, altitude=z)
                roc = climb_rate(W, p_avail, p_req)
                if roc > best_roc:
                    best_roc = roc
                    best_speed = V_try
            if best_roc <= 0.0:
                return float('inf')
        # integrate using best roc
        dt = dz / best_roc
        time += dt
        z += dz
    return time


def compute_l_over_d(W: float, S: float, rho: float, V: float, Cd0: float, k: float) -> float:
    """Estimate L/D at given condition using CL and drag model."""
    CL = compute_lift_coefficient(W, rho, V, S)
    q = 0.5 * rho * V * V
    D = total_drag(Cd0, k, CL, q, S)
    L = W
    return L / D if D > 0 else 0.0


def estimate_takeoff_speed(W: float, S: float, CL_max: float, rho: float = None) -> float:
    """Estimate takeoff (rotation) speed as 1.2 * V_stall where V_stall = sqrt(2W/(rho*S*CL_max)). Returns ft/s."""
    if rho is None:
        rho = density_at_altitude(0.0)
    if CL_max is None or CL_max <= 0:
        CL_max = 1.5
    V_stall = math.sqrt(2.0 * W / (rho * S * CL_max))
    return 1.2 * V_stall


def estimate_takeoff_run(V_rot: float, W: float, thrust: float, mu: float = 0.02, g_local: float = g) -> float:
    """Very simplified takeoff ground roll estimate using constant acceleration: a = (T - mu*W)*g/W
    Return distance using V^2 = 2*a*s -> s = V^2 / (2*a).

    thrust and W in lbs, V_rot in ft/s, returns distance in ft.
    """
    a = max(0.1, (thrust - mu * W) * g_local / W)
    s = V_rot * V_rot / (2.0 * a)
    return s


def performance_metrics(inputs, wing_area: float) -> dict:
    """Return a dictionary of performance metrics for a given wing area.

    Metrics include: L/D at cruise, estimated SFC (if provided), takeoff speed, takeoff runway, wing loading, etc.
    All in English Engineering units.
    """
    rho0 = density_at_altitude(0.0)
    V = inputs.cruise_speed or inputs.climb_speed or 400.0  # ft/s
    W = inputs.weight if inputs.weight is not None else 50000.0  # lbs

    # L/D
    AR = getattr(inputs, 'aspect_ratio', 9.0)
    e = getattr(inputs, 'e', 0.85)
    L_over_D = compute_l_over_d(W, wing_area, rho0, V, inputs.Cd0, inputs.k)

    # SFC and fuel flow
    total_thrust = engine_nominal_thrust(inputs.engine_thrust, altitude=0.0) * inputs.engine_count
    sfc = inputs.sfc if inputs.sfc is not None else 0.5  # lb/(lb·hr) default
    mdot = sfc * total_thrust  # lb/hr fuel flow

    # wing loading (lb/ft^2)
    wing_loading = W / wing_area if wing_area > 0 else float('inf')

    # takeoff
    CL_max = inputs.CL_max or 1.6
    V_rot = estimate_takeoff_speed(W, wing_area, CL_max, rho=rho0)
    runway = estimate_takeoff_run(V_rot, W, total_thrust)

    # geometric
    b = math.sqrt(AR * wing_area) if AR > 0 else 0.0
    c_mean = wing_area / b if b > 0 else 0.0

    return {
        'L_over_D': L_over_D,
        'sfc': sfc,
        'fuel_flow_lb_hr': mdot,
        'wing_loading_lb_ft2': wing_loading,
        'V_rot_ft_s': V_rot,
        'V_rot_knots': V_rot / 1.687,
        'takeoff_run_ft': runway,
        'total_thrust_lbs': total_thrust,
        'aspect_ratio': AR,
        'span_ft': b,
        'mean_chord_ft': c_mean,
    }


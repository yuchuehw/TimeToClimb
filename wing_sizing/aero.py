"""Aerodynamic helper functions"""


def compute_lift_coefficient(W: float, rho: float, V: float, S: float) -> float:
    """Compute CL required to support weight W at speed V and area S. W in N, rho kg/m3, V m/s."""
    if V <= 0 or S <= 0:
        raise ValueError("V and S must be positive")
    q = 0.5 * rho * V * V
    return W / (q * S)


def compute_drag_coefficient(Cd0: float, k: float, CL: float) -> float:
    return Cd0 + k * CL * CL


def parasite_drag(Cd0: float, S: float, q: float) -> float:
    return Cd0 * S * q


def induced_drag(k: float, CL: float, q: float, S: float) -> float:
    return k * CL * CL * q * S


def total_drag(Cd0: float, k: float, CL: float, q: float, S: float) -> float:
    return parasite_drag(Cd0, S, q) + induced_drag(k, CL, q, S)

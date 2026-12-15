"""N-channel JFET self-bias analyzer.

Units used throughout: volts (V), milliamps (mA), and kilo-ohms (kOhm).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class JFETInputs:
    """Normalized circuit inputs."""

    vdd_v: float
    rd_kohm: float
    rs_kohm: float
    idss_ma: float
    vp_v: float


@dataclass(frozen=True)
class QPoint:
    """DC operating point and the roots of the self-bias quadratic."""

    vgsq_v: float
    idq_ma: float
    vdsq_v: float
    region: str
    roots_ma: list[float]
    selected_root_ma: float


def transfer_curve(
    vp_v: float, idss_ma: float, n: int = 201
) -> tuple[list[float], list[float]]:
    """Return ``(vgs, id)`` points for the Shockley transfer characteristic."""
    if n < 2:
        raise ValueError("n must be >= 2")
    vgs_values = [vp_v + (0.0 - vp_v) * index / (n - 1) for index in range(n)]
    id_values = [idss_ma * (1.0 - vgs / vp_v) ** 2 for vgs in vgs_values]
    return vgs_values, id_values

"""N-channel JFET self-bias analyzer.

Units used throughout: volts (V), milliamps (mA), and kilo-ohms (kOhm).
"""

from __future__ import annotations

import math
import warnings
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


def validate_inputs(
    vdd_v: float,
    rd_kohm: float,
    rs_kohm: float,
    idss_ma: float,
    vp_v: float,
) -> JFETInputs:
    """Validate circuit values and normalize ``VP`` to a negative voltage."""
    values = {
        "VDD": vdd_v,
        "RD": rd_kohm,
        "RS": rs_kohm,
        "IDSS": idss_ma,
        "VP": vp_v,
    }
    for name, value in values.items():
        if not math.isfinite(value):
            raise ValueError(f"{name} must be a finite number")

    if vdd_v <= 0:
        raise ValueError("VDD must be > 0")
    if rd_kohm < 0:
        raise ValueError("RD must be >= 0")
    if rs_kohm <= 0:
        raise ValueError("RS must be > 0")
    if idss_ma <= 0:
        raise ValueError("IDSS must be > 0")
    if vp_v == 0:
        raise ValueError("VP must be non-zero")
    if vp_v > 0:
        warnings.warn(
            "VP must be negative for an N-channel JFET; using -VP",
            UserWarning,
            stacklevel=2,
        )
        vp_v = -vp_v

    return JFETInputs(
        vdd_v=float(vdd_v),
        rd_kohm=float(rd_kohm),
        rs_kohm=float(rs_kohm),
        idss_ma=float(idss_ma),
        vp_v=float(vp_v),
    )


def transfer_curve(
    vp_v: float, idss_ma: float, n: int = 201
) -> tuple[list[float], list[float]]:
    """Return ``(vgs, id)`` points for the Shockley transfer characteristic."""
    if n < 2:
        raise ValueError("n must be >= 2")
    vgs_values = [vp_v + (0.0 - vp_v) * index / (n - 1) for index in range(n)]
    id_values = [idss_ma * (1.0 - vgs / vp_v) ** 2 for vgs in vgs_values]
    return vgs_values, id_values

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


def classify_region(vds_v: float, vgs_v: float, vp_v: float) -> str:
    """Classify the operating region of an N-channel JFET."""
    if vds_v < 0:
        return "Invalid (VDS < 0)"
    if vgs_v <= vp_v:
        return "Cut-off"
    if vds_v >= vgs_v - vp_v:
        return "Saturation (Pinch-off)"
    return "Ohmic"


def solve_qpoint(inputs: JFETInputs) -> QPoint:
    """Solve the self-bias quadratic and return the physical Q-point."""
    a = inputs.rs_kohm / inputs.vp_v
    coeff_a = inputs.idss_ma * a * a
    coeff_b = 2.0 * inputs.idss_ma * a - 1.0
    coeff_c = inputs.idss_ma
    discriminant = coeff_b * coeff_b - 4.0 * coeff_a * coeff_c
    if discriminant < 0:
        raise ValueError("No real solution for the self-bias quadratic")

    sqrt_discriminant = math.sqrt(discriminant)
    roots = [
        (-coeff_b - sqrt_discriminant) / (2.0 * coeff_a),
        (-coeff_b + sqrt_discriminant) / (2.0 * coeff_a),
    ]

    valid_roots = []
    for root in roots:
        vgs = -root * inputs.rs_kohm
        if root > 0 and inputs.vp_v <= vgs <= 0 and root <= inputs.idss_ma:
            valid_roots.append(root)

    if not valid_roots:
        raise ValueError("No physical Q-point under the saturation model")

    selected_root = min(valid_roots)
    vgsq_v = -selected_root * inputs.rs_kohm
    vdsq_v = inputs.vdd_v - selected_root * (inputs.rd_kohm + inputs.rs_kohm)
    region = classify_region(vdsq_v, vgsq_v, inputs.vp_v)

    return QPoint(
        vgsq_v=vgsq_v,
        idq_ma=selected_root,
        vdsq_v=vdsq_v,
        region=region,
        roots_ma=roots,
        selected_root_ma=selected_root,
    )


def plot_transfer(
    vgs: list[float],
    id_curve: list[float],
    qpoint: QPoint,
    rs_kohm: float,
    path: str,
    show: bool = False,
) -> None:
    """Plot the transfer characteristic, self-bias line, and Q-point."""
    import matplotlib

    if not show:
        matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    figure, axes = plt.subplots(figsize=(8, 5))
    try:
        axes.plot(vgs, id_curve, label="Transfer characteristic")
        bias_id = [-vgs_value / rs_kohm for vgs_value in vgs]
        axes.plot(vgs, bias_id, "--", label="Self-bias line")
        axes.plot(
            qpoint.vgsq_v,
            qpoint.idq_ma,
            "o",
            markersize=8,
            label="Q-point",
        )
        axes.annotate(
            f"Q ({qpoint.vgsq_v:.2f} V, {qpoint.idq_ma:.2f} mA)",
            xy=(qpoint.vgsq_v, qpoint.idq_ma),
            xytext=(10, 10),
            textcoords="offset points",
        )
        axes.set_xlabel("VGS (V)")
        axes.set_ylabel("ID (mA)")
        axes.set_title("N-channel JFET Self-Bias - Transfer Characteristic")
        axes.set_ylim(bottom=0)
        axes.grid(True)
        axes.legend()
        figure.tight_layout()
        figure.savefig(path)
        if show:
            plt.show()
    finally:
        plt.close(figure)

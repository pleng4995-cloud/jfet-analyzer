"""N-channel JFET self-bias analyzer.

Units used throughout: volts (V), milliamps (mA), and kilo-ohms (kOhm).
"""

from __future__ import annotations

import argparse
import math
import sys
import warnings
from collections.abc import Sequence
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
    if coeff_a == 0.0:
        # The quadratic underflowed to a linear equation; the physical limit is ID = IDSS.
        roots = [coeff_c / -coeff_b]
    else:
        large_root = (-coeff_b + sqrt_discriminant) / (2.0 * coeff_a)
        # Stable form for the small root: avoids subtracting nearly equal numbers.
        small_root = (2.0 * coeff_c) / (-coeff_b + sqrt_discriminant)
        roots = [small_root, large_root]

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
            xytext=(-10, 10),
            textcoords="offset points",
            ha="right",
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


def format_report(inputs: JFETInputs, qpoint: QPoint) -> str:
    """Format the Q-point report for the CLI."""
    a = inputs.rs_kohm / inputs.vp_v
    coeff_a = inputs.idss_ma * a * a
    coeff_b = 2.0 * inputs.idss_ma * a - 1.0
    coeff_c = inputs.idss_ma
    sign_b = "+" if coeff_b >= 0 else "-"

    lines = [
        "JFET Self-Bias Analyzer (N-channel)",
        f"Inputs: VDD={inputs.vdd_v:g} V, RD={inputs.rd_kohm:g} kOhm, "
        f"RS={inputs.rs_kohm:g} kOhm, IDSS={inputs.idss_ma:g} mA, "
        f"VP={inputs.vp_v:g} V",
        "",
        f"Quadratic: {coeff_a:.4f}*ID^2 {sign_b} {abs(coeff_b):.4f}*ID "
        f"+ {coeff_c:.4f} = 0",
        "Roots: " + ", ".join(f"ID = {root:.4f} mA" for root in qpoint.roots_ma),
    ]

    rejected_roots = [
        root
        for root in qpoint.roots_ma
        if abs(root - qpoint.selected_root_ma) > 1e-9
    ]
    for root in rejected_roots:
        vgs = -root * inputs.rs_kohm
        reasons = []
        if root <= 0:
            reasons.append("ID <= 0")
        if root > inputs.idss_ma:
            reasons.append("ID > IDSS")
        if not inputs.vp_v <= vgs <= 0:
            reasons.append(f"VGS = {vgs:.4f} V outside [VP, 0]")
        lines.append(
            f"Rejected root: ID = {root:.4f} mA ({'; '.join(reasons)})"
        )

    check_ok = qpoint.vdsq_v >= qpoint.vgsq_v - inputs.vp_v
    lines.extend(
        [
            f"Selected: IDQ = {qpoint.idq_ma:.4f} mA "
            f"(VGSQ = {qpoint.vgsq_v:.4f} V)",
            "",
            "Q-point:",
            f"  VGSQ = {qpoint.vgsq_v:.4f} V",
            f"  IDQ  = {qpoint.idq_ma:.4f} mA",
            f"  VDSQ = {qpoint.vdsq_v:.4f} V",
            f"  Region: {qpoint.region}",
            f"  Check: VDS ({qpoint.vdsq_v:.4f} V) >= VGS - VP "
            f"({qpoint.vgsq_v - inputs.vp_v:.4f} V) -> "
            f"{'OK' if check_ok else 'FAIL'}",
        ]
    )

    if qpoint.region == "Ohmic":
        lines.append(
            "WARNING: Ohmic region - the saturation model is not valid "
            "for this Q-point."
        )
    if qpoint.region == "Invalid (VDS < 0)":
        lines.append("WARNING: VDS < 0 - check VDD, RD, and RS.")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="N-channel JFET self-bias analyzer"
    )
    parser.add_argument(
        "--vdd", type=float, required=True, help="Drain supply voltage [V]"
    )
    parser.add_argument(
        "--rd", type=float, required=True, help="Drain resistor [kOhm]"
    )
    parser.add_argument(
        "--rs", type=float, required=True, help="Source resistor [kOhm]"
    )
    parser.add_argument("--idss", type=float, required=True, help="IDSS [mA]")
    parser.add_argument(
        "--vp",
        type=float,
        required=True,
        help="Pinch-off voltage [V], negative",
    )
    parser.add_argument(
        "--plot", default="transfer_curve.png", help="Plot output path"
    )
    parser.add_argument(
        "--show",
        action="store_true",
        help="Show the plot window after saving",
    )
    args = parser.parse_args(argv)

    try:
        inputs = validate_inputs(
            vdd_v=args.vdd,
            rd_kohm=args.rd,
            rs_kohm=args.rs,
            idss_ma=args.idss,
            vp_v=args.vp,
        )
        qpoint = solve_qpoint(inputs)
        print(format_report(inputs, qpoint))
        vgs, id_curve = transfer_curve(inputs.vp_v, inputs.idss_ma)
        plot_transfer(
            vgs,
            id_curve,
            qpoint,
            inputs.rs_kohm,
            path=args.plot,
            show=args.show,
        )
        print(f"\nTransfer curve saved: {args.plot}")
        return 0
    except ImportError as exc:
        print(
            f"Error: matplotlib is required for plotting ({exc})",
            file=sys.stderr,
        )
        return 1
    except (ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

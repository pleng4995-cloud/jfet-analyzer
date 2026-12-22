"""Pure-Python DC bias and Q-point engine for Lab 06 FET circuits.

Units are consistently V, mA, and kOhm; K is in mA/V^2.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

STATUS_MODEL_VALID = "MODEL_VALID"
STATUS_WARNING_OHMIC = "WARNING_OHMIC"
STATUS_CUTOFF = "CUTOFF"
STATUS_INVALID = "INVALID"
STATUS_NO_PHYSICAL_ROOT = "NO_PHYSICAL_ROOT"

TOL = 1e-9

SUPPORTED_COMBOS = (
    ("jfet", "fixed"),
    ("jfet", "self"),
    ("jfet", "divider"),
    ("dmos", "fixed"),
    ("dmos", "self"),
    ("dmos", "divider"),
    ("emos", "fixed"),
    ("emos", "divider"),
    ("emos", "feedback"),
)

DEVICE_LABELS = {
    "jfet": "JFET",
    "dmos": "d-MOSFET",
    "emos": "e-MOSFET",
}

BIAS_LABELS = {
    "fixed": "Fixed Bias",
    "self": "Self Bias",
    "divider": "Voltage Divider Bias",
    "feedback": "Drain Feedback Bias",
}

BIAS_SUPPORTED = {
    "jfet": ("fixed", "self", "divider"),
    "dmos": ("fixed", "self", "divider"),
    "emos": ("fixed", "divider", "feedback"),
}


@dataclass(frozen=True)
class CircuitInput:
    device: str = "jfet"
    bias: str = "self"
    vdd_v: float = 15.0
    rd_kohm: float = 2.0
    rs_kohm: float = 1.0
    rg_kohm: float = 1000.0
    r1_kohm: float = 200.0
    r2_kohm: float = 100.0
    vg_v: float = 0.0
    idss_ma: float = 8.0
    vp_v: float = -4.0
    vt_v: float = 2.0
    k_ma_per_v2: float = 1.0


@dataclass(frozen=True)
class RootCandidate:
    id_ma: float
    vgs_v: float
    vds_v: float
    accepted: bool
    reason: str = ""


@dataclass(frozen=True)
class QuadraticInfo:
    a: float
    b: float
    c: float
    discriminant: float
    is_linear: bool
    roots: tuple[float, ...]


@dataclass(frozen=True)
class EquationStep:
    title: str
    lines: list[str]


@dataclass(frozen=True)
class SensitivityRow:
    label: str
    param_key: str
    old_value: float
    new_value: float
    unit: str
    status: str
    idq_ma: float | None
    vgsq_v: float | None
    vdsq_v: float | None
    delta_idq_ma: float | None
    delta_vdsq_v: float | None
    query: str


@dataclass
class AnalyzeResult:
    inputs: CircuitInput | None
    device: str
    bias: str
    status: str
    region: str
    message: str
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    idq_ma: float | None = None
    vgsq_v: float | None = None
    vdsq_v: float | None = None
    vg_v: float | None = None
    vs_v: float | None = None
    vd_v: float | None = None
    vth_v: float | None = None
    check_rhs_v: float | None = None
    check_pass: bool | None = None
    selected_root_ma: float | None = None
    roots: list[RootCandidate] = field(default_factory=list)
    quadratic: QuadraticInfo | None = None
    vg_div_v: float | None = None
    equations: list[EquationStep] = field(default_factory=list)
    plot_ready: bool = False


def fmt_num(value: float | None, digits: int = 4) -> str:
    """Format a number for display, normalising negative zero."""
    if value is None:
        return "—"
    value = float(value)
    if not math.isfinite(value):
        return str(value)
    if abs(value) < 0.5 * (10.0 ** (-digits)):
        value = 0.0
    text = f"{value:.{digits}f}"
    if text.startswith("-") and float(text) == 0.0:
        text = text[1:]
    return text


def _finite_error(name: str, value: float) -> str:
    return f"{name} ต้องเป็นจำนวนจริงจำกัด (ได้รับ {value})"


def _range_error(name: str, value: float, rule: str) -> str:
    return f"{name} ต้อง{rule} (ได้รับ {value})"


def validate_inputs(inp: CircuitInput) -> list[str]:
    """Validate input values and the device/bias combination."""
    errors: list[str] = []
    if (inp.device, inp.bias) not in SUPPORTED_COMBOS:
        supported = ", ".join(f"{d}/{b}" for d, b in SUPPORTED_COMBOS)
        errors.append(
            f"ไม่รองรับ device/bias: {inp.device}/{inp.bias} "
            f"(รองรับเฉพาะ: {supported})"
        )
        return errors

    numeric_fields = [
        ("VDD", inp.vdd_v),
        ("RD", inp.rd_kohm),
        ("RG", inp.rg_kohm),
    ]
    if inp.bias in ("self", "divider"):
        numeric_fields.append(("RS", inp.rs_kohm))
    if inp.bias == "divider":
        numeric_fields.extend([("R1", inp.r1_kohm), ("R2", inp.r2_kohm)])
    if inp.bias == "fixed":
        numeric_fields.append(("VG", inp.vg_v))
    if inp.device in ("jfet", "dmos"):
        numeric_fields.extend([("IDSS", inp.idss_ma), ("VP", inp.vp_v)])
    else:
        numeric_fields.extend([("VT", inp.vt_v), ("K", inp.k_ma_per_v2)])

    finite = True
    for name, value in numeric_fields:
        if not isinstance(value, (int, float)) or not math.isfinite(float(value)):
            errors.append(_finite_error(name, value))
            finite = False

    if not finite:
        return errors

    if not (0.0 < inp.vdd_v <= 100.0):
        errors.append(_range_error("VDD", inp.vdd_v, "อยู่ในช่วง (0, 100] V"))
    if not (0.0 < inp.rd_kohm <= 100000.0):
        errors.append(_range_error("RD", inp.rd_kohm, "อยู่ในช่วง (0, 100000] kΩ"))
    if not (0.0 < inp.rg_kohm <= 100000.0):
        errors.append(_range_error("RG", inp.rg_kohm, "อยู่ในช่วง (0, 100000] kΩ"))

    if inp.bias == "self":
        if not (0.0 < inp.rs_kohm <= 100000.0):
            errors.append(_range_error("RS", inp.rs_kohm, "อยู่ในช่วง (0, 100000] kΩ สำหรับ Self Bias"))
    elif inp.bias == "divider":
        if not (0.0 <= inp.rs_kohm <= 100000.0):
            errors.append(_range_error("RS", inp.rs_kohm, "อยู่ในช่วง [0, 100000] kΩ"))

    if inp.bias == "divider":
        if not (0.0 < inp.r1_kohm <= 100000.0):
            errors.append(_range_error("R1", inp.r1_kohm, "อยู่ในช่วง (0, 100000] kΩ"))
        if not (0.0 < inp.r2_kohm <= 100000.0):
            errors.append(_range_error("R2", inp.r2_kohm, "อยู่ในช่วง (0, 100000] kΩ"))

    if inp.bias == "fixed":
        if not (-100.0 <= inp.vg_v <= 100.0):
            errors.append(_range_error("VG", inp.vg_v, "อยู่ในช่วง [-100, 100] V"))
        if inp.device == "jfet" and inp.vg_v > 0.0:
            errors.append(
                "JFET Fixed: VG > 0 ทำให้ gate junction forward bias "
                f"(ไม่รองรับ; ได้รับ VG={inp.vg_v})"
            )

    if inp.device in ("jfet", "dmos"):
        if not (0.0 < inp.idss_ma <= 1000.0):
            errors.append(_range_error("IDSS", inp.idss_ma, "อยู่ในช่วง (0, 1000] mA"))
        if not (-100.0 <= inp.vp_v < 0.0):
            errors.append(_range_error("VP", inp.vp_v, "อยู่ในช่วง [-100, 0) V"))
    else:
        if not (0.0 < inp.vt_v <= 20.0):
            errors.append(_range_error("VT", inp.vt_v, "อยู่ในช่วง (0, 20] V"))
        if not (0.0 < inp.k_ma_per_v2 <= 100.0):
            errors.append(_range_error("K", inp.k_ma_per_v2, "อยู่ในช่วง (0, 100] mA/V²"))

    return errors


def device_law_ma(inp: CircuitInput, vgs_v: float) -> float:
    """Evaluate the device transfer law in mA at a given VGS."""
    if inp.device in ("jfet", "dmos"):
        if vgs_v <= inp.vp_v + TOL:
            return 0.0
        term = 1.0 - vgs_v / inp.vp_v
        return inp.idss_ma * term * term
    if inp.device == "emos":
        if vgs_v <= inp.vt_v + TOL:
            return 0.0
        overdrive = vgs_v - inp.vt_v
        return inp.k_ma_per_v2 * overdrive * overdrive
    return 0.0


def effective_rs_kohm(inp: CircuitInput) -> float:
    """Return the effective source resistance for DC bias equations."""
    if inp.bias in ("self", "divider"):
        return float(inp.rs_kohm)
    return 0.0


def bias_constants(inp: CircuitInput) -> tuple[float, float]:
    """Return (a, b) for the bias line VGS = a - b * ID."""
    if inp.bias == "fixed":
        return (float(inp.vg_v), 0.0)
    if inp.bias == "self":
        return (0.0, float(inp.rs_kohm))
    if inp.bias == "divider":
        denom = inp.r1_kohm + inp.r2_kohm
        vg = inp.vdd_v * inp.r2_kohm / denom if denom > 0.0 else 0.0
        return (float(vg), float(inp.rs_kohm))
    if inp.bias == "feedback":
        return (float(inp.vdd_v), float(inp.rd_kohm))
    return (0.0, 0.0)


def quadratic_coefficients(inp: CircuitInput, a: float, b: float) -> tuple[float, float, float]:
    """Return (A, B, C) of A*ID^2 + B*ID + C = 0 for the circuit."""
    if inp.device in ("jfet", "dmos"):
        u = 1.0 - a / inp.vp_v
        v = b / inp.vp_v
        A = inp.idss_ma * v * v
        B = 2.0 * inp.idss_ma * u * v - 1.0
        C = inp.idss_ma * u * u
        return (A, B, C)
    if inp.device == "emos":
        w = a - inp.vt_v
        A = inp.k_ma_per_v2 * b * b
        B = -2.0 * inp.k_ma_per_v2 * w * b - 1.0
        C = inp.k_ma_per_v2 * w * w
        return (A, B, C)
    raise ValueError(f"unknown device: {inp.device!r}")


def solve_quadratic(a: float, b: float, c: float) -> tuple[list[float], float, bool]:
    """Solve a*x^2 + b*x + c = 0 with a stable root formula.

    Returns (roots, discriminant, is_linear). Roots are deduplicated and
    sorted by absolute magnitude ascending.
    """
    discriminant = b * b - 4.0 * a * c
    tol_d = 1e-12 * (b * b + abs(4.0 * a * c) + 1.0)
    is_linear = abs(a) <= 1e-15
    if discriminant < -tol_d:
        return ([], discriminant, is_linear)
    if discriminant < 0.0:
        discriminant = 0.0
    if is_linear:
        if abs(b) <= 1e-15:
            return ([], discriminant, True)
        return ([-c / b], discriminant, True)

    s = math.sqrt(discriminant)
    if b >= 0.0:
        q = -0.5 * (b + s)
    else:
        q = -0.5 * (b - s)

    if abs(q) <= 1e-15:
        roots = [-b / (2.0 * a)]
    else:
        roots = [q / a, c / q]

    roots.sort(key=abs)
    deduped: list[float] = []
    for root in roots:
        if root == 0.0:
            root = 0.0
        if not deduped:
            deduped.append(root)
            continue
        prev = deduped[-1]
        close = math.isclose(root, prev, rel_tol=1e-9, abs_tol=1e-12)
        if not close:
            deduped.append(root)
    return (deduped, discriminant, False)


def invalid_result(device: str, bias: str, errors: list[str]) -> AnalyzeResult:
    """Build an INVALID result with no Q-point and no plots."""
    error_list = list(errors)
    message = "ไม่สามารถคำนวณได้: " + "; ".join(error_list) if error_list else "ไม่สามารถคำนวณได้"
    return AnalyzeResult(
        inputs=None,
        device=device,
        bias=bias,
        status=STATUS_INVALID,
        region="Invalid",
        message=message,
        errors=error_list,
        plot_ready=False,
    )

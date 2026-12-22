"""Pure-Python DC bias and Q-point engine for Lab 06 FET circuits.

Units are consistently V, mA, and kOhm; K is in mA/V^2.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from urllib.parse import urlencode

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


FIELD_ATTRS = {
    "vdd": "vdd_v",
    "rd": "rd_kohm",
    "rs": "rs_kohm",
    "rg": "rg_kohm",
    "r1": "r1_kohm",
    "r2": "r2_kohm",
    "vg": "vg_v",
    "idss": "idss_ma",
    "vp": "vp_v",
    "vt": "vt_v",
    "k": "k_ma_per_v2",
}


def _query_keys_for(device: str, bias: str) -> list[str]:
    keys = ["vdd", "rd"]
    if device in ("jfet", "dmos"):
        keys.extend(["idss", "vp"])
    elif device == "emos":
        keys.extend(["vt", "k"])
    if bias == "fixed":
        keys.extend(["vg", "rg"])
    elif bias == "self":
        keys.extend(["rs", "rg"])
    elif bias == "divider":
        keys.extend(["r1", "r2", "rs"])
    elif bias == "feedback":
        keys.append("rg")
    return keys


def to_query(inp: CircuitInput) -> str:
    """Build the full query string (without '?') for a circuit input."""
    params: list[tuple[str, str]] = [
        ("device", inp.device),
        ("bias", inp.bias),
    ]
    for key in _query_keys_for(inp.device, inp.bias):
        attr = FIELD_ATTRS[key]
        value = format(float(getattr(inp, attr)), "g")
        params.append((key, value))
    return urlencode(params)


def sensitivity_study(base: AnalyzeResult) -> list[SensitivityRow]:
    """Perturb a valid/cutoff result and return sensitivity rows."""
    if base.inputs is None or base.idq_ma is None:
        return []
    if base.status not in (STATUS_MODEL_VALID, STATUS_WARNING_OHMIC, STATUS_CUTOFF):
        return []

    inp = base.inputs
    rows: list[SensitivityRow] = []

    def add_row(
        label: str,
        param_key: str,
        old_value: float,
        new_value: float,
        unit: str,
    ) -> None:
        attr = FIELD_ATTRS[param_key]
        new_input = replace(inp, **{attr: new_value})
        res = analyze(new_input)
        delta_idq = (
            res.idq_ma - base.idq_ma
            if res.idq_ma is not None and base.idq_ma is not None
            else None
        )
        delta_vdsq = (
            res.vdsq_v - base.vdsq_v
            if res.vdsq_v is not None and base.vdsq_v is not None
            else None
        )
        rows.append(
            SensitivityRow(
                label=label,
                param_key=param_key,
                old_value=float(old_value),
                new_value=float(new_value),
                unit=unit,
                status=res.status,
                idq_ma=res.idq_ma,
                vgsq_v=res.vgsq_v,
                vdsq_v=res.vdsq_v,
                delta_idq_ma=delta_idq,
                delta_vdsq_v=delta_vdsq,
                query=to_query(new_input),
            )
        )

    add_row("VDD -10%", "vdd", inp.vdd_v, inp.vdd_v * 0.9, "V")
    add_row("VDD +10%", "vdd", inp.vdd_v, inp.vdd_v * 1.1, "V")

    if inp.bias in ("self", "divider") and inp.rs_kohm > 0.0:
        add_row("RS -20%", "rs", inp.rs_kohm, inp.rs_kohm * 0.8, "kΩ")
        add_row("RS +20%", "rs", inp.rs_kohm, inp.rs_kohm * 1.2, "kΩ")

    if inp.bias == "fixed":
        add_row("VG -1 V", "vg", inp.vg_v, inp.vg_v - 1.0, "V")
        add_row("VG +1 V", "vg", inp.vg_v, inp.vg_v + 1.0, "V")

    if inp.bias == "divider":
        add_row("R2 -10%", "r2", inp.r2_kohm, inp.r2_kohm * 0.9, "kΩ")
        add_row("R2 +10%", "r2", inp.r2_kohm, inp.r2_kohm * 1.1, "kΩ")

    if inp.bias == "feedback":
        add_row("RD -20%", "rd", inp.rd_kohm, inp.rd_kohm * 0.8, "kΩ")
        add_row("RD +20%", "rd", inp.rd_kohm, inp.rd_kohm * 1.2, "kΩ")

    if inp.device == "emos":
        add_row("VT -10%", "vt", inp.vt_v, inp.vt_v * 0.9, "V")
        add_row("VT +10%", "vt", inp.vt_v, inp.vt_v * 1.1, "V")
        add_row("K -10%", "k", inp.k_ma_per_v2, inp.k_ma_per_v2 * 0.9, "mA/V²")
        add_row("K +10%", "k", inp.k_ma_per_v2, inp.k_ma_per_v2 * 1.1, "mA/V²")

    return rows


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


def _build_equations(
    inp: CircuitInput,
    result: AnalyzeResult,
    a: float,
    b: float,
    vth: float,
    vg_div: float | None,
) -> list[EquationStep]:
    """Build the five equation steps shown in the UI and validation docs."""
    steps: list[EquationStep] = []

    if inp.device in ("jfet", "dmos"):
        name = "JFET" if inp.device == "jfet" else "d-MOSFET"
        domain = (
            "Domain: VP <= VGS <= 0 (VGS > 0 is INVALID)"
            if inp.device == "jfet"
            else "Domain: VGS >= VP"
        )
        step1_lines = [
            f"{name} Shockley law: ID = IDSS * (1 - VGS/VP)^2",
            f"IDSS = {fmt_num(inp.idss_ma)} mA, VP = {fmt_num(inp.vp_v)} V",
            f"Substitute: ID = {fmt_num(inp.idss_ma)} * (1 - VGS / ({fmt_num(inp.vp_v)}))^2 mA",
            domain,
        ]
    else:
        step1_lines = [
            "e-MOSFET square law: ID = K * (VGS - VT)^2",
            f"K = {fmt_num(inp.k_ma_per_v2)} mA/V^2, VT = {fmt_num(inp.vt_v)} V",
            f"Substitute: ID = {fmt_num(inp.k_ma_per_v2)} * (VGS - ({fmt_num(inp.vt_v)}))^2 mA",
            "Domain: VGS > VT (VGS <= VT is Cutoff)",
        ]
    steps.append(EquationStep("1. Device Law", step1_lines))

    bias_lines = [
        f"Bias relation: VGS = a - b*ID, a = {fmt_num(a)} V, b = {fmt_num(b)} kOhm"
    ]
    if inp.bias == "fixed":
        bias_lines.extend(
            [
                "Fixed bias: VGS = VG (RS = 0 kOhm, source grounded)",
                f"VG = {fmt_num(inp.vg_v)} V",
                f"RG = {fmt_num(inp.rg_kohm)} kOhm: IG ~ 0, no DC effect",
            ]
        )
    elif inp.bias == "self":
        bias_lines.extend(
            [
                "Self bias: VG = 0 V, VGS = -ID * RS",
                f"RS = {fmt_num(inp.rs_kohm)} kOhm",
                f"RG = {fmt_num(inp.rg_kohm)} kOhm: IG ~ 0, no DC effect",
            ]
        )
    elif inp.bias == "divider":
        bias_lines.extend(
            [
                "Divider bias: VG = VDD * R2 / (R1 + R2)",
                f"VG = {fmt_num(inp.vdd_v)} * {fmt_num(inp.r2_kohm)} / "
                f"({fmt_num(inp.r1_kohm)} + {fmt_num(inp.r2_kohm)}) = {fmt_num(vg_div)} V",
                f"VGS = VG - ID * RS, RS = {fmt_num(inp.rs_kohm)} kOhm",
                "Gate current IG ~ 0: no DC loading on divider",
            ]
        )
    elif inp.bias == "feedback":
        bias_lines.extend(
            [
                "Feedback bias: VG = VD",
                "VGS = VDD - ID * RD (RS = 0 kOhm, source grounded)",
                f"VGS = {fmt_num(inp.vdd_v)} - ID * {fmt_num(inp.rd_kohm)}",
                f"RG = {fmt_num(inp.rg_kohm)} kOhm: IG ~ 0, no DC effect",
            ]
        )
    steps.append(EquationStep("2. Bias Relation", bias_lines))

    if result.status == STATUS_CUTOFF:
        step3_lines = [
            f"Cutoff check: VGS at ID=0 is a = {fmt_num(a)} V <= Vth = {fmt_num(vth)} V",
            "Cutoff: IDQ = 0.0000 mA, no quadratic needed",
        ]
        steps.append(EquationStep("3. Cutoff Check", step3_lines))
    else:
        quad = result.quadratic
        step3_lines = [
            "Quadratic form: A*ID^2 + B*ID + C = 0",
        ]
        if quad is not None:
            step3_lines.extend(
                [
                    f"A = {fmt_num(quad.a, 6)}",
                    f"B = {fmt_num(quad.b, 6)}",
                    f"C = {fmt_num(quad.c, 6)}",
                    f"Coefficients: {fmt_num(quad.a)}*ID^2 + ({fmt_num(quad.b)})*ID + "
                    f"({fmt_num(quad.c)}) = 0",
                ]
            )
            if quad.is_linear:
                step3_lines.append("Linear fallback (A=0): ID = -C/B")
            else:
                step3_lines.append(
                    f"Discriminant: D = B^2 - 4*A*C = {fmt_num(quad.discriminant, 6)}"
                )
            if quad.roots:
                step3_lines.append(
                    "Roots: "
                    + ", ".join(f"ID = {fmt_num(root, 6)} mA" for root in quad.roots)
                )
            else:
                step3_lines.append("Roots: none (no real roots)")
        steps.append(EquationStep("3. Quadratic Equation", step3_lines))

    step4_lines: list[str] = []
    if result.status == STATUS_CUTOFF:
        step4_lines.append("Cutoff: IDQ = 0 mA; no active root.")
    elif result.roots:
        for candidate in result.roots:
            verdict = "ACCEPT" if candidate.accepted else "REJECT"
            step4_lines.append(
                f"ID = {fmt_num(candidate.id_ma, 6)} mA -> "
                f"VGS = {fmt_num(candidate.vgs_v)} V, VDS = {fmt_num(candidate.vds_v)} V -> "
                f"{verdict}: {candidate.reason}"
            )
        if result.selected_root_ma is not None:
            step4_lines.append(
                f"Selected: IDQ = {fmt_num(result.selected_root_ma)} mA "
                "(lowest accepted ID)"
            )
        else:
            step4_lines.append("No physical Q-point: all candidate roots rejected")
    else:
        step4_lines.append("No real roots from quadratic; no Q-point")
    steps.append(EquationStep("4. Root Selection", step4_lines))

    if result.status == STATUS_CUTOFF:
        step5_lines = [
            f"VG = {fmt_num(result.vg_v)} V, VS = 0.0000 V, VD = {fmt_num(result.vd_v)} V",
            f"VGSQ = {fmt_num(result.vgsq_v)} V, VDSQ = {fmt_num(result.vdsq_v)} V",
            "Region: Cutoff (IDQ = 0; region check N/A)",
        ]
    elif result.idq_ma is not None:
        verdict = "PASS" if result.check_pass else "FAIL"
        step5_lines = [
            f"VG = {fmt_num(result.vg_v)} V, VS = IDQ*RS_eff = {fmt_num(result.vs_v)} V, "
            f"VD = VDD - IDQ*RD = {fmt_num(result.vd_v)} V",
            f"VGSQ = {fmt_num(result.vgsq_v)} V, VDSQ = {fmt_num(result.vdsq_v)} V",
            f"Check: VDS = {fmt_num(result.vdsq_v)} V vs VGS - Vth = "
            f"{fmt_num(result.check_rhs_v)} V -> {verdict}",
            f"Region: {result.region}",
        ]
        if result.status == STATUS_MODEL_VALID:
            step5_lines.append("Result: MODEL_VALID (ideal saturation model)")
        elif result.status == STATUS_WARNING_OHMIC:
            step5_lines.append(
                "Result: WARNING_OHMIC (saturation model does not cover this Q-point)"
            )
    else:
        step5_lines = [
            "No physical Q-point; node voltages and region check unavailable.",
            "Region: No physical root",
        ]
    steps.append(EquationStep("5. Node Voltages and Region Check", step5_lines))
    return steps


def analyze(inp: CircuitInput) -> AnalyzeResult:
    """Analyze a FET bias circuit and return a complete result."""
    errors = validate_inputs(inp)
    if errors:
        result = invalid_result(inp.device, inp.bias, errors)
        result.inputs = inp
        return result

    a, b = bias_constants(inp)
    rs_eff = effective_rs_kohm(inp)
    vth = inp.vp_v if inp.device in ("jfet", "dmos") else inp.vt_v
    vg_div = a if inp.bias == "divider" else None

    if a <= vth + TOL:
        vd = float(inp.vdd_v)
        vg_node = vd if inp.bias == "feedback" else a
        result = AnalyzeResult(
            inputs=inp,
            device=inp.device,
            bias=inp.bias,
            status=STATUS_CUTOFF,
            region="Cutoff",
            message=(
                f"Cutoff: VGS = {fmt_num(a)} V <= Vth = {fmt_num(vth)} V; "
                "IDQ = 0 mA"
            ),
            idq_ma=0.0,
            vgsq_v=float(a),
            vdsq_v=float(vd),
            vg_v=float(vg_node),
            vs_v=0.0,
            vd_v=float(vd),
            vth_v=float(vth),
            check_rhs_v=float(a - vth),
            check_pass=None,
            selected_root_ma=0.0,
            vg_div_v=float(vg_div) if vg_div is not None else None,
            plot_ready=True,
        )
        result.equations = _build_equations(inp, result, a, b, vth, vg_div)
        return result

    coeff_a, coeff_b, coeff_c = quadratic_coefficients(inp, a, b)
    roots, discriminant, is_linear = solve_quadratic(coeff_a, coeff_b, coeff_c)
    quadratic = QuadraticInfo(
        a=coeff_a,
        b=coeff_b,
        c=coeff_c,
        discriminant=discriminant,
        is_linear=is_linear,
        roots=tuple(roots),
    )

    candidates: list[RootCandidate] = []
    for root in roots:
        vgs = a - b * root
        vds = inp.vdd_v - root * (inp.rd_kohm + rs_eff)
        if -TOL <= vds < 0.0:
            vds = 0.0

        reason = ""
        if root <= 1e-12:
            reason = "ID <= 0 mA: รากไม่นำกระแส"
        elif inp.device == "jfet":
            if vgs > TOL:
                reason = "VGS > 0: JFET gate forward bias (โมเดลไม่รองรับ)"
            elif vgs < inp.vp_v - TOL:
                reason = (
                    f"VGS = {fmt_num(vgs)} V < VP = {fmt_num(inp.vp_v)} V "
                    "(นอกย่าน JFET)"
                )
        elif inp.device == "dmos":
            if vgs < inp.vp_v - TOL:
                reason = (
                    f"VGS = {fmt_num(vgs)} V < VP = {fmt_num(inp.vp_v)} V "
                    "(นอกย่าน d-MOSFET)"
                )
        else:
            if vgs < inp.vt_v - TOL:
                reason = (
                    f"VGS = {fmt_num(vgs)} V < VT = {fmt_num(inp.vt_v)} V "
                    "(ไม่นำกระแส e-MOSFET)"
                )
        if not reason and vds < -TOL:
            reason = f"VDS = {fmt_num(vds)} V < 0 V: ไม่ใช่ย่าน saturation ที่เป็นไปได้"

        accepted = not reason
        if accepted:
            reason = "ผ่านเงื่อนไขทางกายภาพ"
        candidates.append(
            RootCandidate(
                id_ma=float(root),
                vgs_v=float(vgs),
                vds_v=float(vds),
                accepted=accepted,
                reason=reason,
            )
        )

    accepted_indices = [i for i, c in enumerate(candidates) if c.accepted]
    if not accepted_indices:
        if inp.device == "jfet" and any(
            "forward bias" in c.reason for c in candidates
        ):
            result = AnalyzeResult(
                inputs=inp,
                device=inp.device,
                bias=inp.bias,
                status=STATUS_INVALID,
                region="Invalid",
                message=(
                    "JFET gate forward bias: VGS > 0 ไม่รองรับโมเดล "
                    "(INVALID)"
                ),
                errors=[
                    "JFET gate forward bias: VGS > 0 ไม่รองรับโมเดล (INVALID)"
                ],
                roots=candidates,
                quadratic=quadratic,
                vth_v=float(vth),
                vg_div_v=float(vg_div) if vg_div is not None else None,
                plot_ready=False,
            )
            return result

        result = AnalyzeResult(
            inputs=inp,
            device=inp.device,
            bias=inp.bias,
            status=STATUS_NO_PHYSICAL_ROOT,
            region="No physical root",
            message=(
                "NO_PHYSICAL_ROOT: ไม่มีรากที่ผ่านเงื่อนไขทางกายภาพ "
                "(no valid intersection between device and bias equations)"
            ),
            roots=candidates,
            quadratic=quadratic,
            vth_v=float(vth),
            vg_div_v=float(vg_div) if vg_div is not None else None,
            plot_ready=True,
        )
        result.equations = _build_equations(inp, result, a, b, vth, vg_div)
        return result

    best_idx = min(accepted_indices, key=lambda i: candidates[i].id_ma)
    for i, candidate in enumerate(candidates):
        if i == best_idx:
            candidates[i] = replace(
                candidate,
                accepted=True,
                reason="เลือกเป็น Q-point (ID ต่ำสุดที่ผ่านเงื่อนไข)",
            )
        elif candidate.accepted:
            candidates[i] = replace(
                candidate,
                accepted=False,
                reason="มีหลายรากที่ผ่านเกณฑ์ — เลือกราก ID ต่ำสุด (tie-break)",
            )

    selected = candidates[best_idx]
    idq = selected.id_ma
    vgsq = a - b * idq
    vs = idq * rs_eff
    vd = inp.vdd_v - idq * inp.rd_kohm
    vg = vd if inp.bias == "feedback" else a
    vdsq = vd - vs
    if -TOL <= vdsq < 0.0:
        vdsq = 0.0
    check_rhs = vgsq - vth
    check_pass = (vdsq + TOL) >= check_rhs

    if check_pass:
        status = STATUS_MODEL_VALID
        region = "Saturation"
        message = (
            "Q-point อยู่ในย่าน Saturation — ยืนยันได้ภายใต้ ideal saturation model"
        )
        warnings: list[str] = []
    else:
        status = STATUS_WARNING_OHMIC
        region = "Ohmic"
        message = (
            "WARNING_OHMIC: Q-point อยู่ในย่าน Ohmic (VDS < VGS - Vth) — "
            "สมการ saturation ไม่ครอบคลุม; ไม่ยืนยันผล"
        )
        warnings = [
            "VDS < VGS - Vth: saturation model is not valid in the Ohmic region; "
            "do not treat this Q-point as confirmed"
        ]

    result = AnalyzeResult(
        inputs=inp,
        device=inp.device,
        bias=inp.bias,
        status=status,
        region=region,
        message=message,
        warnings=warnings,
        idq_ma=float(idq),
        vgsq_v=float(vgsq),
        vdsq_v=float(vdsq),
        vg_v=float(vg),
        vs_v=float(vs),
        vd_v=float(vd),
        vth_v=float(vth),
        check_rhs_v=float(check_rhs),
        check_pass=bool(check_pass),
        selected_root_ma=float(idq),
        roots=candidates,
        quadratic=quadratic,
        vg_div_v=float(vg_div) if vg_div is not None else None,
        plot_ready=True,
    )
    result.equations = _build_equations(inp, result, a, b, vth, vg_div)
    return result

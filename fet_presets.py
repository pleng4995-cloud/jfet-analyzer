"""EE01-EE09 presets, reference values and validation checks for Lab 06."""

from __future__ import annotations

from dataclasses import dataclass, replace

from fet_engine import (
    CircuitInput,
    STATUS_MODEL_VALID,
    analyze,
    bias_constants,
    device_law_ma,
    effective_rs_kohm,
)


@dataclass(frozen=True)
class ReferenceValues:
    idq_ma: float
    vgsq_v: float
    vdsq_v: float
    vg_v: float
    vs_v: float
    vd_v: float
    region: str = "Saturation"
    status: str = STATUS_MODEL_VALID


@dataclass(frozen=True)
class Preset:
    code: str
    device: str
    bias: str
    title: str
    inputs: CircuitInput
    reference: ReferenceValues
    note: str = ""


@dataclass(frozen=True)
class ModelLimitDemo:
    code: str
    title: str
    inputs: CircuitInput
    expected_status: str
    expected_region: str
    explanation: str


@dataclass(frozen=True)
class CoverageCheck:
    preset: Preset
    result: object
    passed: bool
    mismatches: list[str]


@dataclass(frozen=True)
class ConsistencyRow:
    code: str
    device: str
    bias: str
    device_law_id_ma: float
    residual_ma: float
    bias_residual_v: float
    vds_residual_v: float
    passed: bool


@dataclass(frozen=True)
class LimitCheck:
    demo: ModelLimitDemo
    result: object
    passed: bool


PRESETS: dict[str, Preset] = {
    "EE01": Preset(
        code="EE01",
        device="jfet",
        bias="fixed",
        title="JFET — Fixed Bias",
        inputs=CircuitInput(
            device="jfet",
            bias="fixed",
            vdd_v=15,
            rd_kohm=2,
            rs_kohm=0,
            rg_kohm=1000,
            vg_v=-2,
            idss_ma=8,
            vp_v=-4,
        ),
        reference=ReferenceValues(
            idq_ma=2.0,
            vgsq_v=-2.0,
            vdsq_v=11.0,
            vg_v=-2.0,
            vs_v=0.0,
            vd_v=11.0,
        ),
        note="Gate held at -2 V; source grounded.",
    ),
    "EE02": Preset(
        code="EE02",
        device="jfet",
        bias="self",
        title="JFET — Self Bias",
        inputs=CircuitInput(
            device="jfet",
            bias="self",
            vdd_v=15,
            rd_kohm=2,
            rs_kohm=1,
            rg_kohm=1000,
            idss_ma=8,
            vp_v=-4,
        ),
        reference=ReferenceValues(
            idq_ma=2.0,
            vgsq_v=-2.0,
            vdsq_v=9.0,
            vg_v=0.0,
            vs_v=2.0,
            vd_v=11.0,
        ),
        note="Spurious ID=8 mA root rejected (VGS=-8 V < VP).",
    ),
    "EE03": Preset(
        code="EE03",
        device="jfet",
        bias="divider",
        title="JFET — Voltage Divider Bias",
        inputs=CircuitInput(
            device="jfet",
            bias="divider",
            vdd_v=15,
            rd_kohm=1,
            rs_kohm=1,
            rg_kohm=1000,
            r1_kohm=400,
            r2_kohm=100,
            idss_ma=8,
            vp_v=-4,
        ),
        reference=ReferenceValues(
            idq_ma=4.127017,
            vgsq_v=-1.127017,
            vdsq_v=6.745967,
            vg_v=3.0,
            vs_v=4.127017,
            vd_v=10.872983,
        ),
        note="VG=3 V from divider; higher-ID root rejected.",
    ),
    "EE04": Preset(
        code="EE04",
        device="dmos",
        bias="fixed",
        title="d-MOSFET — Fixed Bias",
        inputs=CircuitInput(
            device="dmos",
            bias="fixed",
            vdd_v=15,
            rd_kohm=0.5,
            rs_kohm=0,
            rg_kohm=1000,
            vg_v=1,
            idss_ma=8,
            vp_v=-4,
        ),
        reference=ReferenceValues(
            idq_ma=12.5,
            vgsq_v=1.0,
            vdsq_v=8.75,
            vg_v=1.0,
            vs_v=0.0,
            vd_v=8.75,
        ),
        note="Depletion-mode MOSFET operates with positive VGS.",
    ),
    "EE05": Preset(
        code="EE05",
        device="dmos",
        bias="self",
        title="d-MOSFET — Self Bias",
        inputs=CircuitInput(
            device="dmos",
            bias="self",
            vdd_v=15,
            rd_kohm=2,
            rs_kohm=1,
            rg_kohm=1000,
            idss_ma=8,
            vp_v=-4,
        ),
        reference=ReferenceValues(
            idq_ma=2.0,
            vgsq_v=-2.0,
            vdsq_v=9.0,
            vg_v=0.0,
            vs_v=2.0,
            vd_v=11.0,
        ),
        note="Same bias point as EE02 with a d-MOSFET device.",
    ),
    "EE06": Preset(
        code="EE06",
        device="dmos",
        bias="divider",
        title="d-MOSFET — Voltage Divider Bias",
        inputs=CircuitInput(
            device="dmos",
            bias="divider",
            vdd_v=15,
            rd_kohm=0.5,
            rs_kohm=0.2,
            rg_kohm=1000,
            r1_kohm=400,
            r2_kohm=100,
            idss_ma=8,
            vp_v=-4,
        ),
        reference=ReferenceValues(
            idq_ma=11.266028,
            vgsq_v=0.746794,
            vdsq_v=7.113780,
            vg_v=3.0,
            vs_v=2.253206,
            vd_v=9.366986,
        ),
        note="Divider bias with small RD/RS; Q is in Saturation.",
    ),
    "EE07": Preset(
        code="EE07",
        device="emos",
        bias="fixed",
        title="e-MOSFET — Fixed Bias",
        inputs=CircuitInput(
            device="emos",
            bias="fixed",
            vdd_v=15,
            rd_kohm=2,
            rs_kohm=0,
            rg_kohm=1000,
            vg_v=4,
            vt_v=2,
            k_ma_per_v2=1,
        ),
        reference=ReferenceValues(
            idq_ma=4.0,
            vgsq_v=4.0,
            vdsq_v=7.0,
            vg_v=4.0,
            vs_v=0.0,
            vd_v=7.0,
        ),
        note="Enhancement MOSFET with VGS=4 V above VT=2 V.",
    ),
    "EE08": Preset(
        code="EE08",
        device="emos",
        bias="divider",
        title="e-MOSFET — Voltage Divider Bias",
        inputs=CircuitInput(
            device="emos",
            bias="divider",
            vdd_v=15,
            rd_kohm=2,
            rs_kohm=0.5,
            rg_kohm=1000,
            r1_kohm=200,
            r2_kohm=100,
            vg_v=0,
            vt_v=2,
            k_ma_per_v2=0.5,
        ),
        reference=ReferenceValues(
            idq_ma=2.0,
            vgsq_v=4.0,
            vdsq_v=10.0,
            vg_v=5.0,
            vs_v=1.0,
            vd_v=11.0,
        ),
        note="Spurious ID=18 mA root rejected because VGS < VT.",
    ),
    "EE09": Preset(
        code="EE09",
        device="emos",
        bias="feedback",
        title="e-MOSFET — Drain Feedback Bias",
        inputs=CircuitInput(
            device="emos",
            bias="feedback",
            vdd_v=12,
            rd_kohm=2,
            rs_kohm=0,
            rg_kohm=1000,
            vg_v=0,
            vt_v=2,
            k_ma_per_v2=1,
        ),
        reference=ReferenceValues(
            idq_ma=4.0,
            vgsq_v=4.0,
            vdsq_v=4.0,
            vg_v=4.0,
            vs_v=0.0,
            vd_v=4.0,
        ),
        note="VG=VD feedback; source grounded; higher-ID root rejected.",
    ),
}

PRESET_CODES: list[str] = [f"EE0{i}" for i in range(1, 10)]

COMBO_PRESET_CODES: dict[tuple[str, str], str] = {
    (preset.device, preset.bias): preset.code for preset in PRESETS.values()
}

DEVICE_DEFAULT_PRESET: dict[str, str] = {
    "jfet": "EE02",
    "dmos": "EE05",
    "emos": "EE07",
}


def get_preset(code: str) -> Preset | None:
    if not isinstance(code, str):
        return None
    return PRESETS.get(code.upper())


MODEL_LIMIT_DEMOS: list[ModelLimitDemo] = [
    ModelLimitDemo(
        code="LIM-1",
        title="e-MOSFET fixed bias below threshold",
        inputs=replace(PRESETS["EE07"].inputs, vg_v=1.0),
        expected_status="CUTOFF",
        expected_region="Cutoff",
        explanation=(
            "VG=1 V <= VT=2 V: enhancement MOSFET is off, IDQ=0; "
            "cutoff is physical and is not reported as MODEL_VALID."
        ),
    ),
    ModelLimitDemo(
        code="LIM-2",
        title="JFET self-bias with low VDD (Ohmic)",
        inputs=replace(PRESETS["EE02"].inputs, vdd_v=6.0),
        expected_status="WARNING_OHMIC",
        expected_region="Ohmic",
        explanation=(
            "VDS=0 V < VGS-VP=2 V: saturation model does not cover the Ohmic "
            "region, so the result is warning-only, not MODEL_VALID."
        ),
    ),
    ModelLimitDemo(
        code="LIM-3",
        title="JFET fixed bias with forward gate voltage",
        inputs=replace(PRESETS["EE01"].inputs, vg_v=1.0),
        expected_status="INVALID",
        expected_region="Invalid",
        explanation=(
            "VG=+1 V forward-biases the JFET gate junction; the Shockley "
            "model domain is invalid, so no Q-point or graph is produced."
        ),
    ),
    ModelLimitDemo(
        code="LIM-4",
        title="d-MOSFET fixed bias below pinch-off",
        inputs=replace(PRESETS["EE04"].inputs, vg_v=-5.0),
        expected_status="CUTOFF",
        expected_region="Cutoff",
        explanation=(
            "VG=-5 V <= VP=-4 V: the depletion MOSFET channel is pinched off, "
            "so IDQ=0 with VDS=VDD."
        ),
    ),
    ModelLimitDemo(
        code="LIM-5",
        title="e-MOSFET fixed bias with negative VDS",
        inputs=replace(PRESETS["EE07"].inputs, rd_kohm=4.0),
        expected_status="NO_PHYSICAL_ROOT",
        expected_region="No physical root",
        explanation=(
            "The quadratic root gives VDS=-1 V < 0; all physical roots are "
            "rejected, so there is no Q-point to confirm (graphs show the "
            "curves and rejected root only)."
        ),
    ),
]

SENSITIVITY_EVIDENCE: list[tuple[str, str]] = [
    ("EE02", "rs"),
    ("EE07", "vg"),
    ("EE08", "vt"),
]


def check_coverage() -> list[CoverageCheck]:
    checks: list[CoverageCheck] = []
    for code in PRESET_CODES:
        preset = PRESETS[code]
        result = analyze(preset.inputs)
        ref = preset.reference
        mismatches: list[str] = []
        if result.status != ref.status:
            mismatches.append(f"status: {result.status} != {ref.status}")
        if result.region != ref.region:
            mismatches.append(f"region: {result.region} != {ref.region}")
        pairs = (
            ("IDQ", result.idq_ma, ref.idq_ma),
            ("VGSQ", result.vgsq_v, ref.vgsq_v),
            ("VDSQ", result.vdsq_v, ref.vdsq_v),
            ("VG", result.vg_v, ref.vg_v),
            ("VS", result.vs_v, ref.vs_v),
            ("VD", result.vd_v, ref.vd_v),
        )
        for name, got, want in pairs:
            if got is None or abs(got - want) > 1e-4:
                mismatches.append(f"{name}: {got} != {want}")
        checks.append(
            CoverageCheck(
                preset=preset,
                result=result,
                passed=not mismatches,
                mismatches=mismatches,
            )
        )
    return checks


def check_consistency() -> list[ConsistencyRow]:
    rows: list[ConsistencyRow] = []
    for code in PRESET_CODES:
        preset = PRESETS[code]
        inp = preset.inputs
        result = analyze(inp)
        idq = result.idq_ma or 0.0
        vgsq = result.vgsq_v or 0.0
        vdsq = result.vdsq_v or 0.0
        id_law = device_law_ma(inp, vgsq)
        residual_ma = id_law - idq
        a, b = bias_constants(inp)
        bias_residual_v = (a - b * idq) - vgsq
        vds_expected = inp.vdd_v - idq * (inp.rd_kohm + effective_rs_kohm(inp))
        vds_residual_v = vds_expected - vdsq
        passed = max(abs(residual_ma), abs(bias_residual_v), abs(vds_residual_v)) < 1e-6
        rows.append(
            ConsistencyRow(
                code=code,
                device=preset.device,
                bias=preset.bias,
                device_law_id_ma=id_law,
                residual_ma=residual_ma,
                bias_residual_v=bias_residual_v,
                vds_residual_v=vds_residual_v,
                passed=passed,
            )
        )
    return rows


def check_model_limits() -> list[LimitCheck]:
    checks: list[LimitCheck] = []
    for demo in MODEL_LIMIT_DEMOS:
        result = analyze(demo.inputs)
        passed = (
            result.status == demo.expected_status
            and result.region == demo.expected_region
        )
        checks.append(LimitCheck(demo=demo, result=result, passed=passed))
    return checks

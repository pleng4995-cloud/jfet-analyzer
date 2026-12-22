# Lab 06 — FET Bias & Q-Point Web Analyzer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** ต่อยอด JFET Analyzer (Lab 5) เป็นระบบ Web ที่คำนวณ DC Q-point ของ FET 3 ตระกูล (JFET, d-MOSFET, e-MOSFET) ผ่าน 9 เคส EE01–EE09 พร้อมสมการ กราฟ 2 แบบ sensitivity และหลักฐาน validation โดยไม่ทำ Lab 5 เสียหาย

**Architecture:** Flask local (server-rendered HTML/CSS, GET form) เรียก pure-Python engine (`fet_engine.py`) สำหรับ validation/quadratic/root filter/status/equations/sensitivity แล้วใช้ `fet_plots.py` (matplotlib Agg, ล็อก) สร้าง PNG data URI สองกราฟ; `fet_presets.py` เก็บ EE01–EE09 + reference + model-limit demos; `/validation` คำนวณสดทุกครั้ง

**Tech Stack:** Python 3.10.11, Flask 3.1.3, Jinja2 3.1.6, matplotlib 3.10.9, unittest (stdlib) — ไม่มี pytest, ไม่มี Node/CDN

**Spec:** `docs/superpowers/specs/2026-12-22-fet-bias-web-design.md` (อ่านคู่กับ plan นี้)

## Global Constraints

- หน่วยเดียวทั้งระบบ: **V, mA, kΩ** และ `K` เป็น **mA/V²**; ห้ามผสมหน่วย
- ห้ามแก้ `jfet_analyzer.py`, `tests/test_jfet_analyzer.py`, `docs/design.md`, `docs/validation.md`, `design.md` (root, untracked ของผู้ใช้)
- รองรับเฉพาะ 9 คู่: JFET/dMOS × {fixed, self, divider} และ eMOS × {fixed, divider, feedback}; คู่อื่น → `INVALID`
- Status ที่ใช้ได้: `MODEL_VALID`, `WARNING_OHMIC`, `CUTOFF`, `INVALID`, `NO_PHYSICAL_ROOT`
- ห้าม `MODEL_VALID` เมื่อ region check ไม่ผ่าน; `WARNING_OHMIC` ต้องมี warning; `INVALID`/`NO_PHYSICAL_ROOT` ไม่มีค่า Q
- ทุก request คำนวณใหม่จาก input; ห้าม template hardcode ผล/ค่า Q
- ไม่มี JavaScript framework/CDN; ใช้ HTML form GET + CSS เอง
- กราฟใช้ภาษาอังกฤษ/ASCII เท่านั้น (DejaVu ไม่มี Thai); ข้อความไทยอยู่ใน HTML
- Test command: `python -m unittest discover -s tests -v` — 29 tests ของ Lab 5 ต้องผ่านตลอด
- ใช้ `unittest` เท่านั้น (ห้ามเพิ่ม pytest/pandas/scipy)
- แก้ `requirements.txt` เพิ่ม `Flask>=3.0,<4`; คง `matplotlib>=3.5,<4`

## Review Focus

1. **Non-numeric / blank / non-finite query values และ missing required fields** — ต้องได้หน้า `INVALID` HTTP 200 (ไม่ 500) และไม่คำนวณ Q จาก default ที่ซ่อนอยู่; `nan`, `inf`, whitespace, empty, `abc` ต้องถูกจับ
2. **Unsupported / malformed combo** (`device=emos&bias=self`, unknown device/bias) — ต้อง `INVALID` + รายการคู่ที่รองรับ, ไม่มี Q/กราฟ
3. **Near-boundary / degenerate values** — `VG == VP/VT` → Cutoff, `VDS == VGS−Vth` → Saturation, `VDS` ติดลบเล็กน้อยจาก rounding → clamp 0, `RS=0` ใน Self → INVALID แต่ Divider `RS=0` ใช้ได้, `RS` เล็กมาก → ไม่ divide by zero
4. **Stale Q / matplotlib state leak** — request valid ตามด้วย invalid ต้องไม่มีค่า Q เก่าค้าง; เรียก plot ซ้ำ/หลาย request ต้องไม่เพิ่ม figure ค้าง (Lock + close)
5. **Encoding** — HTML เป็น UTF-8 และมีข้อความไทยได้; กราฟต้องไม่มี glyph warning จาก Thai; engine/test ต้องไม่ print ไทยลง console Windows

---

## File Map

| ไฟล์ | หน้าที่ |
|---|---|
| `fet_engine.py` | constants, dataclasses, validation, device law, bias constants, quadratic, analyze, root filter, status, equations, sensitivity, `to_query`, `invalid_result` |
| `fet_presets.py` | EE01–EE09 presets + reference, model-limit demos, `check_coverage`, `check_consistency`, `check_model_limits`, combo mappings |
| `fet_plots.py` | matplotlib Agg charts (`transfer_chart_png`, `loadline_chart_png`, `render_charts`, `png_data_uri`) |
| `app.py` | Flask app, query parsing/resolution, routes `/` และ `/validation`, validation context |
| `templates/base.html`, `index.html`, `_result.html`, `validation.html` | server-rendered UI |
| `static/style.css` | CSS เองทั้งหมด |
| `tests/test_fet_engine.py`, `test_fet_presets.py`, `test_fet_plots.py`, `test_fet_web.py` | unittest ใหม่ |
| `scripts/export_lab06_graphs.py` | export กราฟจริงจาก engine เป็น `outputs/lab06_*.png` |
| `docs/validation-lab06.md` | หลักฐาน EE01–09, consistency, graphs, sensitivity, model limits, screenshots |
| `docs/evidence/`, `outputs/lab06_*.png` | screenshots + กราฟจริง |
| `README.md`, `requirements.txt` | อัปเดตส่วน Lab 06 + Flask |

---

## Task 1: Engine Core — Constants, Dataclasses, Validation, Device Law, Quadratic Helper

**Files:**
- Create: `fet_engine.py`
- Create: `tests/test_fet_engine.py`

**Interfaces:**
- Produces:
  - constants `STATUS_MODEL_VALID`, `STATUS_WARNING_OHMIC`, `STATUS_CUTOFF`, `STATUS_INVALID`, `STATUS_NO_PHYSICAL_ROOT`, `SUPPORTED_COMBOS`, `DEVICE_LABELS`, `BIAS_LABELS`, `BIAS_SUPPORTED`, `TOL = 1e-9`
  - `CircuitInput` (fields ตาม spec §7.1, defaults: device="jfet", bias="self", vdd_v=15, rd_kohm=2, rs_kohm=1, rg_kohm=1000, r1_kohm=200, r2_kohm=100, vg_v=0, idss_ma=8, vp_v=-4, vt_v=2, k_ma_per_v2=1)
  - `RootCandidate(id_ma, vgs_v, vds_v, accepted, reason)`, `QuadraticInfo(a, b, c, discriminant, is_linear, roots)`, `EquationStep(title, lines)`, `AnalyzeResult` (fields ตาม spec §7.2), `SensitivityRow` (ตาม spec §7.3)
  - `fmt_num(value: float, digits: int = 4) -> str` (normalize `-0.0000` → `0.0000`)
  - `validate_inputs(inp: CircuitInput) -> list[str]`
  - `device_law_ma(inp: CircuitInput, vgs_v: float) -> float`
  - `effective_rs_kohm(inp: CircuitInput) -> float`
  - `bias_constants(inp: CircuitInput) -> tuple[float, float]` คืน `(a, b)` ของ `VGS = a - b*ID`
  - `quadratic_coefficients(inp: CircuitInput, a: float, b: float) -> tuple[float, float, float]`
  - `solve_quadratic(a: float, b: float, c: float) -> tuple[list[float], float, bool]` คืน `(roots, discriminant, is_linear)`
  - `invalid_result(device: str, bias: str, errors: list[str]) -> AnalyzeResult`

- [ ] **Step 1: Write failing tests** in `tests/test_fet_engine.py`

```python
import math
import unittest
from dataclasses import replace

from fet_engine import (
    AnalyzeResult, BIAS_SUPPORTED, CircuitInput, DEVICE_LABELS,
    STATUS_INVALID, analyze, bias_constants, device_law_ma,
    effective_rs_kohm, invalid_result, quadratic_coefficients,
    solve_quadratic, validate_inputs,
)

def ee02():
    return CircuitInput(device="jfet", bias="self", vdd_v=15, rd_kohm=2, rs_kohm=1,
                        rg_kohm=1000, idss_ma=8, vp_v=-4)

class TestCoreHelpers(unittest.TestCase):
    def test_device_law_shockley_and_emos(self):
        j = ee02()
        self.assertAlmostEqual(device_law_ma(j, -2), 2.0)
        self.assertAlmostEqual(device_law_ma(j, 0), 8.0)
        self.assertAlmostEqual(device_law_ma(j, -4), 0.0)
        e = CircuitInput(device="emos", bias="fixed", vt_v=2, k_ma_per_v2=1)
        self.assertAlmostEqual(device_law_ma(e, 4), 4.0)
        self.assertAlmostEqual(device_law_ma(e, 2), 0.0)

    def test_bias_constants_and_effective_rs(self):
        self.assertEqual(bias_constants(ee02()), (0.0, 1.0))
        self.assertEqual(effective_rs_kohm(ee02()), 1.0)
        jf = replace(ee02(), bias="fixed", vg_v=-2, rs_kohm=0)
        self.assertEqual(bias_constants(jf), (-2.0, 0.0))
        self.assertEqual(effective_rs_kohm(jf), 0.0)
        jd = replace(ee02(), bias="divider", r1_kohm=400, r2_kohm=100)
        self.assertAlmostEqual(bias_constants(jd)[0], 3.0)
        self.assertEqual(bias_constants(jd)[1], 1.0)
        fe = CircuitInput(device="emos", bias="feedback", vdd_v=12, rd_kohm=2,
                          vt_v=2, k_ma_per_v2=1)
        self.assertEqual(bias_constants(fe), (12.0, 2.0))
        self.assertEqual(effective_rs_kohm(fe), 0.0)

    def test_quadratic_coefficients_ee02(self):
        A, B, C = quadratic_coefficients(ee02(), 0.0, 1.0)
        self.assertAlmostEqual(A, 0.5)
        self.assertAlmostEqual(B, -5.0)
        self.assertAlmostEqual(C, 8.0)

    def test_solve_quadratic_stable_linear_and_no_real_root(self):
        roots, disc, linear = solve_quadratic(0.5, -5.0, 8.0)
        self.assertFalse(linear)
        self.assertAlmostEqual(disc, 9.0)
        self.assertEqual([round(r, 6) for r in roots], [2.0, 8.0])
        roots, _, linear = solve_quadratic(0.0, -1.0, 8.0)
        self.assertTrue(linear)
        self.assertEqual(roots, [8.0])
        roots, disc, _ = solve_quadratic(1.0, 0.0, 1.0)
        self.assertEqual(roots, [])
        self.assertLess(disc, 0)
        # stable formula: small root of x^2 + 1e8 x + 1 = 0 is ~ -1e-8
        roots, _, _ = solve_quadratic(1.0, 1e8, 1.0)
        self.assertAlmostEqual(roots[0], -1e-8, places=14)
        self.assertAlmostEqual(roots[1], -1e8, places=6)

    def test_fmt_num_normalizes_negative_zero(self):
        from fet_engine import fmt_num
        self.assertEqual(fmt_num(-1e-9), "0.0000")
        self.assertEqual(fmt_num(-2.0), "-2.0000")
        self.assertEqual(fmt_num(4.12701665, 4), "4.1270")
        self.assertEqual(fmt_num(0.5, 6), "0.500000")

    def test_validate_rejects_bad_values(self):
        bad = [
            (replace(ee02(), vdd_v=0), "VDD"),
            (replace(ee02(), rd_kohm=0), "RD"),
            (replace(ee02(), rs_kohm=0), "RS"),
            (replace(ee02(), idss_ma=0), "IDSS"),
            (replace(ee02(), vp_v=0), "VP"),
            (replace(ee02(), vp_v=4), "VP"),
            (replace(ee02(), bias="divider", r1_kohm=0, r2_kohm=100), "R1"),
            (replace(ee02(), bias="divider", r1_kohm=400, r2_kohm=0), "R2"),
            (CircuitInput(device="emos", bias="fixed", vdd_v=15, rd_kohm=2, rs_kohm=0,
                          vg_v=4, vt_v=0, k_ma_per_v2=1), "VT"),
            (CircuitInput(device="emos", bias="fixed", vdd_v=15, rd_kohm=2, rs_kohm=0,
                          vg_v=4, vt_v=2, k_ma_per_v2=0), "K"),
            (replace(ee02(), vdd_v=float("nan")), "VDD"),
            (replace(ee02(), bias="fixed", vg_v=-2, rs_kohm=0, vdd_v=math.inf), "VDD"),
        ]
        for inp, field in bad:
            with self.subTest(field=field, inp=inp):
                errors = validate_inputs(inp)
                self.assertTrue(errors)
                self.assertTrue(any(field in e for e in errors), errors)

    def test_validate_rejects_unsupported_combo_and_jfet_forward_gate(self):
        errors = validate_inputs(CircuitInput(device="emos", bias="self"))
        self.assertTrue(any("ไม่รองรับ" in e or "รองรับ" in e for e in errors))
        errors = validate_inputs(replace(ee02(), bias="fixed", vg_v=1, rs_kohm=0))
        self.assertTrue(any("JFET" in e or "forward" in e for e in errors))

    def test_invalid_result_has_no_q_and_not_plot_ready(self):
        res = invalid_result("jfet", "self", ["VDD ต้องมากกว่า 0"])
        self.assertEqual(res.status, STATUS_INVALID)
        self.assertIsNone(res.idq_ma)
        self.assertFalse(res.plot_ready)
        self.assertEqual(res.errors, ["VDD ต้องมากกว่า 0"])
```

- [ ] **Step 2: Run test to verify fail**

Run: `python -m unittest tests.test_fet_engine -v` (หรือ `python -m unittest discover -s tests -p "test_fet_engine.py" -v`)
Expected: ERROR/FAIL เพราะ `fet_engine` ยังไม่มี

- [ ] **Step 3: Implement `fet_engine.py` core**

In `fet_engine.py`: constants/dataclasses ตาม Interfaces; `validate_inputs` ตาม spec §6.1 (combo ก่อน แล้วค่อยตรวจ range/format ตาม field ที่เกี่ยวข้องกับ combo; Self ต้องมี RS>0; Fixed/Feedback บังคับ RS=0 โดยไม่ใช้ค่า input และไม่ error ถ้า field RS ไม่ได้ส่ง; ตรวจ VP<0, VT>0, K>0, VG fixed JFET >0 → error; ใช้ `math.isfinite`); `device_law_ma` (Shockley สำหรับ jfet/dmos, square-law สำหรับ emos, คืน 0 เมื่อ ≤ threshold); `effective_rs_kohm`; `bias_constants` (divider = `vdd*r2/(r1+r2)`; feedback = `(vdd, rd)`); `quadratic_coefficients` (spec §6.3); `solve_quadratic` (spec §6.4 stable formula + linear + dedupe; คืน roots เรียงตาม `|root|` จากน้อยไปมากเพื่อให้ test stable root ตรวจ `roots[0]` เป็นรากเล็ก); `fmt_num`; `invalid_result` (status INVALID, region "Invalid", message, errors, plot_ready=False)

- [ ] **Step 4: Run tests to verify core pass**

Run: `python -m unittest tests.test_fet_engine -v`
Expected: tests ที่เขียนใน Step 1 ผ่าน (ถ้า `analyze` import ยังไม่มี ให้สร้าง stub `analyze` ที่ raise NotImplementedError หรือ implement ใน Task 2 — แนะนำให้ import เฉพาะที่มีใน Task 1 หรือเพิ่ม stub)

- [ ] **Step 5: Commit**

```bash
git add fet_engine.py tests/test_fet_engine.py
git commit -m "lab06: add FET engine core (validation, laws, quadratic helper)"
```

---

## Task 2: `analyze()` — Cutoff, Root Filter, Status, Equations

**Files:**
- Modify: `fet_engine.py`
- Modify: `tests/test_fet_engine.py`

**Interfaces:**
- Consumes: Task 1 helpers
- Produces: `analyze(inp: CircuitInput) -> AnalyzeResult` (spec §6.2–§6.7), `build_equations(...)` (internal/helper ได้)

- [ ] **Step 1: Add failing tests** ต่อใน `tests/test_fet_engine.py`

```python
class TestAnalyze(unittest.TestCase):
    def test_ee02_self_bias_and_root_rejection(self):
        res = analyze(ee02())
        self.assertEqual(res.status, "MODEL_VALID")
        self.assertEqual(res.region, "Saturation")
        self.assertAlmostEqual(res.idq_ma, 2.0, places=6)
        self.assertAlmostEqual(res.vgsq_v, -2.0, places=6)
        self.assertAlmostEqual(res.vdsq_v, 9.0, places=6)
        self.assertEqual((res.vg_v, res.vs_v, res.vd_v), (0.0, 2.0, 11.0))
        self.assertAlmostEqual(res.check_rhs_v, 2.0, places=6)
        self.assertTrue(res.check_pass)
        self.assertEqual(len(res.roots), 2)
        rejected = [r for r in res.roots if not r.accepted]
        self.assertEqual(len(rejected), 1)
        self.assertAlmostEqual(rejected[0].id_ma, 8.0, places=6)
        self.assertIn("VGS", rejected[0].reason)
        self.assertTrue(res.plot_ready)
        self.assertTrue(res.equations)

    def test_all_reference_cases(self):
        cases = [
            (CircuitInput(device="jfet", bias="fixed", vdd_v=15, rd_kohm=2, rs_kohm=0,
                          vg_v=-2, idss_ma=8, vp_v=-4),
             (2.0, -2.0, 11.0, -2.0, 0.0, 11.0)),
            (CircuitInput(device="jfet", bias="divider", vdd_v=15, rd_kohm=1, rs_kohm=1,
                          r1_kohm=400, r2_kohm=100, idss_ma=8, vp_v=-4),
             (4.127017, -1.127017, 6.745967, 3.0, 4.127017, 10.872983)),
            (CircuitInput(device="dmos", bias="fixed", vdd_v=15, rd_kohm=0.5, rs_kohm=0,
                          vg_v=1, idss_ma=8, vp_v=-4),
             (12.5, 1.0, 8.75, 1.0, 0.0, 8.75)),
            (CircuitInput(device="dmos", bias="divider", vdd_v=15, rd_kohm=0.5, rs_kohm=0.2,
                          r1_kohm=400, r2_kohm=100, idss_ma=8, vp_v=-4),
             (11.266028, 0.746794, 7.113780, 3.0, 2.253206, 9.366986)),
            (CircuitInput(device="emos", bias="fixed", vdd_v=15, rd_kohm=2, rs_kohm=0,
                          vg_v=4, vt_v=2, k_ma_per_v2=1),
             (4.0, 4.0, 7.0, 4.0, 0.0, 7.0)),
            (CircuitInput(device="emos", bias="divider", vdd_v=15, rd_kohm=2, rs_kohm=0.5,
                          r1_kohm=200, r2_kohm=100, vt_v=2, k_ma_per_v2=0.5),
             (2.0, 4.0, 10.0, 5.0, 1.0, 11.0)),
            (CircuitInput(device="emos", bias="feedback", vdd_v=12, rd_kohm=2, rs_kohm=0,
                          rg_kohm=1000, vt_v=2, k_ma_per_v2=1),
             (4.0, 4.0, 4.0, 4.0, 0.0, 4.0)),
        ]
        for inp, exp in cases:
            with self.subTest(device=inp.device, bias=inp.bias):
                res = analyze(inp)
                self.assertEqual(res.status, "MODEL_VALID")
                self.assertEqual(res.region, "Saturation")
                for got, want in zip((res.idq_ma, res.vgsq_v, res.vdsq_v,
                                      res.vg_v, res.vs_v, res.vd_v), exp):
                    self.assertAlmostEqual(got, want, places=4)
                self.assertTrue(res.check_pass)

    def test_root_rejection_reasons_for_ee03_ee08_ee09(self):
        ee03 = CircuitInput(device="jfet", bias="divider", vdd_v=15, rd_kohm=1, rs_kohm=1,
                            r1_kohm=400, r2_kohm=100, idss_ma=8, vp_v=-4)
        res = analyze(ee03)
        self.assertAlmostEqual(res.idq_ma, 4.127017, places=4)
        ids = sorted(round(r.id_ma, 3) for r in res.roots)
        self.assertEqual(ids, [4.127, 11.873])
        self.assertTrue(any((not r.accepted) and "VGS" in r.reason for r in res.roots))

        ee08 = CircuitInput(device="emos", bias="divider", vdd_v=15, rd_kohm=2, rs_kohm=0.5,
                            r1_kohm=200, r2_kohm=100, vt_v=2, k_ma_per_v2=0.5)
        res8 = analyze(ee08)
        self.assertEqual(sorted(round(r.id_ma, 3) for r in res8.roots), [2.0, 18.0])
        rej8 = [r for r in res8.roots if not r.accepted][0]
        self.assertAlmostEqual(rej8.id_ma, 18.0)
        self.assertIn("VT", rej8.reason)

        ee09 = CircuitInput(device="emos", bias="feedback", vdd_v=12, rd_kohm=2, rs_kohm=0,
                            vt_v=2, k_ma_per_v2=1)
        res9 = analyze(ee09)
        self.assertEqual(sorted(round(r.id_ma, 2) for r in res9.roots), [4.0, 6.25])
        self.assertIn("VT", [r for r in res9.roots if not r.accepted][0].reason)

    def test_cutoff_cases(self):
        fixed_emos = CircuitInput(device="emos", bias="fixed", vdd_v=15, rd_kohm=2,
                                  rs_kohm=0, vg_v=1, vt_v=2, k_ma_per_v2=1)
        for inp in [
            fixed_emos,
            CircuitInput(device="dmos", bias="fixed", vdd_v=15, rd_kohm=0.5, rs_kohm=0,
                         vg_v=-5, idss_ma=8, vp_v=-4),
            CircuitInput(device="jfet", bias="fixed", vdd_v=15, rd_kohm=2, rs_kohm=0,
                         vg_v=-5, idss_ma=8, vp_v=-4),
            CircuitInput(device="emos", bias="divider", vdd_v=15, rd_kohm=2, rs_kohm=0.5,
                         r1_kohm=400, r2_kohm=10, vt_v=2, k_ma_per_v2=0.5),
        ]:
            with self.subTest(device=inp.device, bias=inp.bias):
                res = analyze(inp)
                self.assertEqual(res.status, "CUTOFF")
                self.assertEqual(res.region, "Cutoff")
                self.assertEqual(res.idq_ma, 0.0)
                self.assertEqual(res.vdsq_v, 15.0)
                self.assertIsNone(res.check_pass)
                self.assertTrue(res.plot_ready)

    def test_jfet_fixed_forward_gate_invalid(self):
        res = analyze(CircuitInput(device="jfet", bias="fixed", vdd_v=15, rd_kohm=2,
                                   rs_kohm=0, vg_v=1, idss_ma=8, vp_v=-4))
        self.assertEqual(res.status, "INVALID")
        self.assertIsNone(res.idq_ma)
        self.assertFalse(res.plot_ready)
        self.assertTrue(any("JFET" in e or "forward" in e for e in res.errors))

    def test_unsupported_combo_invalid(self):
        res = analyze(CircuitInput(device="emos", bias="self"))
        self.assertEqual(res.status, "INVALID")
        self.assertFalse(res.plot_ready)
        self.assertIsNone(res.idq_ma)

    def test_ohmic_warning_ee02_vdd6_and_emos_rd35(self):
        res = analyze(replace(ee02(), vdd_v=6))
        self.assertEqual(res.status, "WARNING_OHMIC")
        self.assertEqual(res.region, "Ohmic")
        self.assertAlmostEqual(res.idq_ma, 2.0, places=6)
        self.assertAlmostEqual(res.vdsq_v, 0.0, places=6)
        self.assertFalse(res.check_pass)
        self.assertTrue(res.warnings)
        self.assertTrue(res.plot_ready)

        ohmic_emos = analyze(CircuitInput(device="emos", bias="fixed", vdd_v=15, rd_kohm=3.5,
                                          rs_kohm=0, vg_v=4, vt_v=2, k_ma_per_v2=1))
        self.assertEqual(ohmic_emos.status, "WARNING_OHMIC")
        self.assertAlmostEqual(ohmic_emos.vdsq_v, 1.0, places=6)
        self.assertFalse(ohmic_emos.check_pass)

    def test_boundary_vds_equals_vgs_minus_vth_is_saturation(self):
        res = analyze(CircuitInput(device="emos", bias="fixed", vdd_v=15, rd_kohm=3.25,
                                   rs_kohm=0, vg_v=4, vt_v=2, k_ma_per_v2=1))
        self.assertEqual(res.status, "MODEL_VALID")
        self.assertAlmostEqual(res.vdsq_v, 2.0, places=6)
        self.assertTrue(res.check_pass)

    def test_no_physical_root_when_vds_negative(self):
        res = analyze(CircuitInput(device="emos", bias="fixed", vdd_v=15, rd_kohm=4,
                                   rs_kohm=0, vg_v=4, vt_v=2, k_ma_per_v2=1))
        self.assertEqual(res.status, "NO_PHYSICAL_ROOT")
        self.assertEqual(res.region, "No physical root")
        self.assertIsNone(res.idq_ma)
        self.assertTrue(res.plot_ready)
        self.assertTrue(any((not r.accepted) and "VDS" in r.reason for r in res.roots))

    def test_divider_rs_zero_allowed_and_self_rs_zero_invalid(self):
        res = analyze(CircuitInput(device="emos", bias="divider", vdd_v=15, rd_kohm=2,
                                   rs_kohm=0, r1_kohm=200, r2_kohm=100, vt_v=2,
                                   k_ma_per_v2=0.5))
        self.assertEqual(res.status, "MODEL_VALID")
        self.assertAlmostEqual(res.vgsq_v, 5.0, places=6)
        self.assertAlmostEqual(res.idq_ma, 4.5, places=6)
        bad = analyze(replace(ee02(), rs_kohm=0))
        self.assertEqual(bad.status, "INVALID")

    def test_equations_include_substituted_values(self):
        eq = "\n".join("\n".join(s.lines) for s in analyze(ee02()).equations)
        self.assertIn("IDSS", eq)
        self.assertIn("0.5", eq)
        self.assertIn("2.0000", eq)
        self.assertIn("Saturation", eq)
        eq_fb = "\n".join("\n".join(s.lines) for s in analyze(
            CircuitInput(device="emos", bias="feedback", vdd_v=12, rd_kohm=2, rs_kohm=0,
                         vt_v=2, k_ma_per_v2=1)).equations)
        self.assertIn("VG = VD", eq_fb)
        eq_cut = "\n".join("\n".join(s.lines) for s in analyze(
            CircuitInput(device="emos", bias="fixed", vdd_v=15, rd_kohm=2, rs_kohm=0,
                         vg_v=1, vt_v=2, k_ma_per_v2=1)).equations)
        self.assertIn("Cutoff", eq_cut)
```

- [ ] **Step 2: Run tests to verify fail**

Run: `python -m unittest tests.test_fet_engine -v`
Expected: FAIL/ERROR (analyze ยังไม่สมบูรณ์)

- [ ] **Step 3: Implement `analyze()` + equation builder in `fet_engine.py`**

ทำตาม spec §6.2–§6.7:
1. `errors = validate_inputs(inp)`; ถ้ามี → `invalid_result`-style result (status INVALID, region "Invalid", errors, plot_ready False, equations=[])
2. คำนวณ `rs_eff`, `a`, `b`, `vg_div_v` (divider), `vth` (VP หรือ VT), `vg_base`
3. cutoff: `a <= vth + TOL` → IDQ=0, VGSQ=a, VS=0, VD=VDD, VDSQ=VDD, VG ตาม bias (feedback = VD), status CUTOFF, region Cutoff, check_pass=None, plot_ready=True, equations
4. coefficients → `quadratic_coefficients` → `solve_quadratic` → `QuadraticInfo`
5. สร้าง `RootCandidate` ทุก root ตาม filter §6.5 (reason ต้องมีคำสำคัญ: `"VGS"` เมื่อ domain ผิด/forward, `"VT"` เมื่อ eMOS VGS<VT, `"VDS"` เมื่อ VDS<0; ID≤0 reason)
6. accepted = candidates ที่ผ่าน; ถ้าไม่มี:
   - JFET + มี root `id>0` และ `vgs>TOL` → status INVALID (region "Invalid"), errors/message ระบุ forward bias, plot_ready=False
   - ไม่งั้น NO_PHYSICAL_ROOT (region "No physical root"), plot_ready=True, roots เก็บครบ, equations
7. ถ้ามีหลาย accepted → เลือก ID ต่ำสุด; root อื่นเปลี่ยนเป็น accepted=False reason tie-break
8. node voltages: `vs = id*rs_eff`, `vd = vdd - id*rd`, `vg = vd if feedback else vg_base`, `vds = vd - vs` (clamp -tol → 0), `vgs = a - b*id`, `check_rhs = vgs - vth`, `check_pass = vds + TOL >= check_rhs`
9. status: pass → MODEL_VALID/Saturation; fail → WARNING_OHMIC/Ohmic + warning ภาษาไทย/อังกฤษที่ชัด ("ไม่ครอบคลุม" / "not valid")
10. equations: 5 steps ตาม spec §6.7 (device law, bias relation + RG note, substitute/quadratic/cutoff, root selection with accepted/rejected reasons, node voltages + region check) — ใช้ ASCII/minus `-` และ `fmt_num`; ต้องมีข้อความ `"VG = VD"` ใน feedback, `"Cutoff"` ใน cutoff, `"Saturation"` ใน saturation

- [ ] **Step 4: Run tests to verify pass**

Run: `python -m unittest tests.test_fet_engine -v`
Expected: PASS ทุก test ของ Task 1–2

- [ ] **Step 5: Commit**

```bash
git add fet_engine.py tests/test_fet_engine.py
git commit -m "lab06: implement analyze statuses, root filtering and equations"
```

---
## Task 3: Sensitivity Study + `to_query()`

**Files:**
- Modify: `fet_engine.py`
- Modify: `tests/test_fet_engine.py`

**Interfaces:**
- Produces:
  - `sensitivity_study(base: AnalyzeResult) -> list[SensitivityRow]`
  - `to_query(inp: CircuitInput) -> str` (URL query string ไม่มี `?`; keys: `device,bias` + required keys ตาม combo; ใช้ `format(v, "g")` และ `urllib.parse.urlencode`; ไม่มี key ที่ไม่เกี่ยวข้อง)
  - `FIELD_ATTRS: dict[str, str]` (map query key → CircuitInput attr: vdd→vdd_v, rd→rd_kohm, rs→rs_kohm, rg→rg_kohm, r1→r1_kohm, r2→r2_kohm, vg→vg_v, idss→idss_ma, vp→vp_v, vt→vt_v, k→k_ma_per_v2)

- [ ] **Step 1: Add failing tests**

```python
from urllib.parse import parse_qs
from fet_engine import FIELD_ATTRS, sensitivity_study, to_query

class TestSensitivityAndQuery(unittest.TestCase):
    def test_to_query_roundtrip_fields_per_combo(self):
        q = parse_qs(to_query(ee02()))
        self.assertEqual(q["device"], ["jfet"])
        self.assertEqual(q["bias"], ["self"])
        for key in ("vdd", "rd", "rs", "rg", "idss", "vp"):
            self.assertIn(key, q)
        self.assertNotIn("vg", q)
        self.assertNotIn("vt", q)
        jf = parse_qs(to_query(replace(ee02(), bias="fixed", vg_v=-2, rs_kohm=0)))
        self.assertIn("vg", jf)
        self.assertNotIn("rs", jf)
        div = parse_qs(to_query(replace(ee02(), bias="divider", r1_kohm=400, r2_kohm=100)))
        self.assertTrue({"r1", "r2", "rs"} <= set(div))
        self.assertNotIn("rg", div)
        fb = parse_qs(to_query(CircuitInput(device="emos", bias="feedback", vdd_v=12,
                                            rd_kohm=2, vt_v=2, k_ma_per_v2=1)))
        self.assertIn("rg", fb)
        self.assertNotIn("rs", fb)
        self.assertNotIn("idss", fb)
        self.assertTrue({"vt", "k"} <= set(fb))
        self.assertEqual(FIELD_ATTRS["k"], "k_ma_per_v2")

    def test_sensitivity_ee02_rs_and_vdd(self):
        base = analyze(ee02())
        rows = sensitivity_study(base)
        keys = [(r.param_key, r.label) for r in rows]
        self.assertIn(("rs", "RS -20%"), keys)
        self.assertIn(("rs", "RS +20%"), keys)
        rs_plus = [r for r in rows if r.label == "RS +20%"][0]
        self.assertAlmostEqual(rs_plus.new_value, 1.2)
        expected = analyze(replace(ee02(), rs_kohm=1.2))
        self.assertAlmostEqual(rs_plus.idq_ma, expected.idq_ma, places=6)
        self.assertLess(rs_plus.delta_idq_ma, 0)
        self.assertIn("rs=1.2", rs_plus.query)
        vdd_rows = [r for r in rows if r.param_key == "vdd"]
        self.assertEqual(len(vdd_rows), 2)
        self.assertTrue(all(abs(r.delta_idq_ma) < 1e-9 for r in vdd_rows))

    def test_sensitivity_ee07_vg_and_invalid_row(self):
        base = analyze(CircuitInput(device="emos", bias="fixed", vdd_v=15, rd_kohm=2,
                                    rs_kohm=0, vg_v=4, vt_v=2, k_ma_per_v2=1))
        rows = sensitivity_study(base)
        vg_rows = {r.label: r for r in rows if r.param_key == "vg"}
        self.assertEqual(set(vg_rows), {"VG -1 V", "VG +1 V"})
        self.assertAlmostEqual(vg_rows["VG -1 V"].idq_ma, 1.0, places=6)
        self.assertEqual(vg_rows["VG +1 V"].status, "NO_PHYSICAL_ROOT")
        self.assertIsNone(vg_rows["VG +1 V"].idq_ma)

    def test_sensitivity_ee08_vt_and_k_directions(self):
        base = analyze(CircuitInput(device="emos", bias="divider", vdd_v=15, rd_kohm=2,
                                    rs_kohm=0.5, r1_kohm=200, r2_kohm=100, vt_v=2,
                                    k_ma_per_v2=0.5))
        rows = sensitivity_study(base)
        by_label = {r.label: r for r in rows}
        self.assertLess(by_label["VT +10%"].idq_ma, base.idq_ma)
        self.assertGreater(by_label["K +10%"].idq_ma, base.idq_ma)
        self.assertTrue({"R2 -10%", "R2 +10%", "RS -20%", "RS +20%"} <= set(by_label))

    def test_sensitivity_empty_for_invalid_or_no_root(self):
        self.assertEqual(sensitivity_study(analyze(CircuitInput(device="emos", bias="self"))), [])
        no_root = analyze(CircuitInput(device="emos", bias="fixed", vdd_v=15, rd_kohm=4,
                                       rs_kohm=0, vg_v=4, vt_v=2, k_ma_per_v2=1))
        self.assertEqual(sensitivity_study(no_root), [])
```

- [ ] **Step 2: Run tests to verify fail**

Run: `python -m unittest tests.test_fet_engine -v`
Expected: FAIL (ยังไม่มีฟังก์ชัน)

- [ ] **Step 3: Implement in `fet_engine.py`**

- `to_query`: ประกอบ dict ตาม combo (`relevant_keys`): device/bias + required fields; Fixed → `vdd,rd,rg,vg` + device params; Self → `vdd,rd,rs,rg`; Divider → `vdd,rd,r1,r2,rs`; Feedback → `vdd,rd,rg`; device params jfet/dmos = `idss,vp`, emos = `vt,k`
- `sensitivity_study`: base invalid/no-root/inputs None → `[]`; ใช้ `dataclasses.replace` กับ input base; สร้าง rows ตาม spec §10 (VDD±10%; Self/Divider RS±20% ถ้า rs>0; Fixed VG±1; Divider R2±10%; Feedback RD±20%; eMOS VT±10%, K±10%), เรียก `analyze` ต่อแถว, `delta = new - base` ถ้าทั้งคู่ไม่ None, `query = to_query(new_input)`, label ตาม test (`"RS -20%"`, `"VG +1 V"`, `"R2 -10%"`, `"RD +20%"`, `"VT +10%"`, `"K -10%"` ฯลฯ), unit `"V"`/`"kΩ"`/`"mA/V²"`

- [ ] **Step 4: Run tests to verify pass**

Run: `python -m unittest tests.test_fet_engine -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add fet_engine.py tests/test_fet_engine.py
git commit -m "lab06: add sensitivity study and query builder"
```

---

## Task 4: Presets EE01–EE09 + Coverage / Consistency / Model-Limit Checks

**Files:**
- Create: `fet_presets.py`
- Create: `tests/test_fet_presets.py`

**Interfaces:**
- Produces:
  - `ReferenceValues(idq_ma, vgsq_v, vdsq_v, vg_v, vs_v, vd_v, region="Saturation", status="MODEL_VALID")`
  - `Preset(code, device, bias, title, inputs, reference, note="")`
  - `PRESETS: dict[str, Preset]` (เรียง EE01..EE09), `PRESET_CODES: list[str]`
  - `COMBO_PRESET_CODES: dict[tuple[str, str], str]`, `DEVICE_DEFAULT_PRESET = {"jfet": "EE02", "dmos": "EE05", "emos": "EE07"}`
  - `get_preset(code: str) -> Preset | None`
  - `ModelLimitDemo(code, title, inputs, expected_status, expected_region, explanation)`
  - `MODEL_LIMIT_DEMOS: list[ModelLimitDemo]`
  - `CoverageCheck(preset, result, passed, mismatches)`, `ConsistencyRow(code, device, bias, device_law_id_ma, residual_ma, bias_residual_v, vds_residual_v, passed)`, `LimitCheck(demo, result, passed)`
  - `check_coverage() -> list[CoverageCheck]`
  - `check_consistency() -> list[ConsistencyRow]`
  - `check_model_limits() -> list[LimitCheck]`
  - `SENSITIVITY_EVIDENCE = [("EE02", "rs"), ("EE07", "vg"), ("EE08", "vt")]`

- [ ] **Step 1: Write failing tests**

```python
import unittest
from dataclasses import replace

import fet_presets as fp
from fet_engine import analyze

class TestPresets(unittest.TestCase):
    def test_nine_presets_and_combo_map(self):
        self.assertEqual(fp.PRESET_CODES,
                         [f"EE0{i}" for i in range(1, 10)])
        combos = {(p.device, p.bias) for p in fp.PRESETS.values()}
        expected = {
            ("jfet", "fixed"), ("jfet", "self"), ("jfet", "divider"),
            ("dmos", "fixed"), ("dmos", "self"), ("dmos", "divider"),
            ("emos", "fixed"), ("emos", "divider"), ("emos", "feedback"),
        }
        self.assertEqual(combos, expected)
        self.assertEqual(set(fp.COMBO_PRESET_CODES), expected)
        for code, preset in fp.PRESETS.items():
            self.assertEqual(fp.COMBO_PRESET_CODES[(preset.device, preset.bias)], code)
        self.assertEqual(fp.DEVICE_DEFAULT_PRESET,
                         {"jfet": "EE02", "dmos": "EE05", "emos": "EE07"})

    def test_preset_parameters_match_spec(self):
        p = fp.PRESETS
        self.assertEqual((p["EE01"].inputs.vdd_v, p["EE01"].inputs.rd_kohm,
                          p["EE01"].inputs.rs_kohm, p["EE01"].inputs.vg_v,
                          p["EE01"].inputs.idss_ma, p["EE01"].inputs.vp_v),
                         (15, 2, 0, -2, 8, -4))
        self.assertEqual((p["EE03"].inputs.rd_kohm, p["EE03"].inputs.rs_kohm,
                          p["EE03"].inputs.r1_kohm, p["EE03"].inputs.r2_kohm),
                         (1, 1, 400, 100))
        self.assertEqual((p["EE06"].inputs.rd_kohm, p["EE06"].inputs.rs_kohm), (0.5, 0.2))
        self.assertEqual((p["EE08"].inputs.r1_kohm, p["EE08"].inputs.r2_kohm), (200, 100))
        self.assertEqual((p["EE09"].inputs.vdd_v, p["EE09"].inputs.rd_kohm,
                          p["EE09"].inputs.vt_v, p["EE09"].inputs.k_ma_per_v2),
                         (12, 2, 2, 1))

    def test_reference_values_match_analyze(self):
        for code, preset in fp.PRESETS.items():
            with self.subTest(code=code):
                res = analyze(preset.inputs)
                ref = preset.reference
                self.assertEqual(res.status, ref.status)
                self.assertEqual(res.region, ref.region)
                for got, want in ((res.idq_ma, ref.idq_ma), (res.vgsq_v, ref.vgsq_v),
                                  (res.vdsq_v, ref.vdsq_v), (res.vg_v, ref.vg_v),
                                  (res.vs_v, ref.vs_v), (res.vd_v, ref.vd_v)):
                    self.assertAlmostEqual(got, want, places=4)

    def test_check_coverage_all_pass(self):
        checks = fp.check_coverage()
        self.assertEqual(len(checks), 9)
        self.assertTrue(all(c.passed for c in checks),
                        [c.mismatches for c in checks if not c.passed])

    def test_check_consistency_all_pass(self):
        rows = fp.check_consistency()
        self.assertEqual(len(rows), 9)
        for row in rows:
            with self.subTest(code=row.code):
                self.assertTrue(row.passed)
                self.assertLess(abs(row.residual_ma), 1e-6)
                self.assertLess(abs(row.bias_residual_v), 1e-6)
                self.assertLess(abs(row.vds_residual_v), 1e-6)

    def test_model_limit_demos(self):
        self.assertEqual([d.code for d in fp.MODEL_LIMIT_DEMOS],
                         ["LIM-1", "LIM-2", "LIM-3", "LIM-4", "LIM-5"])
        checks = fp.check_model_limits()
        self.assertEqual(len(checks), 5)
        by_code = {c.demo.code: c for c in checks}
        self.assertEqual(by_code["LIM-1"].result.status, "CUTOFF")
        self.assertEqual(by_code["LIM-2"].result.status, "WARNING_OHMIC")
        self.assertEqual(by_code["LIM-3"].result.status, "INVALID")
        self.assertEqual(by_code["LIM-4"].result.status, "CUTOFF")
        self.assertEqual(by_code["LIM-5"].result.status, "NO_PHYSICAL_ROOT")
        self.assertTrue(all(c.passed for c in checks))
```

- [ ] **Step 2: Run tests to verify fail**

Run: `python -m unittest tests.test_fet_presets -v`
Expected: ERROR (module ยังไม่มี)

- [ ] **Step 3: Implement `fet_presets.py`**

- สร้าง `PRESETS` ตามตาราง spec §4 (reference ใช้ค่าที่ปัด 6 ตำแหน่งในเอกสาร): EE01–EE09 พร้อม `CircuitInput` ครบทุก field ที่เกี่ยวกับ combo (ใส่ rg=1000 สำหรับ fixed/self/feedback); title เช่น `"JFET — Fixed Bias"`
- LIM-1: `replace(PRESETS["EE07"].inputs, vg_v=1.0)` → CUTOFF/Cutoff
- LIM-2: `replace(PRESETS["EE02"].inputs, vdd_v=6.0)` → WARNING_OHMIC/Ohmic
- LIM-3: `replace(PRESETS["EE01"].inputs, vg_v=1.0)` → INVALID/Invalid
- LIM-4: `replace(PRESETS["EE04"].inputs, vg_v=-5.0)` → CUTOFF/Cutoff
- LIM-5: `replace(PRESETS["EE07"].inputs, rd_kohm=4.0)` → NO_PHYSICAL_ROOT/"No physical root"
- `check_coverage`: `analyze(p.inputs)` เทียบ reference ทุก field tolerance `1e-4`; status/region ตรง; mismatches list ข้อความ; `passed = not mismatches`
- `check_consistency`: ใช้ `bias_constants`, `device_law_ma`, `effective_rs_kohm`:
  - `id_law = device_law_ma(inp, res.vgsq_v)`, `residual_ma = id_law - res.idq_ma`
  - `a, b = bias_constants(inp)`, `bias_residual_v = (a - b*res.idq_ma) - res.vgsq_v`
  - `vds_expected = inp.vdd_v - res.idq_ma*(inp.rd_kohm + effective_rs_kohm(inp))`, `vds_residual_v = vds_expected - res.vdsq_v`
  - `passed = max(abs(...)) < 1e-6`
- `check_model_limits`: `analyze(d.inputs)`, `passed = status == expected_status and region == expected_region`

- [ ] **Step 4: Run tests to verify pass**

Run: `python -m unittest tests.test_fet_presets -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add fet_presets.py tests/test_fet_presets.py
git commit -m "lab06: add EE01-EE09 presets and validation checks"
```

---

## Task 5: Plots Module (Transfer × Bias, Drain Load Line)

**Files:**
- Create: `fet_plots.py`
- Create: `tests/test_fet_plots.py`

**Interfaces:**
- Consumes: `AnalyzeResult` / `CircuitInput` / `bias_constants` / `effective_rs_kohm` / `device_law_ma`
- Produces:
  - `transfer_chart_png(result: AnalyzeResult) -> bytes`
  - `loadline_chart_png(result: AnalyzeResult) -> bytes`
  - `png_data_uri(png: bytes) -> str` (`"data:image/png;base64," + ...`)
  - `render_charts(result: AnalyzeResult) -> tuple[str | None, str | None]` (คืน `(None, None)` ถ้า `not result.plot_ready`)
  - ต้อง raise `ValueError` ถ้าเรียก `transfer_chart_png`/`loadline_chart_png` ด้วย `plot_ready=False`

- [ ] **Step 1: Write failing tests**

```python
import base64
import unittest
import warnings
from dataclasses import replace

import matplotlib.pyplot as plt

import fet_plots
import fet_presets as fp
from fet_engine import analyze

PNG_SIG = b"\x89PNG\r\n\x1a\n"

class TestPlots(unittest.TestCase):
    def test_png_signatures_for_valid_case(self):
        res = analyze(fp.PRESETS["EE02"].inputs)
        for fn in (fet_plots.transfer_chart_png, fet_plots.loadline_chart_png):
            png = fn(res)
            self.assertTrue(png.startswith(PNG_SIG))
            self.assertGreater(len(png), 500)

    def test_render_charts_returns_2_data_uris(self):
        res = analyze(fp.PRESETS["EE03"].inputs)
        transfer_uri, load_uri = fet_plots.render_charts(res)
        for uri in (transfer_uri, load_uri):
            self.assertTrue(uri.startswith("data:image/png;base64,"))
            raw = base64.b64decode(uri.split(",", 1)[1])
            self.assertTrue(raw.startswith(PNG_SIG))

    def test_cutoff_and_ohmic_and_no_root_still_plot(self):
        cutoff = analyze(replace(fp.PRESETS["EE07"].inputs, vg_v=1.0))
        ohmic = analyze(replace(fp.PRESETS["EE02"].inputs, vdd_v=6.0))
        no_root = analyze(replace(fp.PRESETS["EE07"].inputs, rd_kohm=4.0))
        for res in (cutoff, ohmic, no_root):
            with self.subTest(status=res.status):
                self.assertTrue(res.plot_ready)
                self.assertTrue(fet_plots.transfer_chart_png(res).startswith(PNG_SIG))
                self.assertTrue(fet_plots.loadline_chart_png(res).startswith(PNG_SIG))

    def test_invalid_not_plot_ready_and_raises(self):
        bad = analyze(replace(fp.PRESETS["EE01"].inputs, vg_v=1.0))
        self.assertFalse(bad.plot_ready)
        self.assertEqual(fet_plots.render_charts(bad), (None, None))
        with self.assertRaises(ValueError):
            fet_plots.transfer_chart_png(bad)
        with self.assertRaises(ValueError):
            fet_plots.loadline_chart_png(bad)

    def test_chart_changes_when_rs_changes(self):
        a = fet_plots.transfer_chart_png(analyze(fp.PRESETS["EE02"].inputs))
        b = fet_plots.transfer_chart_png(analyze(replace(fp.PRESETS["EE02"].inputs, rs_kohm=2.0)))
        self.assertNotEqual(a, b)

    def test_no_ascii_glyph_warnings(self):
        res = analyze(fp.PRESETS["EE09"].inputs)
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            fet_plots.render_charts(res)
        self.assertFalse(any("Glyph" in str(w.message) for w in caught))

    def test_no_figure_leak(self):
        res = analyze(fp.PRESETS["EE02"].inputs)
        before = list(plt.get_fignums())
        for _ in range(3):
            fet_plots.render_charts(res)
        self.assertEqual(list(plt.get_fignums()), before)
```

- [ ] **Step 2: Run tests to verify fail**

Run: `python -m unittest tests.test_fet_plots -v`
Expected: ERROR (module ยังไม่มี)

- [ ] **Step 3: Implement `fet_plots.py`** ตาม spec §9

- ตั้ง `matplotlib.use("Agg")` ก่อน import `pyplot`; module-level `threading.Lock()`
- ช่วงแกน/เส้น/legend/title ตาม spec §9.1–§9.2 (label อังกฤษ ASCII: `VGS (V)`, `ID (mA)`, `VDS (V)`, title `Transfer Characteristic x Bias Line — ...`, `DC Drain Load Line — ...`; ใช้ `"-"`/`"—"`? ใช้ ASCII hyphen ใน matplotlib เพื่อกัน glyph warning — ใช้ `" - "` แทน `"—"`)
- `transfer_chart_png`: วาด curve, bias line (b>0 เฉพาะ `VGS ≤ a`; b=0 เส้นตั้ง), threshold dashed line, Q marker + annotation (cutoff Q ที่ `(VGSQ, 0)`), `NO_PHYSICAL_ROOT` วาดรากที่ reject เป็น `x` + ข้อความ `No physical Q-point`, `WARNING_OHMIC` แสดง warning text บนกราฟ; y-limit/legend/grid
- `loadline_chart_png`: load line `(VDD,0)`–`(0,VDD/(RD+RS_eff))`, Q marker + dashed guides; `WARNING_OHMIC` warning text; `NO_PHYSICAL_ROOT` แสดงข้อความ `No physical Q-point` (ไม่มี marker); cutoff Q ที่ `(VDD,0)`
- ใช้ `io.BytesIO`, `fig.savefig(buf, format="png", bbox_inches="tight", dpi=110, facecolor="white")`, `plt.close(fig)` ใน `finally`; ทุกอย่างใน `with _PLOT_LOCK:`
- `png_data_uri`, `render_charts`

- [ ] **Step 4: Run tests to verify pass**

Run: `python -m unittest tests.test_fet_plots -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add fet_plots.py tests/test_fet_plots.py
git commit -m "lab06: add transfer/bias and drain load line charts"
```

---
## Task 6: Flask App — Query Parser, Index Page, Templates, CSS

**Files:**
- Create: `app.py`
- Create: `templates/base.html`, `templates/index.html`, `templates/_result.html`
- Create: `static/style.css`
- Create: `tests/test_fet_web.py`
- Modify: `requirements.txt` (add `Flask>=3.0,<4`)

**Interfaces:**
- Consumes: `fet_engine` (`analyze`, `invalid_result`, `sensitivity_study`, `to_query`, `fmt_num`, constants, `FIELD_ATTRS`), `fet_presets`, `fet_plots` (`render_charts`)
- Produces:
  - `RequestState(result, form_values, active_preset, device, bias)` (frozen dataclass)
  - `resolve_request(args) -> RequestState`
  - `app = create_app()` (Flask instance; importable เป็น `from app import app`)
  - `create_app() -> Flask`
  - routes `GET /`, `GET /validation`, static `/static/style.css`
  - helper `build_validation_context() -> dict` (ใช้ใน Task 7)

**Query parsing rules (spec §7.5):**
- ไม่มี query เลย (`not args`) → preset EE02
- `preset=EE01..EE09` (ไม่สนตัวพิมพ์เล็ก/ใหญ่) → ใช้ preset เป็น base; override ได้เฉพาะ key ที่เกี่ยวข้องกับ combo นั้น (ดู `relevant_keys`); key อื่น ignore
- ไม่มี preset → ต้องมี `device`, `bias`; device ∈ `jfet,dmos,emos`; bias ∈ `fixed,self,divider,feedback`; ต้องอยู่ใน `SUPPORTED_COMBOS`
- required keys ของ combo: `vdd,rd` + (jfet/dmos: `idss,vp` | emos: `vt,k`) + (fixed: `vg` | self: `rs` | divider: `r1,r2,rs` | feedback: ไม่มี); `rg` optional เฉพาะ fixed/self/feedback default `1000`
- key ที่จำเป็นขาด/ว่าง → error `"ต้องระบุ VDD"` (ใช้ key.upper()) → `INVALID`; non-numeric → error `"VDD ต้องเป็นตัวเลข (ได้รับ 'abc')"` → `INVALID`; **ห้ามใส่ default แทนค่าที่ขาด**
- preset ไม่รู้จัก → `INVALID` error "ไม่รู้จัก preset ..."
- combo ไม่รองรับ → `INVALID` error ที่มีคำว่า `"ไม่รองรับ"` + รายการ combo ที่รองรับ
- form_values: dict str ของ key ที่เกี่ยวข้องกับ combo ที่จะแสดงใน form (ใช้ raw string ที่ผู้ใช้ส่งมา ถ้ามี; ถ้า preset และไม่ได้ override ใช้ `format(v, "g")`; rg ที่ขาดให้ "1000")
- device/bias ที่ไม่รู้จัก: fallback สำหรับ render เป็น `"jfet"`/`"self"` แต่ยังใส่ error message ของค่าที่ส่งมา

- [ ] **Step 1: Write failing web tests** `tests/test_fet_web.py`

```python
import unittest
from dataclasses import replace

from app import app, resolve_request
import fet_engine as eng
import fet_presets as fp

class TestWebIndex(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = app.test_client()

    def get(self, url):
        resp = self.client.get(url)
        return resp, resp.get_data(as_text=True)

    def test_index_default_ee02(self):
        resp, html = self.get("/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("text/html", resp.headers["Content-Type"].lower())
        self.assertIn("charset=utf-8", resp.headers["Content-Type"].lower())
        self.assertIn("คำนวณ", html)
        self.assertIn("MODEL_VALID", html)
        self.assertIn("2.0000", html)
        self.assertIn("EE01", html)
        self.assertIn("EE09", html)
        self.assertGreaterEqual(html.count("data:image/png;base64,"), 2)

    def test_all_presets_render_reference_values(self):
        for code in fp.PRESET_CODES:
            with self.subTest(code=code):
                preset = fp.PRESETS[code]
                res = eng.analyze(preset.inputs)
                resp, html = self.get("/?preset=" + code)
                self.assertEqual(resp.status_code, 200)
                self.assertIn("MODEL_VALID", html)
                for value in (res.idq_ma, res.vgsq_v, res.vdsq_v,
                              res.vg_v, res.vs_v, res.vd_v):
                    self.assertIn(eng.fmt_num(value), html)
                self.assertGreaterEqual(html.count("data:image/png;base64,"), 2)

    def test_er01_rs_change_changes_q(self):
        _, html1 = self.get("/?preset=EE02")
        _, html2 = self.get("/?preset=EE02&rs=2")
        res2 = eng.analyze(replace(fp.PRESETS["EE02"].inputs, rs_kohm=2.0))
        self.assertLess(res2.idq_ma, 2.0)
        self.assertIn(eng.fmt_num(res2.idq_ma), html2)
        self.assertNotEqual(html1, html2)
        q = resolve_request({"preset": "EE02", "rs": "2"})
        self.assertAlmostEqual(q.result.idq_ma, res2.idq_ma, places=6)

    def test_er01_vg_change_changes_q(self):
        _, html = self.get("/?preset=EE07&vg=3")
        self.assertIn("1.0000", html)
        self.assertIn("3.0000", html)
        self.assertIn("13.0000", html)

    def test_er02_cutoff_emos(self):
        resp, html = self.get("/?preset=EE07&vg=1")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("CUTOFF", html)
        self.assertIn("Cutoff", html)
        self.assertIn("0.0000", html)
        self.assertNotIn("MODEL_VALID", html)

    def test_er02_ohmic_warning(self):
        resp, html = self.get("/?preset=EE02&vdd=6")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("WARNING_OHMIC", html)
        self.assertIn("Ohmic", html)
        self.assertIn("FAIL", html)
        self.assertGreaterEqual(html.count("data:image/png;base64,"), 2)

    def test_er02_invalid_jfet_forward_gate(self):
        resp, html = self.get("/?preset=EE01&vg=1")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("INVALID", html)
        self.assertNotIn("MODEL_VALID", html)
        self.assertNotIn("data:image/png;base64,", html)

    def test_no_physical_root_page(self):
        resp, html = self.get("/?preset=EE07&rd=4")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("NO_PHYSICAL_ROOT", html)
        self.assertIn("ไม่มี Q", html)
        self.assertGreaterEqual(html.count("data:image/png;base64,"), 2)

    def test_invalid_numeric_and_missing_fields(self):
        for url, needle in [
            ("/?preset=EE02&vdd=abc", "VDD"),
            ("/?preset=EE02&vdd=nan", "VDD"),
            ("/?preset=EE02&vdd=", "VDD"),
            ("/?preset=EE02&rd=inf", "RD"),
            ("/?preset=EE02&vp=1", "VP"),
            ("/?preset=EE02&idss=0", "IDSS"),
            ("/?preset=EE08&r1=0", "R1"),
            ("/?device=emos&bias=divider", "ต้องระบุ"),
        ]:
            with self.subTest(url=url):
                resp, html = self.get(url)
                self.assertEqual(resp.status_code, 200)
                self.assertIn("INVALID", html)
                self.assertIn(needle, html)
                self.assertNotIn("data:image/png;base64,", html)
                self.assertNotIn("MODEL_VALID", html)

    def test_custom_full_query_and_optional_rg(self):
        _, html = self.get("/?device=jfet&bias=self&vdd=15&rd=2&rs=1&idss=8&vp=-4")
        self.assertIn("MODEL_VALID", html)
        self.assertIn("2.0000", html)
        self.assertIn('value="1000"', html)
        _, html2 = self.get("/?device=jfet&bias=divider&vdd=15&rd=1&rs=1&r1=400&r2=100&idss=8&vp=-4")
        self.assertIn("MODEL_VALID", html2)
        self.assertIn("4.1270", html2)

    def test_unsupported_combo(self):
        resp, html = self.get("/?device=emos&bias=self")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("INVALID", html)
        self.assertIn("ไม่รองรับ", html)
        self.assertNotIn("data:image/png;base64,", html)

    def test_emos_divider_cutoff(self):
        resp, html = self.get("/?preset=EE08&r1=400&r2=10")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("CUTOFF", html)
        self.assertIn("Cutoff", html)
        self.assertNotIn("MODEL_VALID", html)
        self.assertGreaterEqual(html.count("data:image/png;base64,"), 2)

    def test_irrelevant_keys_ignored_with_preset(self):
        _, html = self.get("/?preset=EE02&vt=99&r1=1&bogus=xyz")
        self.assertIn("MODEL_VALID", html)
        self.assertIn("2.0000", html)

    def test_sensitivity_query_roundtrip(self):
        from urllib.parse import parse_qsl
        state = resolve_request({"preset": "EE02"})
        checked = 0
        for row in eng.sensitivity_study(state.result):
            if row.idq_ma is None:
                continue
            q = dict(parse_qsl(row.query))
            again = resolve_request(q)
            self.assertAlmostEqual(again.result.idq_ma, row.idq_ma, places=6)
            checked += 1
        self.assertGreaterEqual(checked, 4)

    def test_no_stale_q_after_invalid(self):
        _, html_ok = self.get("/?preset=EE02")
        self.assertIn("2.0000", html_ok)
        _, html_bad = self.get("/?preset=EE01&vg=1")
        self.assertIn("INVALID", html_bad)
        self.assertNotIn("2.0000", html_bad)

    def test_form_fields_follow_combo(self):
        def names(html):
            return set(html.split('name="')[1:])
        _, h = self.get("/?preset=EE09")
        self.assertIn('name="rg"', h)
        self.assertNotIn('name="rs"', h)
        self.assertNotIn('name="r1"', h)
        _, h3 = self.get("/?preset=EE03")
        self.assertIn('name="r1"', h3)
        self.assertIn('name="r2"', h3)
        self.assertIn('name="rs"', h3)
        self.assertNotIn('name="vg"', h3)
        self.assertNotIn('name="rg"', h3)
        _, h7 = self.get("/?preset=EE07")
        self.assertIn('name="vt"', h7)
        self.assertIn('name="k"', h7)
        self.assertNotIn('name="idss"', h7)
        self.assertNotIn('name="vp"', h7)
        _, h1 = self.get("/?preset=EE01")
        self.assertIn('name="vg"', h1)
        self.assertIn('name="rg"', h1)
        self.assertNotIn('name="rs"', h1)

    def test_css_served(self):
        resp = self.client.get("/static/style.css")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("text/css", resp.headers["Content-Type"].lower())
```

- [ ] **Step 2: Run tests to verify fail**

Run: `python -m unittest tests.test_fet_web -v`
Expected: ERROR (app/templates ยังไม่มี)

- [ ] **Step 3: Implement `app.py` + templates + CSS**

`app.py`:
- `resolve_request` ตามกฎใน Interfaces; ใช้ `eng.FIELD_ATTRS` และ `relevant_keys(device, bias)`; parse float แบบ defensive; เรียก `eng.invalid_result(...)` เมื่อ parse error/unknown preset/unsupported combo; เรียก `eng.analyze(inp)` เมื่อครบถ้วน
- `create_app()`: `Flask(__name__)`; `@app.get("/")` เรียก `resolve_request(request.args)`, `fet_plots.render_charts(result)`, `eng.sensitivity_study(result)`, สร้าง `device_tabs`, `bias_tabs`, `preset_cards`; `render_template("index.html", ...)`; ส่ง `fmt_num=eng.fmt_num`, `device_label`, `bias_label`, `transfer_uri`, `loadline_uri`, `sensitivity`, `form_values`, `active_preset`, `device`, `bias`, `result`, `device_tabs`, `bias_tabs`, `preset_cards`
- module-level `app = create_app()`; `if __name__ == "__main__": app.run(host="127.0.0.1", port=5000, debug=False)`
- `templates/base.html`: `<html lang="th">`, charset, title block, nav ลิงก์ `/` และ `/validation`, static CSS link, content block
- `templates/index.html`: extends base; preset chips (links `/?preset={{ p.code }}`, active class); device tabs + bias tabs (links ไป preset, active class); form GET `/` (hidden device/bias; fields ตาม combo: VDD, RD, device params, bias params, และ input `name="rg"` สำหรับ fixed/self/feedback (optional default 1000; divider ไม่มีช่อง RG); submit button "คำนวณ / อัปเดต Q-point"); include `_result.html`; graphs section (2 `<img>` data URI หรือ placeholder); sensitivity table (rows + Δ + link `/?{{ row.query }}` "ใช้ค่านี้" + direction text “IDQ เพิ่มขึ้น/ลดลง/ไม่เปลี่ยน” จาก `delta_idq_ma`; empty → "ไม่มี sensitivity (ผลยังไม่ยืนยัน)")
- `templates/_result.html`: status banner (`status-{{ result.status|lower }}`) + `{{ result.status }}` + region + device/bias labels + message; errors/warnings lists; Q table (ถ้า `result.idq_ma is not none`: IDQ, VGSQ, VDSQ, VG, VS, VD + check row PASS/FAIL/N/A); ถ้าไม่มี Q แสดง `<p class="no-q">— ไม่มี Q-point ที่ยืนยันได้</p>` (ต้องมีคำว่า "ไม่มี Q"); roots table (ID/VGS/VDS/ผล/เหตุผล); equations steps; ต้องไม่มีข้อความ static `MODEL_VALID` ใน template
- `static/style.css`: CSS เองทั้งหมด (ไม่ import external); responsive layout, status colors, tables, chips/tabs, form grid, equation monospace, images max-width 100%; `.status-model_valid`, `.status-warning_ohmic`, `.status-cutoff`, `.status-invalid`, `.status-no_physical_root`
- `requirements.txt`: เพิ่ม `Flask>=3.0,<4` (คง matplotlib)

- [ ] **Step 4: Run tests to verify pass**

Run: `python -m unittest tests.test_fet_web -v`
Expected: PASS (Task 6 tests; Task 7 `/validation` ยังไม่ทำ)

- [ ] **Step 5: Commit**

```bash
git add app.py templates static tests/test_fet_web.py requirements.txt
git commit -m "lab06: add Flask analyzer UI with query parser and charts"
```

---

## Task 7: Validation Page (`/validation`)

**Files:**
- Modify: `app.py`
- Create: `templates/validation.html`
- Modify: `tests/test_fet_web.py`

**Interfaces:**
- Consumes: `fet_presets.check_coverage`, `check_consistency`, `check_model_limits`, `SENSITIVITY_EVIDENCE`, `PRESETS`, `fet_plots.render_charts`, `eng.sensitivity_study`
- Produces: `build_validation_context() -> dict` (keys: `coverage`, `consistency`, `limits`, `worked_examples`, `graph_cards`, `sensitivity_sets`, `coverage_passed`, `consistency_passed`, `limits_passed`); route `GET /validation`

- [ ] **Step 1: Add failing tests** to `tests/test_fet_web.py`

```python
class TestWebValidation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = app.test_client()

    def test_validation_page_content(self):
        resp = self.client.get("/validation")
        html = resp.get_data(as_text=True)
        self.assertEqual(resp.status_code, 200)
        self.assertIn("charset=utf-8", resp.headers["Content-Type"].lower())
        for code in fp.PRESET_CODES:
            self.assertIn(code, html)
        self.assertIn("9/9", html)
        self.assertIn("PASS", html)
        self.assertIn("Equation Consistency", html)
        self.assertIn("Sensitivity", html)
        self.assertIn("Graphical", html)
        self.assertIn("Model Limits", html)
        for code in ("LIM-1", "LIM-2", "LIM-3", "LIM-4", "LIM-5"):
            self.assertIn(code, html)
        for status in ("MODEL_VALID", "WARNING_OHMIC", "CUTOFF", "INVALID", "NO_PHYSICAL_ROOT"):
            self.assertIn(status, html)
        self.assertGreaterEqual(html.count("data:image/png;base64,"), 6)
        self.assertIn("RS -20%", html)
        self.assertIn("VG -1 V", html)
        self.assertIn("VT +10%", html)
        self.assertIn("preset=EE02", html)

    def test_build_validation_context_counts(self):
        from app import build_validation_context
        ctx = build_validation_context()
        self.assertEqual(ctx["coverage_passed"], 9)
        self.assertEqual(ctx["consistency_passed"], 9)
        self.assertEqual(ctx["limits_passed"], 5)
        self.assertEqual(len(ctx["graph_cards"]), 3)
        self.assertEqual(len(ctx["sensitivity_sets"]), 3)
        self.assertEqual([c["preset"].code for c in ctx["worked_examples"]],
                         ["EE02", "EE06", "EE08"])
        for card in ctx["graph_cards"]:
            self.assertTrue(card["transfer_uri"].startswith("data:image/png;base64,"))
            self.assertTrue(card["loadline_uri"].startswith("data:image/png;base64,"))
```

- [ ] **Step 2: Run tests to verify fail**

Run: `python -m unittest tests.test_fet_web -v`
Expected: FAIL (404 / ยังไม่มี build_validation_context)

- [ ] **Step 3: Implement `build_validation_context()` + `/validation` + `templates/validation.html`**

- `build_validation_context`: `coverage = presets.check_coverage()` map by code; `consistency = presets.check_consistency()`; `limits = presets.check_model_limits()`; `worked_examples = [coverage_by_code[c] for c in ("EE02","EE06","EE08")]`; `graph_cards` จาก codes `("EE02","EE06","EE09")` ใช้ `coverage_by_code[code].result` + `fet_plots.render_charts` แล้วเก็บเป็น dict `{"code": code, "preset": coverage_by_code[code].preset, "result": ..., "transfer_uri": transfer_uri, "loadline_uri": loadline_uri}`; `sensitivity_sets` จาก `presets.SENSITIVITY_EVIDENCE`: แต่ละ set เป็น dict `{"code": code, "param_key": key, "preset": ..., "result": ..., "rows": [r for r in eng.sensitivity_study(result) if r.param_key == key]}`; counts จาก `sum(1 for ... if .passed)`; return dict
- `templates/validation.html`: extends base; nav active; summary bar `{{ coverage_passed }}/9`, `{{ consistency_passed }}/9`, `{{ limits_passed }}/5`; Coverage table (code/device/bias/params summary/Q/status/region/reference/PASS-FAIL/link `/?preset={{ code }}`); Equation Consistency table (9 rows + residuals) + worked examples loop (show `c.result.equations` steps); Graphical cards (3 cases × 2 charts + caption); Sensitivity sets loop (table rows: label,new value,status,IDQ,VGSQ,VDSQ,ΔIDQ,direction,link `/?{{ row.query }}`); Model Limits table (LIM code, title, status/region, message, explanation, link เปิดใน Analyzer ด้วย `/?{{ to_query(limit.demo.inputs) }}` — ส่ง `to_query=eng.to_query` เข้า template context ใน route); Reproduce section (commands `python -m unittest discover -s tests -v`, `python app.py`, URL)
- route `@app.get("/validation")` returns `render_template("validation.html", **build_validation_context(), fmt_num=eng.fmt_num, device_labels=eng.DEVICE_LABELS, bias_labels=eng.BIAS_LABELS, to_query=eng.to_query)`

- [ ] **Step 4: Run tests to verify pass**

Run: `python -m unittest tests.test_fet_web -v`
Expected: PASS ทุก web test

- [ ] **Step 5: Commit**

```bash
git add app.py templates/validation.html tests/test_fet_web.py
git commit -m "lab06: add live validation evidence page"
```

---

## Task 8: Real Evidence, Validation Report, README, Final Regression & Push

**Files:**
- Create: `scripts/export_lab06_graphs.py`
- Create: `docs/evidence/lab06_*.png`
- Create: `outputs/lab06_*.png`
- Create: `docs/validation-lab06.md`
- Modify: `README.md`
- Commit: `docs/superpowers/specs/2026-12-22-fet-bias-web-design.md`, `docs/superpowers/plans/2026-12-22-fet-bias-web.md`
- ห้ามแตะ: `jfet_analyzer.py`, `tests/test_jfet_analyzer.py`, `docs/design.md`, `docs/validation.md`, root `design.md` (untracked ของผู้ใช้)

**Interfaces:**
- Consumes: ทุกโมดูล/เทมเพลตจาก Task 1–7, Flask app จริง, browser tools (ตาม skill `browser`)
- Produces: หลักฐานรันจริงที่ตรวจย้อนหลังได้ + commit สุดท้ายบน `origin/main`

- [ ] **Step 1: Run full regression และบันทึกผลจริง**

Run: `python -m unittest discover -s tests -v`
Expected: tests ของ Lab 5 ทั้ง 29 รายการ + tests ใหม่ทั้งหมด `OK` (บันทึกจำนวน `Ran N tests` จริงไว้ใช้ใน README/docs)

ตรวจว่าไฟล์ Lab 5 ไม่ถูกแก้:
Run: `git diff --name-only 5982d3330c9e2af663794a016a4a525685456684 -- jfet_analyzer.py tests/test_jfet_analyzer.py docs/design.md docs/validation.md`
Expected: ไม่มี output

- [ ] **Step 2: สร้างกราฟหลักฐานจริงจาก engine**

สร้าง `scripts/export_lab06_graphs.py`:

```python
"""Export real Lab 06 charts from the analyzing engine as PNG files."""

from pathlib import Path

from fet_engine import analyze
from fet_plots import loadline_chart_png, transfer_chart_png
from fet_presets import PRESETS


def main() -> None:
    out_dir = Path("outputs")
    out_dir.mkdir(exist_ok=True)
    for code in ("EE02", "EE06", "EE09"):
        result = analyze(PRESETS[code].inputs)
        if not result.plot_ready:
            raise SystemExit(f"{code} is not plot_ready: {result.errors}")
        stem = f"lab06_{code.lower()}"
        (out_dir / f"{stem}_transfer.png").write_bytes(transfer_chart_png(result))
        (out_dir / f"{stem}_loadline.png").write_bytes(loadline_chart_png(result))
        print(f"wrote outputs/{stem}_transfer.png and outputs/{stem}_loadline.png")


if __name__ == "__main__":
    main()
```

Run: `python scripts/export_lab06_graphs.py`
Expected: มีไฟล์ `outputs/lab06_ee02_transfer.png`, `lab06_ee02_loadline.png`, `lab06_ee06_transfer.png`, `lab06_ee06_loadline.png`, `lab06_ee09_transfer.png`, `lab06_ee09_loadline.png` ขนาด > 0 ทุกไฟล์

- [ ] **Step 3: เปิด Flask จริงและเก็บ screenshot จาก browser**

Start server แบบ background: `python app.py` (จาก working directory ของ repo) แล้วรอจน `http://127.0.0.1:5000/` ตอบ 200 (ห้ามใช้ port อื่นถ้า 5000 ว่าง)

ใช้ skill `browser` ก่อนเรียก browser tool ครั้งแรก; เปิด tab และระบุ `tabID` ชัดเจนทุกครั้ง; สร้างโฟลเดอร์ `docs/evidence/` แล้วบันทึก screenshot เต็มหน้าเป็นไฟล์ PNG:

| URL | ไฟล์ |
|---|---|
| `http://127.0.0.1:5000/` | `docs/evidence/lab06_index_ee02.png` |
| `http://127.0.0.1:5000/?preset=EE03` | `docs/evidence/lab06_index_ee03_divider.png` |
| `http://127.0.0.1:5000/?preset=EE02&vdd=6` | `docs/evidence/lab06_index_ohmic_warning.png` |
| `http://127.0.0.1:5000/?preset=EE01&vg=1` | `docs/evidence/lab06_index_invalid.png` |
| `http://127.0.0.1:5000/?preset=EE07&rd=4` | `docs/evidence/lab06_index_no_root.png` |
| `http://127.0.0.1:5000/validation` | `docs/evidence/lab06_validation.png` |

เปิดดู screenshot ที่ได้เพื่อยืนยันว่าเห็น Q-point/กราฟ/สถานะจริง ไม่ใช่หน้า error; บันทึก URL และ HTTP status ที่ใช้จริง. ปิด Flask server เมื่อเก็บครบ

หาก browser tool ใช้งานไม่ได้จริง: ใช้ Flask test client/HTTP จริงบันทึก HTML response และ headers ลง `docs/evidence/` แทน พร้อมระบุใน docs ว่าไม่ได้ screenshot และเหตุผล; แต่ต้องมีกราฟจริงและตาราง computed ครบ

- [ ] **Step 4: เขียน `docs/validation-lab06.md` จากผลรันจริง**

ต้องมีครบตาม spec §11.6 โดยใช้ค่าที่รันจริง (ไม่คัดลอก Expected โดยไม่ตรวจ):

1. **Environment & วิธีรัน** — OS, Python, Flask, Jinja2, matplotlib, browser, test command + ผล `Ran N tests ... OK`, คำสั่ง `python app.py`, URL `http://127.0.0.1:5000` และ `/validation`, commit SHA ที่ตรวจ (ใช้ `git rev-parse HEAD` ก่อน commit เอกสารนี้)
2. **Coverage EE01–EE09** — ตาราง code/device/bias/input, observed IDQ/VGSQ/VDSQ/VG/VS/VD/status/region, reference, PASS/FAIL (ใช้ผลจาก `fet_presets.check_coverage()` และหน้าเว็บจริง; ต้องเป็น PASS 9/9)
3. **Equation Consistency** — ตาราง residual ทั้ง 9 เคส + ตัวอย่างแทนค่า 3 ตระกูล: JFET EE02, d-MOSFET EE06, e-MOSFET EE08 พร้อมสมการจาก engine/UI และ residual (mA, V)
4. **Graphical Q-point** — embed รูป `../outputs/lab06_ee02_*.png`, `lab06_ee06_*.png`, `lab06_ee09_*.png` ครบ 6 รูป; อธิบายจุดตัด transfer×bias และ load line และยืนยันพิกัด Q ตรงกับตัวเลขในตาราง
5. **Sensitivity** — ตาราง EE02 (RS ±20%), EE07 (VG ±1 V), EE08 (VT ±10%) แสดง label, ค่าใหม่, status, IDQ/VGSQ/VDSQ, ΔIDQ, ทิศทาง, query link/ค่ายืนยัน และระบุทิศทางที่สอดคล้องเหตุผล (เช่น RS เพิ่ม → IDQ ลด)
6. **Model Limits** — ตาราง LIM-1…LIM-5: การเปลี่ยน input, expected/observed status/region, ข้อความ warning/error, เหตุผลเชิงวิศวกรรม, PASS/FAIL 5/5; ระบุข้อจำกัดว่า JFET/dMOS divider cutoff เป็นไปไม่ได้เมื่อ VDD,R1,R2 > 0
7. **หลักฐานการใช้ Web UI** — embed screenshot `evidence/lab06_*.png` อย่างน้อย index EE02, ohmic warning, invalid, no root และ validation; ระบุ URL/HTTP status จริง, กราฟเป็น data URI จากผล analyze, และ URL presets/sensitivity links ทำงานจริง
8. **สรุป PASS/FAIL & ข้อจำกัด** — Coverage 9/9, Consistency 9/9, Limits 5/5, regression 29 Lab5 + tests ใหม่ผ่าน, ระบุข้อจำกัด ideal DC saturation model (ไม่รวม channel-length modulation, temperature, P-channel, AC/SPICE; ohmic result เป็น warning ไม่ยืนยัน; INVALID/NO_PHYSICAL_ROOT ไม่มี Q)

- [ ] **Step 5: อัปเดต `README.md` โดยรักษาเนื้อหา Lab 5 ไว้ทั้งหมด**

- ปรับชื่อ/intro ให้ครอบคลุมทั้ง Lab 5 CLI และ Lab 06 Web Analyzer โดยไม่ลบคำสั่ง/ตัวอย่าง/output/CLI Options/Units/Evidence ของ Lab 5
- เพิ่มส่วน **Lab 06 — Interactive FET Bias & Q-Point Analysis**:
  - requirements: Python 3.10+, `python -m pip install -r requirements.txt` (Flask + matplotlib)
  - วิธีรัน: `python app.py` → `http://127.0.0.1:5000`, หน้า validation `http://127.0.0.1:5000/validation`
  - features: 3 ตระกูล FET, 9 เคส EE01–EE09, form/preset/override, statuses 5 แบบ, 2 กราฟจากผลจริง, สมการแทนค่า, root rejection, sensitivity
  - ตาราง presets EE01–EE09 + หน่วย V, mA, kΩ, K (mA/V²)
  - วิธีรัน tests: `python -m unittest discover -s tests -v` พร้อมผลจริง `Ran N tests ... OK` (Lab 5 29 + tests ใหม่)
  - validation evidence link ไป `docs/validation-lab06.md`, รูปกราฟ `outputs/lab06_*.png` และ screenshot `docs/evidence/lab06_*.png`
  - units/assumptions/limitations และ commit SHA ที่ตรวจ
- อัปเดต Project Structure ให้มีไฟล์/โฟลเดอร์ Lab 06 (`fet_engine.py`, `fet_presets.py`, `fet_plots.py`, `app.py`, `templates/`, `static/`, `tests/test_fet_*.py`, `scripts/export_lab06_graphs.py`, `docs/validation-lab06.md`, `docs/evidence/`) และ link spec/plan ใหม่
- ตรวจว่า `requirements.txt` มีทั้ง `Flask>=3.0,<4` และ `matplotlib>=3.5,<4`

- [ ] **Step 6: Final checks, commit และ push**

Run:
```powershell
python -m unittest discover -s tests -v
git diff --name-only 5982d3330c9e2af663794a016a4a525685456684 -- jfet_analyzer.py tests/test_jfet_analyzer.py docs/design.md docs/validation.md
git status --short
```
Expected: tests ผ่านทั้งหมด, protected files diff ว่าง, root `design.md` ยังเป็น untracked เดิมและไม่ถูก stage

Commit เฉพาะไฟล์ Lab 06 + docs/evidence (ห้าม `git add .` / ห้าม add root `design.md`):
```bash
git add scripts/export_lab06_graphs.py outputs/lab06_ee02_transfer.png outputs/lab06_ee02_loadline.png outputs/lab06_ee06_transfer.png outputs/lab06_ee06_loadline.png outputs/lab06_ee09_transfer.png outputs/lab06_ee09_loadline.png docs/evidence docs/validation-lab06.md README.md docs/superpowers/specs/2026-12-22-fet-bias-web-design.md docs/superpowers/plans/2026-12-22-fet-bias-web.md
git commit -m "lab06: add validation evidence and documentation"
git push origin main
```
Expected: push สำเร็จ; `git status -sb` แสดง branch ชี้ `origin/main` (เหลือเพียง `?? design.md`) และ `git log -1 --oneline` แสดง commit SHA สุดท้ายสำหรับรายงานผู้ใช้

- [ ] **Step 7: รายงานผู้ใช้**

สรุปเป็นภาษาไทย: repo URL, commit SHA สุดท้าย, วิธีรัน (`python -m pip install -r requirements.txt`, `python app.py`, URLs), วิธีรัน tests + ผลจริง, หลักฐาน (`docs/validation-lab06.md`, `docs/evidence/`, `outputs/lab06_*.png`), ยืนยัน Lab 5 ยังผ่าน 29 tests และไฟล์ต้องห้ามไม่ถูกแก้

---



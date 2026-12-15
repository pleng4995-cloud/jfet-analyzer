# JFET Self-Bias Analyzer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** สร้าง CLI Python ที่คำนวณ Q-point ของ N-channel JFET self-bias, ตรวจ region, และวาด transfer characteristic ด้วย matplotlib

**Architecture:** ไฟล์เดียว `jfet_analyzer.py` ประกอบด้วย pure functions (`validate_inputs`, `solve_qpoint`, `classify_region`, `transfer_curve`, `format_report`) และ side-effect functions (`plot_transfer`, `main`) ใช้ dataclass `JFETInputs`/`QPoint` เป็น interface ระหว่างส่วนต่าง ๆ

**Tech Stack:** Python 3.10, matplotlib 3.10.9, unittest (stdlib)

**Spec:** `docs/design.md`

## Global Constraints

- หน่วยภายใน: V, mA, kΩ — ตั้งชื่อตัวแปรลงท้าย `_v`, `_ma`, `_kohm`
- ใช้ `unittest` เท่านั้น (pytest ไม่ได้ติดตั้ง)
- ไฟล์หลัก: `jfet_analyzer.py`; tests: `tests/test_jfet_analyzer.py`
- Dependency เพิ่มเติม: matplotlib เท่านั้น (numpy เป็น transitive)
- ห้ามทำ AC analysis, P-channel, voltage-divider, ngspice, web UI
- ห้ามแตะหรือคัดลอก repo BJT เดิม
- `plot_transfer(..., show=False)` ต้องใช้ backend `Agg`
- `VP` ต้องเป็นลบ; ถ้าใส่ค่าบวกให้แปลงเป็นลบพร้อม `UserWarning`

## Review Focus

1. **Non-finite inputs** (`nan`, `inf`, `-inf`) — `validate_inputs` ต้อง raise `ValueError` ไม่ใช่ปล่อยให้คำนวณต่อ (test ใน Task 2)
2. **Headless matplotlib** — `plot_transfer(show=False)` ต้อง save PNG ได้โดยไม่ต้องมีจอ (test ใน Task 4)
3. **Unwritable plot path** — path ที่ directory ไม่มีอยู่ต้อง raise `OSError` ให้ `main` จับและรายงาน (test ใน Task 4)
4. **Extreme but valid values** — ค่าที่โต/เล็กมากแต่ยังถูกต้องต้องได้ Q-point ที่อยู่ในช่วงฟิสิกส์ (test ใน Task 3)
5. **Non-numeric CLI argument** — argparse ต้อง exit 2 ไม่มี traceback (test ใน Task 5)

---

### Task 1: Skeleton + Transfer Curve

**Files:**
- Create: `jfet_analyzer.py`
- Create: `tests/__init__.py` (empty)
- Test: `tests/test_jfet_analyzer.py`

**Interfaces:**
- Produces:
  - `@dataclass JFETInputs`: `vdd_v: float`, `rd_kohm: float`, `rs_kohm: float`, `idss_ma: float`, `vp_v: float`
  - `@dataclass QPoint`: `vgsq_v: float`, `idq_ma: float`, `vdsq_v: float`, `region: str`, `roots_ma: list[float]`, `selected_root_ma: float`
  - `transfer_curve(vp_v: float, idss_ma: float, n: int = 201) -> tuple[list[float], list[float]]`

- [ ] **Step 1: Write the failing tests**

```python
import unittest

from jfet_analyzer import transfer_curve


class TestTransferCurve(unittest.TestCase):
    def test_endpoints(self):
        vgs, ids = transfer_curve(vp_v=-4.0, idss_ma=8.0, n=201)
        self.assertEqual(len(vgs), 201)
        self.assertEqual(len(ids), 201)
        self.assertAlmostEqual(vgs[0], -4.0)
        self.assertAlmostEqual(vgs[-1], 0.0)
        self.assertAlmostEqual(ids[0], 0.0)
        self.assertAlmostEqual(ids[-1], 8.0)

    def test_midpoint(self):
        vgs, ids = transfer_curve(vp_v=-4.0, idss_ma=8.0, n=5)
        self.assertAlmostEqual(vgs[2], -2.0)
        self.assertAlmostEqual(ids[2], 2.0)

    def test_monotonic_increasing(self):
        _, ids = transfer_curve(vp_v=-4.0, idss_ma=8.0, n=101)
        for left, right in zip(ids, ids[1:]):
            self.assertLessEqual(left, right)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m unittest tests.test_jfet_analyzer.TestTransferCurve -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'jfet_analyzer'`

- [ ] **Step 3: Implement skeleton and `transfer_curve`**

สร้าง `jfet_analyzer.py` พร้อม imports (`math`, `dataclasses`), dataclasses ตาม Interfaces, และ:

```python
def transfer_curve(vp_v: float, idss_ma: float, n: int = 201) -> tuple[list[float], list[float]]:
    # VGS จาก VP ถึง 0 จำนวน n จุด; ID = IDSS * (1 - VGS/VP)^2
```

สร้าง `tests/__init__.py` เป็นไฟล์ว่าง

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m unittest tests.test_jfet_analyzer.TestTransferCurve -v`
Expected: PASS (3 tests)

- [ ] **Step 5: Commit**

```bash
git add jfet_analyzer.py tests/__init__.py tests/test_jfet_analyzer.py
git commit -m "feat: add JFET transfer curve"
```

---

### Task 2: Input Validation

**Files:**
- Modify: `jfet_analyzer.py`
- Test: `tests/test_jfet_analyzer.py`

**Interfaces:**
- Consumes: `JFETInputs`
- Produces: `validate_inputs(vdd_v: float, rd_kohm: float, rs_kohm: float, idss_ma: float, vp_v: float) -> JFETInputs`

- [ ] **Step 1: Write the failing tests**

```python
import math
import unittest

from jfet_analyzer import JFETInputs, validate_inputs


class TestValidateInputs(unittest.TestCase):
    def test_valid_inputs_are_normalized(self):
        inputs = validate_inputs(vdd_v=20, rd_kohm=2, rs_kohm=1, idss_ma=8, vp_v=-4)
        self.assertIsInstance(inputs, JFETInputs)
        self.assertEqual(inputs.vdd_v, 20.0)
        self.assertEqual(inputs.rd_kohm, 2.0)
        self.assertEqual(inputs.rs_kohm, 1.0)
        self.assertEqual(inputs.idss_ma, 8.0)
        self.assertEqual(inputs.vp_v, -4.0)

    def test_idss_must_be_positive(self):
        with self.assertRaises(ValueError):
            validate_inputs(vdd_v=20, rd_kohm=2, rs_kohm=1, idss_ma=0, vp_v=-4)

    def test_rs_must_be_positive(self):
        with self.assertRaises(ValueError):
            validate_inputs(vdd_v=20, rd_kohm=2, rs_kohm=0, idss_ma=8, vp_v=-4)

    def test_vdd_must_be_positive(self):
        with self.assertRaises(ValueError):
            validate_inputs(vdd_v=0, rd_kohm=2, rs_kohm=1, idss_ma=8, vp_v=-4)

    def test_rd_must_be_nonnegative(self):
        with self.assertRaises(ValueError):
            validate_inputs(vdd_v=20, rd_kohm=-1, rs_kohm=1, idss_ma=8, vp_v=-4)

    def test_vp_zero_is_rejected(self):
        with self.assertRaises(ValueError):
            validate_inputs(vdd_v=20, rd_kohm=2, rs_kohm=1, idss_ma=8, vp_v=0)

    def test_positive_vp_is_normalized_with_warning(self):
        with self.assertWarns(UserWarning):
            inputs = validate_inputs(vdd_v=20, rd_kohm=2, rs_kohm=1, idss_ma=8, vp_v=4)
        self.assertEqual(inputs.vp_v, -4.0)

    def test_non_finite_values_are_rejected(self):
        for bad in (math.nan, math.inf, -math.inf):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    validate_inputs(vdd_v=bad, rd_kohm=2, rs_kohm=1, idss_ma=8, vp_v=-4)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m unittest tests.test_jfet_analyzer.TestValidateInputs -v`
Expected: FAIL with `ImportError: cannot import name 'validate_inputs'`

- [ ] **Step 3: Implement `validate_inputs`**

ตรวจ `math.isfinite` ทุกค่า; เงื่อนไข: `vdd_v > 0`, `rd_kohm >= 0`, `rs_kohm > 0`, `idss_ma > 0`, `vp_v != 0`; ถ้า `vp_v > 0` ให้ `warnings.warn("VP must be negative; using -VP", UserWarning)` แล้วคืน `JFETInputs` ที่ normalize เป็น float

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m unittest tests.test_jfet_analyzer.TestValidateInputs -v`
Expected: PASS (8 tests)

- [ ] **Step 5: Commit**

```bash
git add jfet_analyzer.py tests/test_jfet_analyzer.py
git commit -m "feat: validate JFET inputs"
```

---

### Task 3: Self-Bias Q-Point + Region

**Files:**
- Modify: `jfet_analyzer.py`
- Test: `tests/test_jfet_analyzer.py`

**Interfaces:**
- Consumes: `JFETInputs`
- Produces:
  - `solve_qpoint(inputs: JFETInputs) -> QPoint`
  - `classify_region(vds_v: float, vgs_v: float, vp_v: float) -> str`

- [ ] **Step 1: Write the failing tests**

```python
import unittest

from jfet_analyzer import classify_region, solve_qpoint, validate_inputs


class TestClassifyRegion(unittest.TestCase):
    def test_saturation(self):
        self.assertEqual(classify_region(vds_v=14, vgs_v=-2, vp_v=-4), "Saturation (Pinch-off)")

    def test_ohmic(self):
        self.assertEqual(classify_region(vds_v=1, vgs_v=-2, vp_v=-4), "Ohmic")

    def test_invalid_vds(self):
        self.assertEqual(classify_region(vds_v=-1, vgs_v=-2, vp_v=-4), "Invalid (VDS < 0)")

    def test_cutoff(self):
        self.assertEqual(classify_region(vds_v=10, vgs_v=-4, vp_v=-4), "Cut-off")


class TestSolveQPoint(unittest.TestCase):
    def _inputs(self, **overrides):
        values = dict(vdd_v=20, rd_kohm=2, rs_kohm=1, idss_ma=8, vp_v=-4)
        values.update(overrides)
        return validate_inputs(**values)

    def test_hand_example(self):
        qpoint = solve_qpoint(self._inputs())
        self.assertAlmostEqual(qpoint.vgsq_v, -2.0)
        self.assertAlmostEqual(qpoint.idq_ma, 2.0)
        self.assertAlmostEqual(qpoint.vdsq_v, 14.0)
        self.assertEqual(qpoint.region, "Saturation (Pinch-off)")

    def test_spurious_root_is_rejected(self):
        qpoint = solve_qpoint(self._inputs())
        self.assertEqual(len(qpoint.roots_ma), 2)
        self.assertAlmostEqual(qpoint.selected_root_ma, 2.0)
        self.assertTrue(any(abs(root - 8.0) < 1e-6 for root in qpoint.roots_ma))

    def test_ohmic_region(self):
        qpoint = solve_qpoint(self._inputs(vdd_v=7))
        self.assertAlmostEqual(qpoint.vdsq_v, 1.0)
        self.assertEqual(qpoint.region, "Ohmic")

    def test_invalid_vds(self):
        qpoint = solve_qpoint(self._inputs(vdd_v=5))
        self.assertAlmostEqual(qpoint.vdsq_v, -1.0)
        self.assertEqual(qpoint.region, "Invalid (VDS < 0)")

    def test_boundary_is_saturation(self):
        qpoint = solve_qpoint(self._inputs(vdd_v=8))
        self.assertAlmostEqual(qpoint.vdsq_v, 2.0)
        self.assertEqual(qpoint.region, "Saturation (Pinch-off)")

    def test_extreme_but_valid_values(self):
        qpoint = solve_qpoint(
            validate_inputs(vdd_v=20, rd_kohm=0, rs_kohm=100, idss_ma=0.1, vp_v=-10)
        )
        self.assertGreater(qpoint.idq_ma, 0)
        self.assertLess(qpoint.idq_ma, 0.1)
        self.assertLessEqual(qpoint.vgsq_v, 0)
        self.assertGreaterEqual(qpoint.vgsq_v, -10)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m unittest tests.test_jfet_analyzer.TestClassifyRegion tests.test_jfet_analyzer.TestSolveQPoint -v`
Expected: FAIL with `ImportError: cannot import name 'classify_region'`

- [ ] **Step 3: Implement `classify_region` and `solve_qpoint`**

`solve_qpoint` ใช้สมการจาก `docs/design.md` §7:

```text
a = RS / VP
A = IDSS * a^2
B = 2 * IDSS * a - 1
C = IDSS
D = B^2 - 4*A*C
roots = [(-B - sqrt(D))/(2*A), (-B + sqrt(D))/(2*A)]
```

กรองรากด้วย `ID > 0`, `VGS = -ID*RS`, `VP <= VGS <= 0`, `ID <= IDSS`; ถ้าไม่มีรากที่ผ่านให้ raise `ValueError("No physical Q-point under saturation model")`; เลือกรากที่ผ่าน (ต้องมีตัวเดียว) เป็น `selected_root_ma`; คำนวณ `VDS = VDD - ID*(RD + RS)`; เรียก `classify_region`

`classify_region` ตามลำดับ: `VDS < 0` → `"Invalid (VDS < 0)"`; `VGS <= VP` → `"Cut-off"`; `VDS >= VGS - VP` → `"Saturation (Pinch-off)"`; else → `"Ohmic"`

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m unittest tests.test_jfet_analyzer.TestClassifyRegion tests.test_jfet_analyzer.TestSolveQPoint -v`
Expected: PASS (10 tests)

- [ ] **Step 5: Commit**

```bash
git add jfet_analyzer.py tests/test_jfet_analyzer.py
git commit -m "feat: solve self-bias Q-point and classify region"
```

---

### Task 4: Transfer Characteristic Plot

**Files:**
- Modify: `jfet_analyzer.py`
- Test: `tests/test_jfet_analyzer.py`

**Interfaces:**
- Consumes: `QPoint`, `transfer_curve`
- Produces: `plot_transfer(vgs: list[float], id_curve: list[float], qpoint: QPoint, rs_kohm: float, path: str, show: bool = False) -> None`

- [ ] **Step 1: Write the failing tests**

```python
import os
import tempfile
import unittest

from jfet_analyzer import plot_transfer, solve_qpoint, transfer_curve, validate_inputs


class TestPlotTransfer(unittest.TestCase):
    def _qpoint(self):
        inputs = validate_inputs(vdd_v=20, rd_kohm=2, rs_kohm=1, idss_ma=8, vp_v=-4)
        return inputs, solve_qpoint(inputs)

    def test_plot_file_is_created(self):
        inputs, qpoint = self._qpoint()
        vgs, ids = transfer_curve(inputs.vp_v, inputs.idss_ma)
        path = os.path.join(tempfile.gettempdir(), "jfet_plot_test.png")
        if os.path.exists(path):
            os.remove(path)
        plot_transfer(vgs, ids, qpoint, inputs.rs_kohm, path=path, show=False)
        self.assertTrue(os.path.exists(path))
        self.assertGreater(os.path.getsize(path), 0)

    def test_unwritable_path_raises_oserror(self):
        inputs, qpoint = self._qpoint()
        vgs, ids = transfer_curve(inputs.vp_v, inputs.idss_ma)
        path = os.path.join(tempfile.gettempdir(), "no_such_dir_jfet_test", "plot.png")
        with self.assertRaises(OSError):
            plot_transfer(vgs, ids, qpoint, inputs.rs_kohm, path=path, show=False)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m unittest tests.test_jfet_analyzer.TestPlotTransfer -v`
Expected: FAIL with `ImportError: cannot import name 'plot_transfer'`

- [ ] **Step 3: Implement `plot_transfer`**

- ถ้า `show=False` ให้ `matplotlib.use("Agg")` ก่อน import `pyplot`
- วาด transfer curve, bias line `ID = -VGS/RS`, จุด Q พร้อม annotation
- ตั้ง label `VGS (V)`, `ID (mA)`, title, grid, legend
- `fig.savefig(path)`; ถ้า `show=True` ให้ `plt.show()`
- ไม่กลืน `OSError` จาก `savefig` (ให้ propagate)

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m unittest tests.test_jfet_analyzer.TestPlotTransfer -v`
Expected: PASS (2 tests)

- [ ] **Step 5: Commit**

```bash
git add jfet_analyzer.py tests/test_jfet_analyzer.py
git commit -m "feat: plot JFET transfer characteristic"
```

---

### Task 5: Report + CLI

**Files:**
- Modify: `jfet_analyzer.py`
- Test: `tests/test_jfet_analyzer.py`

**Interfaces:**
- Consumes: `JFETInputs`, `QPoint`, `validate_inputs`, `solve_qpoint`, `transfer_curve`, `plot_transfer`
- Produces:
  - `format_report(inputs: JFETInputs, qpoint: QPoint) -> str`
  - `main(argv: list[str] | None = None) -> int`

- [ ] **Step 1: Write the failing tests**

```python
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from jfet_analyzer import format_report, solve_qpoint, validate_inputs


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class TestFormatReport(unittest.TestCase):
    def test_report_contains_values_and_units(self):
        inputs = validate_inputs(vdd_v=20, rd_kohm=2, rs_kohm=1, idss_ma=8, vp_v=-4)
        report = format_report(inputs, solve_qpoint(inputs))
        for text in ("VGSQ", "IDQ", "VDSQ", "Saturation", "V", "mA"):
            self.assertIn(text, report)

    def test_ohmic_report_warns_about_model(self):
        inputs = validate_inputs(vdd_v=7, rd_kohm=2, rs_kohm=1, idss_ma=8, vp_v=-4)
        report = format_report(inputs, solve_qpoint(inputs))
        self.assertIn("Ohmic", report)
        self.assertIn("saturation model", report.lower())


class TestCLI(unittest.TestCase):
    def test_cli_smoke(self):
        plot_path = os.path.join(tempfile.gettempdir(), "jfet_cli_test.png")
        result = subprocess.run(
            [
                sys.executable,
                "jfet_analyzer.py",
                "--vdd", "20",
                "--rd", "2",
                "--rs", "1",
                "--idss", "8",
                "--vp", "-4",
                "--plot", plot_path,
            ],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("VGSQ", result.stdout)
        self.assertIn("IDQ", result.stdout)
        self.assertIn("VDSQ", result.stdout)
        self.assertTrue(os.path.exists(plot_path))

    def test_non_numeric_argument_exits_2(self):
        result = subprocess.run(
            [
                sys.executable,
                "jfet_analyzer.py",
                "--vdd", "abc",
                "--rd", "2",
                "--rs", "1",
                "--idss", "8",
                "--vp", "-4",
            ],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 2)
        self.assertNotIn("Traceback", result.stderr)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m unittest tests.test_jfet_analyzer.TestFormatReport tests.test_jfet_analyzer.TestCLI -v`
Expected: FAIL with `ImportError: cannot import name 'format_report'`

- [ ] **Step 3: Implement `format_report` and `main`**

- `format_report` พิมพ์ input, quadratic coefficients, roots, selected/rejected root, Q-point, region, และ check `VDS >= VGS - VP`; ถ้า region เป็น `Ohmic` ให้เพิ่ม warning ว่า `saturation model not valid`
- `main` ใช้ `argparse` รับ `--vdd --rd --rs --idss --vp` (required, type=float), `--plot` default `transfer_curve.png`, `--show` flag
- เรียก `validate_inputs` → `solve_qpoint` → `format_report` → `plot_transfer`; print report และ path
- จับ `ValueError`/`OSError` แล้ว print `Error: ...` ไป stderr, return `1`
- `if __name__ == "__main__": raise SystemExit(main())`

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m unittest tests.test_jfet_analyzer.TestFormatReport tests.test_jfet_analyzer.TestCLI -v`
Expected: PASS (4 tests)

- [ ] **Step 5: Commit**

```bash
git add jfet_analyzer.py tests/test_jfet_analyzer.py
git commit -m "feat: add report and CLI"
```

---

### Task 6: End-to-End Verification

**Files:**
- No source changes expected

- [ ] **Step 1: Run the full test suite**

Run: `python -m unittest discover -s tests -v`
Expected: PASS ทุก test (27 tests)

- [ ] **Step 2: Run the hand-computed example**

Run: `python jfet_analyzer.py --vdd 20 --rd 2 --rs 1 --idss 8 --vp -4 --plot transfer_curve.png`
Expected: exit 0; output มี `VGSQ = -2.0000 V`, `IDQ = 2.0000 mA`, `VDSQ = 14.0000 V`, `Saturation (Pinch-off)`; ไฟล์ `transfer_curve.png` ถูกสร้าง

- [ ] **Step 3: Verify the plot by eye**

เปิด `transfer_curve.png` และตรวจ:
- transfer curve ผ่าน `(VP, 0)` และ `(0, IDSS)`
- bias line ผ่าน origin และตัด curve ที่ `(-2 V, 2 mA)`
- แกนมีหน่วย V และ mA

- [ ] **Step 4: Run the ohmic case**

Run: `python jfet_analyzer.py --vdd 7 --rd 2 --rs 1 --idss 8 --vp -4 --plot ohmic_check.png`
Expected: output มี `Ohmic` และ `saturation model not valid`

- [ ] **Step 5: Commit**

```bash
git add -A
git commit -m "chore: verify JFET analyzer end-to-end"
```

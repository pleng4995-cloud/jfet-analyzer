import math
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from jfet_analyzer import (
    JFETInputs,
    classify_region,
    format_report,
    plot_transfer,
    solve_qpoint,
    transfer_curve,
    validate_inputs,
)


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

    def test_small_rs_uses_stable_root(self):
        for rs in (1e-6, 1e-7):
            with self.subTest(rs=rs):
                qpoint = solve_qpoint(
                    validate_inputs(
                        vdd_v=20,
                        rd_kohm=0,
                        rs_kohm=rs,
                        idss_ma=8,
                        vp_v=-4,
                    )
                )
                self.assertAlmostEqual(qpoint.idq_ma, 8.0, delta=1e-4)
                self.assertAlmostEqual(qpoint.vgsq_v, 0.0, delta=1e-4)

    def test_underflow_does_not_raise_zero_division(self):
        qpoint = solve_qpoint(
            validate_inputs(
                vdd_v=20,
                rd_kohm=0,
                rs_kohm=1e-300,
                idss_ma=8,
                vp_v=-4,
            )
        )
        self.assertAlmostEqual(qpoint.idq_ma, 8.0, delta=1e-3)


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

import math
import unittest

from jfet_analyzer import JFETInputs, transfer_curve, validate_inputs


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

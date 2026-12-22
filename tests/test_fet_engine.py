import math
import unittest
from dataclasses import replace

from fet_engine import (
    CircuitInput,
    STATUS_INVALID,
    bias_constants,
    device_law_ma,
    effective_rs_kohm,
    invalid_result,
    quadratic_coefficients,
    solve_quadratic,
    validate_inputs,
)


def ee02():
    return CircuitInput(
        device="jfet",
        bias="self",
        vdd_v=15,
        rd_kohm=2,
        rs_kohm=1,
        rg_kohm=1000,
        idss_ma=8,
        vp_v=-4,
    )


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
        fe = CircuitInput(
            device="emos", bias="feedback", vdd_v=12, rd_kohm=2, vt_v=2, k_ma_per_v2=1
        )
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
            (
                CircuitInput(
                    device="emos",
                    bias="fixed",
                    vdd_v=15,
                    rd_kohm=2,
                    rs_kohm=0,
                    vg_v=4,
                    vt_v=0,
                    k_ma_per_v2=1,
                ),
                "VT",
            ),
            (
                CircuitInput(
                    device="emos",
                    bias="fixed",
                    vdd_v=15,
                    rd_kohm=2,
                    rs_kohm=0,
                    vg_v=4,
                    vt_v=2,
                    k_ma_per_v2=0,
                ),
                "K",
            ),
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


if __name__ == "__main__":
    unittest.main()

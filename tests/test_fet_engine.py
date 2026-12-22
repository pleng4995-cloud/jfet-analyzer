import math
import unittest
from dataclasses import replace
from urllib.parse import parse_qs

from fet_engine import (
    CircuitInput,
    FIELD_ATTRS,
    STATUS_INVALID,
    analyze,
    bias_constants,
    device_law_ma,
    effective_rs_kohm,
    invalid_result,
    quadratic_coefficients,
    sensitivity_study,
    solve_quadratic,
    to_query,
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
            (
                CircuitInput(
                    device="jfet",
                    bias="fixed",
                    vdd_v=15,
                    rd_kohm=2,
                    rs_kohm=0,
                    vg_v=-2,
                    idss_ma=8,
                    vp_v=-4,
                ),
                (2.0, -2.0, 11.0, -2.0, 0.0, 11.0),
            ),
            (
                CircuitInput(
                    device="jfet",
                    bias="divider",
                    vdd_v=15,
                    rd_kohm=1,
                    rs_kohm=1,
                    r1_kohm=400,
                    r2_kohm=100,
                    idss_ma=8,
                    vp_v=-4,
                ),
                (4.127017, -1.127017, 6.745967, 3.0, 4.127017, 10.872983),
            ),
            (
                CircuitInput(
                    device="dmos",
                    bias="fixed",
                    vdd_v=15,
                    rd_kohm=0.5,
                    rs_kohm=0,
                    vg_v=1,
                    idss_ma=8,
                    vp_v=-4,
                ),
                (12.5, 1.0, 8.75, 1.0, 0.0, 8.75),
            ),
            (
                CircuitInput(
                    device="dmos",
                    bias="divider",
                    vdd_v=15,
                    rd_kohm=0.5,
                    rs_kohm=0.2,
                    r1_kohm=400,
                    r2_kohm=100,
                    idss_ma=8,
                    vp_v=-4,
                ),
                (11.266028, 0.746794, 7.113780, 3.0, 2.253206, 9.366986),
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
                    k_ma_per_v2=1,
                ),
                (4.0, 4.0, 7.0, 4.0, 0.0, 7.0),
            ),
            (
                CircuitInput(
                    device="emos",
                    bias="divider",
                    vdd_v=15,
                    rd_kohm=2,
                    rs_kohm=0.5,
                    r1_kohm=200,
                    r2_kohm=100,
                    vt_v=2,
                    k_ma_per_v2=0.5,
                ),
                (2.0, 4.0, 10.0, 5.0, 1.0, 11.0),
            ),
            (
                CircuitInput(
                    device="emos",
                    bias="feedback",
                    vdd_v=12,
                    rd_kohm=2,
                    rs_kohm=0,
                    rg_kohm=1000,
                    vt_v=2,
                    k_ma_per_v2=1,
                ),
                (4.0, 4.0, 4.0, 4.0, 0.0, 4.0),
            ),
        ]
        for inp, exp in cases:
            with self.subTest(device=inp.device, bias=inp.bias):
                res = analyze(inp)
                self.assertEqual(res.status, "MODEL_VALID")
                self.assertEqual(res.region, "Saturation")
                for got, want in zip(
                    (
                        res.idq_ma,
                        res.vgsq_v,
                        res.vdsq_v,
                        res.vg_v,
                        res.vs_v,
                        res.vd_v,
                    ),
                    exp,
                ):
                    self.assertAlmostEqual(got, want, places=4)
                self.assertTrue(res.check_pass)

    def test_root_rejection_reasons_for_ee03_ee08_ee09(self):
        ee03 = CircuitInput(
            device="jfet",
            bias="divider",
            vdd_v=15,
            rd_kohm=1,
            rs_kohm=1,
            r1_kohm=400,
            r2_kohm=100,
            idss_ma=8,
            vp_v=-4,
        )
        res = analyze(ee03)
        self.assertAlmostEqual(res.idq_ma, 4.127017, places=4)
        ids = sorted(round(r.id_ma, 3) for r in res.roots)
        self.assertEqual(ids, [4.127, 11.873])
        self.assertTrue(any((not r.accepted) and "VGS" in r.reason for r in res.roots))

        ee08 = CircuitInput(
            device="emos",
            bias="divider",
            vdd_v=15,
            rd_kohm=2,
            rs_kohm=0.5,
            r1_kohm=200,
            r2_kohm=100,
            vt_v=2,
            k_ma_per_v2=0.5,
        )
        res8 = analyze(ee08)
        self.assertEqual(sorted(round(r.id_ma, 3) for r in res8.roots), [2.0, 18.0])
        rej8 = [r for r in res8.roots if not r.accepted][0]
        self.assertAlmostEqual(rej8.id_ma, 18.0)
        self.assertIn("VT", rej8.reason)

        ee09 = CircuitInput(
            device="emos",
            bias="feedback",
            vdd_v=12,
            rd_kohm=2,
            rs_kohm=0,
            vt_v=2,
            k_ma_per_v2=1,
        )
        res9 = analyze(ee09)
        self.assertEqual(sorted(round(r.id_ma, 2) for r in res9.roots), [4.0, 6.25])
        self.assertIn("VT", [r for r in res9.roots if not r.accepted][0].reason)

    def test_cutoff_cases(self):
        fixed_emos = CircuitInput(
            device="emos",
            bias="fixed",
            vdd_v=15,
            rd_kohm=2,
            rs_kohm=0,
            vg_v=1,
            vt_v=2,
            k_ma_per_v2=1,
        )
        for inp in [
            fixed_emos,
            CircuitInput(
                device="dmos",
                bias="fixed",
                vdd_v=15,
                rd_kohm=0.5,
                rs_kohm=0,
                vg_v=-5,
                idss_ma=8,
                vp_v=-4,
            ),
            CircuitInput(
                device="jfet",
                bias="fixed",
                vdd_v=15,
                rd_kohm=2,
                rs_kohm=0,
                vg_v=-5,
                idss_ma=8,
                vp_v=-4,
            ),
            CircuitInput(
                device="emos",
                bias="divider",
                vdd_v=15,
                rd_kohm=2,
                rs_kohm=0.5,
                r1_kohm=400,
                r2_kohm=10,
                vt_v=2,
                k_ma_per_v2=0.5,
            ),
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
        res = analyze(
            CircuitInput(
                device="jfet",
                bias="fixed",
                vdd_v=15,
                rd_kohm=2,
                rs_kohm=0,
                vg_v=1,
                idss_ma=8,
                vp_v=-4,
            )
        )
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

        ohmic_emos = analyze(
            CircuitInput(
                device="emos",
                bias="fixed",
                vdd_v=15,
                rd_kohm=3.5,
                rs_kohm=0,
                vg_v=4,
                vt_v=2,
                k_ma_per_v2=1,
            )
        )
        self.assertEqual(ohmic_emos.status, "WARNING_OHMIC")
        self.assertAlmostEqual(ohmic_emos.vdsq_v, 1.0, places=6)
        self.assertFalse(ohmic_emos.check_pass)

    def test_boundary_vds_equals_vgs_minus_vth_is_saturation(self):
        res = analyze(
            CircuitInput(
                device="emos",
                bias="fixed",
                vdd_v=15,
                rd_kohm=3.25,
                rs_kohm=0,
                vg_v=4,
                vt_v=2,
                k_ma_per_v2=1,
            )
        )
        self.assertEqual(res.status, "MODEL_VALID")
        self.assertAlmostEqual(res.vdsq_v, 2.0, places=6)
        self.assertTrue(res.check_pass)

    def test_no_physical_root_when_vds_negative(self):
        res = analyze(
            CircuitInput(
                device="emos",
                bias="fixed",
                vdd_v=15,
                rd_kohm=4,
                rs_kohm=0,
                vg_v=4,
                vt_v=2,
                k_ma_per_v2=1,
            )
        )
        self.assertEqual(res.status, "NO_PHYSICAL_ROOT")
        self.assertEqual(res.region, "No physical root")
        self.assertIsNone(res.idq_ma)
        self.assertTrue(res.plot_ready)
        self.assertTrue(any((not r.accepted) and "VDS" in r.reason for r in res.roots))

    def test_divider_rs_zero_allowed_and_self_rs_zero_invalid(self):
        res = analyze(
            CircuitInput(
                device="emos",
                bias="divider",
                vdd_v=15,
                rd_kohm=2,
                rs_kohm=0,
                r1_kohm=200,
                r2_kohm=100,
                vt_v=2,
                k_ma_per_v2=0.5,
            )
        )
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
        eq_fb = "\n".join(
            "\n".join(s.lines)
            for s in analyze(
                CircuitInput(
                    device="emos",
                    bias="feedback",
                    vdd_v=12,
                    rd_kohm=2,
                    rs_kohm=0,
                    vt_v=2,
                    k_ma_per_v2=1,
                )
            ).equations
        )
        self.assertIn("VG = VD", eq_fb)
        eq_cut = "\n".join(
            "\n".join(s.lines)
            for s in analyze(
                CircuitInput(
                    device="emos",
                    bias="fixed",
                    vdd_v=15,
                    rd_kohm=2,
                    rs_kohm=0,
                    vg_v=1,
                    vt_v=2,
                    k_ma_per_v2=1,
                )
            ).equations
        )
        self.assertIn("Cutoff", eq_cut)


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
        fb = parse_qs(
            to_query(
                CircuitInput(
                    device="emos",
                    bias="feedback",
                    vdd_v=12,
                    rd_kohm=2,
                    vt_v=2,
                    k_ma_per_v2=1,
                )
            )
        )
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
        base = analyze(
            CircuitInput(
                device="emos",
                bias="fixed",
                vdd_v=15,
                rd_kohm=2,
                rs_kohm=0,
                vg_v=4,
                vt_v=2,
                k_ma_per_v2=1,
            )
        )
        rows = sensitivity_study(base)
        vg_rows = {r.label: r for r in rows if r.param_key == "vg"}
        self.assertEqual(set(vg_rows), {"VG -1 V", "VG +1 V"})
        self.assertAlmostEqual(vg_rows["VG -1 V"].idq_ma, 1.0, places=6)
        self.assertEqual(vg_rows["VG +1 V"].status, "NO_PHYSICAL_ROOT")
        self.assertIsNone(vg_rows["VG +1 V"].idq_ma)

    def test_sensitivity_ee08_vt_and_k_directions(self):
        base = analyze(
            CircuitInput(
                device="emos",
                bias="divider",
                vdd_v=15,
                rd_kohm=2,
                rs_kohm=0.5,
                r1_kohm=200,
                r2_kohm=100,
                vt_v=2,
                k_ma_per_v2=0.5,
            )
        )
        rows = sensitivity_study(base)
        by_label = {r.label: r for r in rows}
        self.assertLess(by_label["VT +10%"].idq_ma, base.idq_ma)
        self.assertGreater(by_label["K +10%"].idq_ma, base.idq_ma)
        self.assertTrue({"R2 -10%", "R2 +10%", "RS -20%", "RS +20%"} <= set(by_label))

    def test_sensitivity_empty_for_invalid_or_no_root(self):
        self.assertEqual(
            sensitivity_study(analyze(CircuitInput(device="emos", bias="self"))), []
        )
        no_root = analyze(
            CircuitInput(
                device="emos",
                bias="fixed",
                vdd_v=15,
                rd_kohm=4,
                rs_kohm=0,
                vg_v=4,
                vt_v=2,
                k_ma_per_v2=1,
            )
        )
        self.assertEqual(sensitivity_study(no_root), [])


if __name__ == "__main__":
    unittest.main()

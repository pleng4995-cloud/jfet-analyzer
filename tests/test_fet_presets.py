import unittest

import fet_presets as fp
from fet_engine import analyze


class TestPresets(unittest.TestCase):
    def test_nine_presets_and_combo_map(self):
        self.assertEqual(fp.PRESET_CODES, [f"EE0{i}" for i in range(1, 10)])
        combos = {(p.device, p.bias) for p in fp.PRESETS.values()}
        expected = {
            ("jfet", "fixed"),
            ("jfet", "self"),
            ("jfet", "divider"),
            ("dmos", "fixed"),
            ("dmos", "self"),
            ("dmos", "divider"),
            ("emos", "fixed"),
            ("emos", "divider"),
            ("emos", "feedback"),
        }
        self.assertEqual(combos, expected)
        self.assertEqual(set(fp.COMBO_PRESET_CODES), expected)
        for code, preset in fp.PRESETS.items():
            self.assertEqual(fp.COMBO_PRESET_CODES[(preset.device, preset.bias)], code)
        self.assertEqual(
            fp.DEVICE_DEFAULT_PRESET, {"jfet": "EE02", "dmos": "EE05", "emos": "EE07"}
        )

    def test_preset_parameters_match_spec(self):
        p = fp.PRESETS
        self.assertEqual(
            (
                p["EE01"].inputs.vdd_v,
                p["EE01"].inputs.rd_kohm,
                p["EE01"].inputs.rs_kohm,
                p["EE01"].inputs.vg_v,
                p["EE01"].inputs.idss_ma,
                p["EE01"].inputs.vp_v,
            ),
            (15, 2, 0, -2, 8, -4),
        )
        self.assertEqual(
            (
                p["EE03"].inputs.rd_kohm,
                p["EE03"].inputs.rs_kohm,
                p["EE03"].inputs.r1_kohm,
                p["EE03"].inputs.r2_kohm,
            ),
            (1, 1, 400, 100),
        )
        self.assertEqual(
            (p["EE06"].inputs.rd_kohm, p["EE06"].inputs.rs_kohm), (0.5, 0.2)
        )
        self.assertEqual(
            (p["EE08"].inputs.r1_kohm, p["EE08"].inputs.r2_kohm), (200, 100)
        )
        self.assertEqual(
            (
                p["EE09"].inputs.vdd_v,
                p["EE09"].inputs.rd_kohm,
                p["EE09"].inputs.vt_v,
                p["EE09"].inputs.k_ma_per_v2,
            ),
            (12, 2, 2, 1),
        )

    def test_reference_values_match_analyze(self):
        for code, preset in fp.PRESETS.items():
            with self.subTest(code=code):
                res = analyze(preset.inputs)
                ref = preset.reference
                self.assertEqual(res.status, ref.status)
                self.assertEqual(res.region, ref.region)
                for got, want in (
                    (res.idq_ma, ref.idq_ma),
                    (res.vgsq_v, ref.vgsq_v),
                    (res.vdsq_v, ref.vdsq_v),
                    (res.vg_v, ref.vg_v),
                    (res.vs_v, ref.vs_v),
                    (res.vd_v, ref.vd_v),
                ):
                    self.assertAlmostEqual(got, want, places=4)

    def test_check_coverage_all_pass(self):
        checks = fp.check_coverage()
        self.assertEqual(len(checks), 9)
        self.assertTrue(
            all(c.passed for c in checks),
            [c.mismatches for c in checks if not c.passed],
        )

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
        self.assertEqual(
            [d.code for d in fp.MODEL_LIMIT_DEMOS],
            ["LIM-1", "LIM-2", "LIM-3", "LIM-4", "LIM-5"],
        )
        checks = fp.check_model_limits()
        self.assertEqual(len(checks), 5)
        by_code = {c.demo.code: c for c in checks}
        self.assertEqual(by_code["LIM-1"].result.status, "CUTOFF")
        self.assertEqual(by_code["LIM-2"].result.status, "WARNING_OHMIC")
        self.assertEqual(by_code["LIM-3"].result.status, "INVALID")
        self.assertEqual(by_code["LIM-4"].result.status, "CUTOFF")
        self.assertEqual(by_code["LIM-5"].result.status, "NO_PHYSICAL_ROOT")
        self.assertTrue(all(c.passed for c in checks))


if __name__ == "__main__":
    unittest.main()

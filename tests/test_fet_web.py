import unittest
from dataclasses import replace
from urllib.parse import parse_qsl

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
                for value in (
                    res.idq_ma,
                    res.vgsq_v,
                    res.vdsq_v,
                    res.vg_v,
                    res.vs_v,
                    res.vd_v,
                ):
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
        _, html2 = self.get(
            "/?device=jfet&bias=divider&vdd=15&rd=1&rs=1&r1=400&r2=100&idss=8&vp=-4"
        )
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

    def test_schematic_follows_combo(self):
        cases = {
            "EE01": ("jfet", "JFET", {"vdd", "rd", "vg", "rg"}, {"rs", "r1", "r2"}),
            "EE02": ("jfet", "JFET", {"vdd", "rd", "rs", "rg"}, {"r1", "r2", "vg"}),
            "EE03": ("jfet", "JFET", {"vdd", "rd", "rs", "r1", "r2"}, {"rg", "vg"}),
            "EE06": ("mosfet", "d-MOSFET", {"vdd", "rd", "rs", "r1", "r2"}, {"rg", "vg"}),
            "EE07": ("mosfet", "e-MOSFET", {"vdd", "rd", "vg", "rg"}, {"rs", "r1", "r2"}),
            "EE09": ("mosfet", "e-MOSFET", {"vdd", "rd", "rg"}, {"rs", "r1", "r2", "vg"}),
        }
        for code, (symbol, label, present, absent) in cases.items():
            with self.subTest(code=code):
                _, html = self.get("/?preset=" + code)
                self.assertIn(f'data-device-symbol="{symbol}"', html)
                self.assertIn(label, html)
                self.assertIn("IG ≈ 0", html)
                for component in present:
                    self.assertIn(f'data-component="{component}"', html)
                for component in absent:
                    self.assertNotIn(f'data-component="{component}"', html)
        _, html_feedback = self.get("/?preset=EE09")
        self.assertIn('data-connection="drain-to-gate"', html_feedback)

    def test_loadline_caption_and_sensitivity_delta_vdsq(self):
        _, html = self.get("/?preset=EE02")
        self.assertIn("ΔVDSQ (V)", html)
        self.assertIn(
            "กราฟนี้ตรวจความสัมพันธ์ VDS–ID ไม่ใช่การนำ Shockley ไปตัดกับ load line บนแกนเดียวกัน",
            html,
        )
        state = resolve_request({"preset": "EE02"})
        row = next(
            r for r in eng.sensitivity_study(state.result) if r.label == "RS -20%"
        )
        self.assertIsNotNone(row.delta_vdsq_v)
        self.assertIn(eng.fmt_num(row.delta_vdsq_v), html)

    def test_css_served(self):
        resp = self.client.get("/static/style.css")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("text/css", resp.headers["Content-Type"].lower())
        resp.close()


class TestWebValidation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = app.test_client()

    def test_validation_page_content(self):
        resp = self.client.get("/validation")
        html = resp.get_data(as_text=True)
        resp.close()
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
        for status in (
            "MODEL_VALID",
            "WARNING_OHMIC",
            "CUTOFF",
            "INVALID",
            "NO_PHYSICAL_ROOT",
        ):
            self.assertIn(status, html)
        self.assertGreaterEqual(html.count("data:image/png;base64,"), 6)
        self.assertIn("RS -20%", html)
        self.assertIn("VG -1 V", html)
        self.assertIn("VT +10%", html)
        self.assertIn("preset=EE02", html)
        self.assertIn("ΔVDSQ (V)", html)
        self.assertIn("Q อยู่บนจุดตัด", html)
        self.assertIn("Q อยู่บน load line", html)
        self.assertIn("Python", html)
        self.assertIn("Flask", html)
        self.assertIn("matplotlib", html)
        self.assertIn("Agg", html)

    def test_build_validation_context_counts(self):
        from app import build_validation_context

        ctx = build_validation_context()
        self.assertEqual(ctx["coverage_passed"], 9)
        self.assertEqual(ctx["consistency_passed"], 9)
        self.assertEqual(ctx["limits_passed"], 5)
        self.assertEqual(len(ctx["graph_cards"]), 3)
        self.assertEqual(len(ctx["sensitivity_sets"]), 3)
        self.assertEqual(
            [c["preset"].code for c in ctx["worked_examples"]],
            ["EE02", "EE06", "EE08"],
        )
        for card in ctx["graph_cards"]:
            self.assertTrue(card["transfer_uri"].startswith("data:image/png;base64,"))
            self.assertTrue(card["loadline_uri"].startswith("data:image/png;base64,"))


if __name__ == "__main__":
    unittest.main()

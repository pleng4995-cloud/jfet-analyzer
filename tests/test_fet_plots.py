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
        b = fet_plots.transfer_chart_png(
            analyze(replace(fp.PRESETS["EE02"].inputs, rs_kohm=2.0))
        )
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


if __name__ == "__main__":
    unittest.main()

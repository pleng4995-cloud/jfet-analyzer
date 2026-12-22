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

    def _inspect(self, draw_fn, res):
        fig, ax = plt.subplots()
        try:
            draw_fn(ax, res)
            texts = [t.get_text() for t in ax.texts]
            scatter_labels = [c.get_label() for c in ax.collections]
            scatters = [
                (c.get_label(), c.get_offsets().tolist()) for c in ax.collections
            ]
            legend = ax.get_legend()
            legend_labels = (
                [t.get_text() for t in legend.get_texts()] if legend else []
            )
            xlim = ax.get_xlim()
            return texts, scatter_labels, scatters, legend_labels, xlim
        finally:
            plt.close(fig)

    def test_jfet_curve_and_axis_stop_at_vgs_zero(self):
        res = analyze(fp.PRESETS["EE02"].inputs)
        fig, ax = plt.subplots()
        try:
            fet_plots._draw_transfer(ax, res)
            curve = next(
                line
                for line in ax.lines
                if line.get_label().startswith("Device:")
            )
            self.assertLessEqual(max(curve.get_xdata()), 0.0 + 1e-12)
            self.assertLessEqual(ax.get_xlim()[1], 0.0 + 1e-12)
            self.assertAlmostEqual(ax.get_xlim()[1], 0.0)
        finally:
            plt.close(fig)

    def test_nonvalid_chart_semantics(self):
        cutoff = analyze(replace(fp.PRESETS["EE07"].inputs, vg_v=1.0))
        texts, scatter_labels, scatters, _, _ = self._inspect(
            fet_plots._draw_transfer, cutoff
        )
        self.assertIn("Q (1.0000, 0.0000)", texts)
        self.assertIn("Q-point", scatter_labels)
        q_offsets = next(
            offsets for label, offsets in scatters if label == "Q-point"
        )
        self.assertAlmostEqual(q_offsets[0][0], 1.0, places=6)
        self.assertAlmostEqual(q_offsets[0][1], 0.0, places=6)

        texts, scatter_labels, scatters, _, _ = self._inspect(
            fet_plots._draw_loadline, cutoff
        )
        self.assertIn("Q (15.0000, 0.0000)", texts)
        self.assertIn("Q-point", scatter_labels)
        q_offsets = next(
            offsets for label, offsets in scatters if label == "Q-point"
        )
        self.assertAlmostEqual(q_offsets[0][0], 15.0, places=6)
        self.assertAlmostEqual(q_offsets[0][1], 0.0, places=6)

        ohmic = analyze(replace(fp.PRESETS["EE02"].inputs, vdd_v=6.0))
        for draw_fn in (fet_plots._draw_transfer, fet_plots._draw_loadline):
            with self.subTest(draw=draw_fn.__name__):
                texts, scatter_labels, _, _, _ = self._inspect(draw_fn, ohmic)
                self.assertIn(
                    "WARNING: Ohmic region - saturation model not valid", texts
                )
                self.assertIn("Q-point", scatter_labels)

        no_root = analyze(replace(fp.PRESETS["EE07"].inputs, rd_kohm=4.0))
        texts, scatter_labels, scatters, legend_labels, _ = self._inspect(
            fet_plots._draw_transfer, no_root
        )
        self.assertIn("No physical Q-point", texts)
        self.assertTrue(any(t.startswith("rejected ID=") for t in texts))
        self.assertIn("Rejected root", scatter_labels)
        self.assertNotIn("Q-point", scatter_labels)
        self.assertNotIn("Q-point", legend_labels)
        self.assertTrue(scatters)

        texts, scatter_labels, _, legend_labels, _ = self._inspect(
            fet_plots._draw_loadline, no_root
        )
        self.assertIn("No physical Q-point", texts)
        self.assertNotIn("Q-point", scatter_labels)
        self.assertNotIn("Q-point", legend_labels)


if __name__ == "__main__":
    unittest.main()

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

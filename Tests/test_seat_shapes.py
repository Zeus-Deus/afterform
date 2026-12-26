"""The seat shapes stay on their own side, fade out at the borders and never tear."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'Tools' / 'Tissue'))
import seat_shapes as shapes  # noqa: E402

HIP = np.array([10.0, 0.0, 84.0])


class SeatShapes(unittest.TestCase):
    def setUp(self):
        g = np.mgrid[-24:24.1:0.5, -16:12.1:0.5, 50:104.1:0.5]
        self.shape = g.shape[1:]
        self.p = g.reshape(3, -1).T
        self.s = shapes.seat(self.p, HIP, 1, -11, 1.5)

    def test_one_side_and_borders(self):
        for name, d in self.s.items():
            d = np.abs(d).reshape(len(self.p), -1).max(1)
            self.assertGreater(d.max(), 0.3, name)
            self.assertLess(d[self.p[:, 0] < (-4 if name == 'Seat' else -0.5)].max(), 1e-6, name)
            self.assertLess(d[self.p[:, 2] > 100].max(), 0.05, name)
            self.assertLess(d[self.p[:, 1] > 6].max(), 0.02 if name != 'Thigh' else 1.01, name)

    def test_sides_meet_without_a_fold(self):
        other = shapes.seat(self.p, HIP * [-1, 1, 1], -1, -11, 1.5)
        both = (self.s['Seat'] + other['Seat']).reshape(self.shape)
        self.assertLess(both.max(), 1.0 + 1e-9)
        # Opposite swings on the two sides must cross over gradually.
        apart = (self.s['Seat'] - other['Seat']).reshape(self.shape)
        self.assertLess(np.abs(np.diff(apart, axis=0)).max() / 0.5, 0.4)

    def test_never_folds_over(self):
        for name in ('Crease', 'Stretch'):
            d = self.s[name].reshape(*self.shape, 3)
            for axis in (1, 2):
                slope = np.diff(d[..., axis], axis=axis) / 0.5
                self.assertGreater(slope.min(), -1.0, name)

    def test_mirror(self):
        other = shapes.seat(self.p * [-1, 1, 1], HIP * [-1, 1, 1], -1, -11, 1.5)
        for name in self.s:
            np.testing.assert_allclose(other[name], self.s[name], atol=1e-9)


if __name__ == '__main__':
    unittest.main()

"""Offline tests for spd_pgs_regrid (no data downloads)."""
import unittest

import numpy as np

from pyspedas.particles.spd_part_products.spd_pgs_regrid import spd_pgs_regrid


class RegridTestCase(unittest.TestCase):
    def test_bin_widths(self):
        # 8 x 8 grid: phi bins are 45 deg wide, theta bins 22.5 deg
        data = {key: np.ones((1, 4)) for key in ('data', 'bins', 'phi', 'theta', 'energy', 'denergy')}
        data['dphi'] = np.full((1, 4), 90.0)
        data['dtheta'] = np.full((1, 4), 45.0)
        data['theta'] = np.array([[-45.0, -15.0, 15.0, 45.0]])

        out = spd_pgs_regrid(data, [8, 8])

        np.testing.assert_array_equal(out['dphi'], 45.0)
        np.testing.assert_array_equal(out['dtheta'], 22.5)


if __name__ == '__main__':
    unittest.main()

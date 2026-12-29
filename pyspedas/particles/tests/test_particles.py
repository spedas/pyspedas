import unittest
import logging
import numpy as np
import pyspedas
from pyspedas.projects.erg.satellite.erg.particle.erg_lepe_get_dist import erg_lepe_get_dist
from pyspedas.particles.spd_part_products.spd_pgs_make_theta_spec import spd_pgs_make_theta_spec
from pyspedas.particles.spd_part_products.spd_pgs_make_phi_spec import spd_pgs_make_phi_spec
from pyspedas.particles.spd_part_products.spd_pgs_make_e_spec import spd_pgs_make_e_spec
from pyspedas.particles.spd_part_products.spd_pgs_limit_range import spd_pgs_limit_range
from pyspedas.projects.erg.satellite.erg.particle.erg_pgs_limit_range import erg_pgs_limit_range

from pyspedas.projects.erg.config import set_attitude_source, set_satellite_source

set_attitude_source('jaxa')
set_satellite_source('jaxa')

class LimitRangeTests(unittest.TestCase):
    """Phi limits of the MMS and ERG versions of limit_range; no downloads needed"""

    def limited_phi(self, limit_range, limits, first_phi=0.0):
        # Eight bins, 45 degrees wide; by default, the first one (337.5 to 22.5) crosses phi = 0
        phi = np.arange(8)[np.newaxis, :] * 45.0 + first_phi
        dist = {'phi': phi, 'dphi': np.full(phi.shape, 45.0), 'bins': np.ones(phi.shape)}
        out = limit_range(dist, phi=limits)
        return out['phi'][out['bins'] == 1].tolist()

    def test_phi_limits(self):
        expected = [
            ([100, 200], [90.0, 135.0, 180.0]),
            ([0, 360], [0.0, 45.0, 90.0, 135.0, 180.0, 225.0, 270.0, 315.0]),
            # the bin at 0 also covers 337.5 to 360
            ([340, 360], [0.0]),
            # range wrapping through 0
            ([300, 60], [0.0, 45.0, 315.0]),
        ]
        for limit_range in (spd_pgs_limit_range, erg_pgs_limit_range):
            for limits, phi in expected:
                with self.subTest(routine=limit_range.__name__, limits=limits):
                    self.assertEqual(self.limited_phi(limit_range, limits), phi)
            with self.subTest(routine=limit_range.__name__, limits='last bin crosses 0'):
                # the bin at 355 covers 332.5 to 17.5
                self.assertEqual(self.limited_phi(limit_range, [0, 10], first_phi=40.0), [355.0])


class MyTestCase(unittest.TestCase):
    def test_theta_spec(self):
        trange=['2017-04-05 21:45:00', '2017-04-05 22:45:00']
        pyspedas.projects.erg.lepe(trange=trange,datatype='3dflux')
        times=erg_lepe_get_dist('erg_lepe_l2_3dflux_FEDU', trange=['2017-04-05 21:45:00', '2017-04-05 22:45:00'], time_only=True)
        # spd_pgs_make_theta_spec does bin weighting, which is horribly slow in practice.  So we'll just do a single distribution.
        single_time=times[0]
        dist=erg_lepe_get_dist('erg_lepe_l2_3dflux_FEDU', single_time=single_time)
        self.assertTrue(dist is not None)
        theta_vals, spectra = spd_pgs_make_theta_spec(dist)
        self.assertTrue(theta_vals is not None)
        self.assertTrue(spectra is not None)

    def test_phi_spec(self):
        trange=['2017-04-05 21:45:00', '2017-04-05 22:45:00']
        pyspedas.projects.erg.lepe(trange=trange,datatype='3dflux')
        times=erg_lepe_get_dist('erg_lepe_l2_3dflux_FEDU', trange=['2017-04-05 21:45:00', '2017-04-05 22:45:00'], time_only=True)
        # spd_pgs_make_phi_spec does bin weighting, which is horribly slow in practice.  So we'll just do a single distribution.
        single_time=times[0]
        dist=erg_lepe_get_dist('erg_lepe_l2_3dflux_FEDU', single_time=single_time)
        self.assertTrue(dist is not None)
        phi_vals, spectra = spd_pgs_make_phi_spec(dist)
        self.assertTrue(phi_vals is not None)
        self.assertTrue(spectra is not None)

    def test_e_spec(self):
        trange=['2017-04-05 21:45:00', '2017-04-05 22:45:00']
        pyspedas.projects.erg.lepe(trange=trange,datatype='3dflux')
        times=erg_lepe_get_dist('erg_lepe_l2_3dflux_FEDU', trange=['2017-04-05 21:45:00', '2017-04-05 22:45:00'], time_only=True)
        dist=erg_lepe_get_dist('erg_lepe_l2_3dflux_FEDU', trange=trange)
        self.assertTrue(dist is not None)
        e_vals, spectra = spd_pgs_make_e_spec(dist)
        self.assertTrue(e_vals is not None)
        self.assertTrue(spectra is not None)




if __name__ == '__main__':
    unittest.main()

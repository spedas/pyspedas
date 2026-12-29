import os
import unittest
import pyspedas
from pyspedas.tplot_tools import tplot, get_data
import numpy as np
from pyspedas.config import CONFIG

# Whether to display plots during testing
global_display = CONFIG["testing"]["global_display"]
# Directory to save testing output files
output_dir = CONFIG["testing"]["output_dir"]
# Ensure output directory exists
analysis_dir = "analysis_tools"
save_dir = os.path.join(output_dir, analysis_dir)
if not os.path.exists(save_dir):
    os.makedirs(save_dir)
# Directory with IDL SPEDAS validation files
validation_dir = CONFIG["testing"]["validation_dir"]


class NullDistanceTestCases(unittest.TestCase):
    def setUp(self):
        self.addCleanup(pyspedas.del_data, "*")
        # Translate the tetrahedron so the barycenter is far from the origin.
        center = np.array([100., 20., -10.])
        self.probes = center + np.array([[1, 1, 1], [1, -1, -1], [-1, 1, -1], [-1, -1, 1]])
        self.nulls = center + np.array([[1, 0, 0], [6, 8, 0], [3, 4, 0]])
        # FOTE clips both endpoints before interpolating the four time series.
        times = np.arange(5, dtype=float)
        nulls = self.nulls[[0, 0, 1, 2, 2]]
        self.positions = [f"pos{i}" for i in range(4)]
        self.fields = [f"field{i}" for i in range(4)]
        for i, probe in enumerate(self.probes):
            # B = (x, x+y, -2z) relative to the null has zero divergence and nonzero curl.
            x, y, z = (probe - nulls).T
            field = np.column_stack((x, x + y, -2 * z))
            pyspedas.store_data(self.positions[i], data={"x": times, "y": np.tile(probe, (len(times), 1))})
            pyspedas.set_units(self.positions[i], "km")
            pyspedas.store_data(self.fields[i], data={"x": times, "y": field})

    def test_null_distances_in_position_units(self):
        distances = np.linalg.norm(self.probes - self.nulls[:, None, :], axis=2)
        for scale in (1., 1000.):
            with self.subTest(scale_factor=scale):
                pyspedas.find_magnetic_nulls_fote(
                    self.positions, self.fields, smooth_fields=False, scale_factor=scale
                )
                np.testing.assert_allclose(get_data("null_pos").y, self.nulls)
                np.testing.assert_allclose(get_data("null_bary_dist").y, [1, 10, 5])
                np.testing.assert_allclose(get_data("null_sc_distances").y, distances)

    def test_max_bary_dist(self):
        names = pyspedas.find_magnetic_nulls_fote(
            self.positions, self.fields, smooth_fields=False, scale_factor=1000., max_bary_dist=5.
        )
        # The null at the limit is retained, and the gap is preserved in every output.
        np.testing.assert_allclose(get_data("null_bary_dist").y, [1, np.nan, 5])
        for name in names + ["null_eta", "null_xi"]:
            data = get_data(name)
            np.testing.assert_array_equal(data.times, [1, 2, 3])
            self.assertTrue(np.isnan(data.y[1]).all(), name)
            self.assertTrue(np.isfinite(data.y[[0, 2]]).all(), name)
        np.testing.assert_array_equal(get_data("null_type4").times, [1, 3])

    def test_no_nulls_within_limit(self):
        # Repeating the calculation with a stricter limit must also update the plot.
        pyspedas.find_magnetic_nulls_fote(self.positions, self.fields, smooth_fields=False)
        self.assertEqual(pyspedas.count_traces("null_bary_dist_types"), 2)
        pyspedas.store_data("null_type3", data={"x": [1, 2], "y": [6, 7]})
        names = pyspedas.find_magnetic_nulls_fote(
            self.positions, self.fields, smooth_fields=False, max_bary_dist=0.
        )
        for name in names:
            self.assertTrue(np.isnan(get_data(name).y).all(), name)
        self.assertEqual(pyspedas.count_traces("null_bary_dist_types"), 1)
        self.assertFalse(pyspedas.data_exists("null_type4"))
        np.testing.assert_array_equal(get_data("null_type3").y, [6, 7])

    def test_invalid_max_bary_dist(self):
        for limit in (-1., np.inf, np.nan):
            with self.subTest(limit=limit), self.assertRaisesRegex(ValueError, "max_bary_dist"):
                pyspedas.find_magnetic_nulls_fote(self.positions, self.fields, max_bary_dist=limit)


class MagNullTestCases(unittest.TestCase):

    def test_null_classification_x(self):
        # Test direct detection of 2-D type X nulls. (This will seldom or never occur in practice,
        # but see below for some degenerate cases that do appear in real data.
        l1 = complex(0.0, 0.0)
        l2 = complex(-0.5, 0.0)
        l3 = complex(0.5, 0.0)
        lambdas = [l1, l2, l3]
        tc = pyspedas.classify_null_type(lambdas)
        self.assertEqual(tc, 1)

    def test_null_classification_o(self):
        # Test direct detection of 2-D type O nulls.  Again, this is not expected in practice, except
        # for degenerate cases checked below.
        l1 = complex(0.0, 0.0)
        l2 = complex(0.0, 1.0)
        l3 = complex(0.0, -1.0)
        lambdas = [l1, l2, l3]
        tc = pyspedas.classify_null_type(lambdas)
        self.assertEqual(tc, 2)

    def test_null_classification_a(self):
        # Test for 3-D type A (radial) null
        l1 = complex(-0.25, 0.0)
        l2 = complex(-0.25, 0.0)
        l3 = complex(0.5, 0.0)
        lambdas = [l1, l2, l3]
        tc = pyspedas.classify_null_type(lambdas)
        self.assertEqual(tc, 3)

    def test_null_classification_b(self):
        # Test for 3-D type B (radial) null
        l1 = complex(0.25, 0.0)
        l2 = complex(0.25, 0.0)
        l3 = complex(-0.5, 0.0)
        lambdas = [l1, l2, l3]
        tc = pyspedas.classify_null_type(lambdas)
        self.assertEqual(tc, 4)

    def test_null_classification_as(self):
        # Test for 3-D type A_s (spiral) null
        l1 = complex(0.5, 0.0)
        l2 = complex(-0.25, 0.25)
        l3 = complex(-0.25, -0.25)
        lambdas = [l1, l2, l3]
        tc = pyspedas.classify_null_type(lambdas)
        self.assertEqual(tc, 5)

    def test_null_classification_bs(self):
        # Test for 3-D type B_s (spiral) null
        l1 = complex(-0.5, 0.0)
        l2 = complex(0.25, 0.25)
        l3 = complex(0.25, -0.25)
        lambdas = [l1, l2, l3]
        tc = pyspedas.classify_null_type(lambdas)
        self.assertEqual(tc, 6)

    def test_null_classification_a_degen(self):
        # Test for type A null, degenerating to type X if the ratio of mim to max norm is < 0.25
        l1 = complex(-0.01, 0.0)
        l2 = complex(-0.1, 0.0)
        l3 = complex(0.89, 0.0)
        lambdas = [l1, l2, l3]
        tc = pyspedas.classify_null_type(lambdas)
        self.assertEqual(tc, 7)

    def test_null_classification_b_degen(self):
        # Test for type B null, degenerating to type X if the ratio of min to max norm is < 0.25
        l1 = complex(0.01, 0.0)
        l2 = complex(0.1, 0.0)
        l3 = complex(-0.89, 0.0)
        lambdas = [l1, l2, l3]
        tc = pyspedas.classify_null_type(lambdas)
        self.assertEqual(tc, 8)

    def test_null_classification_as_degen(self):
        # Test for type A_s null, degenerating to type O if the ratio of max(abs(real)) to min(abs(imag)) is < 0.25
        l1 = complex(0.1, 0.0)
        l2 = complex(-0.1, 0.5)
        l3 = complex(-0.1, -0.5)
        lambdas = [l1, l2, l3]
        tc = pyspedas.classify_null_type(lambdas)
        self.assertEqual(tc, 9)

    def test_null_classification_bs_degen(self):
        # Test for type B_s null, degenerating to type O if the ratio of max(abs(real)) to min(abs(imag)) is < 0.25
        l1 = complex(-0.1, 0.0)
        l2 = complex(-0.1, 0.5)
        l3 = complex(0.1, -0.5)
        lambdas = [l1, l2, l3]
        tc = pyspedas.classify_null_type(lambdas)
        self.assertEqual(tc, 10)

    def test_find_magnetic_nulls_fote_mms(self):
        data = pyspedas.projects.mms.fgm(
            probe=[1, 2, 3, 4],
            trange=["2016-09-19/07:40", "2016-09-19/07:45"],
            data_rate="srvy",
            time_clip=True,
            varformat="*_gse_*",
            get_fgm_ephemeris=True,
        )
        self.assertEqual(len(data), 16)
        fields = ["mms" + prb + "_fgm_b_gse_srvy_l2" for prb in ["1", "2", "3", "4"]]
        positions = ["mms" + prb + "_fgm_r_gse_srvy_l2" for prb in ["1", "2", "3", "4"]]
        null_vars = pyspedas.find_magnetic_nulls_fote(
            fields=fields,
            positions=positions,
            smooth_fields=True,
            smooth_npts=10,
            smooth_median=True,
        )
        local_png = os.path.join(save_dir, "mms_null_vars.png")
        tplot(null_vars, save_png=local_png, display=global_display)
        # We reconstruct the field vectors at the s/c positions using the Jacobian and the field value at the tetrahedron
        # barycenter.  The max difference between the observations and the reconstructed values for each time step
        # should be extremely close to zero, so that's what we'll use for our test.
        d = get_data("max_reconstruction_error")
        np.testing.assert_allclose(d.y, 0.0, atol=.0004)

    def test_find_magnetic_nulls_fote_cluster(self):
        data = pyspedas.projects.cluster.load_csa(
            probes=["C1", "C2", "C3", "C4"],
            trange=["2003-08-17/16:40", "2003-08-17/16:45"],
            datatypes="CP_FGM_FULL",
            time_clip=True,
        )
        self.assertEqual(len(data), 12)
        # tplot_names()
        fields = [
            "B_vec_xyz_gse__C" + prb + "_CP_FGM_FULL" for prb in ["1", "2", "3", "4"]
        ]
        positions = [
            "sc_pos_xyz_gse__C" + prb + "_CP_FGM_FULL" for prb in ["1", "2", "3", "4"]
        ]
        null_vars = pyspedas.find_magnetic_nulls_fote(
            fields=fields, positions=positions, smooth_fields=True
        )
        local_png = os.path.join(save_dir, "cluster_null_vars.png")
        tplot(null_vars, display=global_display, save_png=local_png)
        d = get_data("max_reconstruction_error")
        np.testing.assert_allclose(d.y, 0.0, atol=6.0e-06)


if __name__ == "__main__":
    unittest.main()

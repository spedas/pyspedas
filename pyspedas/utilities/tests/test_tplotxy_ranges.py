"""Range controls for projected vectors and array plots, using local synthetic data."""

import unittest

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from pyspedas import del_data, set_units, store_data, tplotxy, tplotxy3


class ArrayPlotTests(unittest.TestCase):
    def tearDown(self):
        plt.close("all")

    def test_log_power_spectrum(self):
        frequency = np.geomspace(1, 4000, 32)
        power = 0.01 / frequency**2
        fig = tplotxy(
            x=frequency, y=power, xlog=True, ylog=True, hrange=(1, 4000),
            vrange=(1e-10, 1), xlabel="Frequency (Hz)", ylabel="PSD (nT²/Hz)",
            grid=True, grid_properties={"which": "both", "linestyle": "--", "alpha": 0.4},
            display=False,
        )
        axis = fig.xy_axis
        np.testing.assert_array_equal(axis.lines[0].get_xdata(), frequency)
        np.testing.assert_array_equal(axis.lines[0].get_ydata(), power)
        self.assertEqual(axis.get_xscale(), "log")
        self.assertEqual(axis.get_yscale(), "log")
        np.testing.assert_allclose(axis.get_xlim(), (1, 4000))
        np.testing.assert_allclose(axis.get_ylim(), (1e-10, 1))
        self.assertEqual(axis.get_xlabel(), "Frequency (Hz)")
        self.assertEqual(axis.get_ylabel(), "PSD (nT²/Hz)")
        self.assertFalse(axis.patches)
        self.assertEqual(axis.get_aspect(), "auto")
        for tick in (axis.xaxis.get_major_ticks()[0], axis.yaxis.get_minor_ticks(1)[0]):
            self.assertTrue(tick.gridline.get_visible())
            self.assertEqual(tick.gridline.get_linestyle(), "--")
            self.assertEqual(tick.gridline.get_alpha(), 0.4)

    def test_array_styles_and_independent_axis_scales(self):
        fig = tplotxy(
            x=[-1, 0, 1], y=[10, 100, 1000], ylog=True, reverse_y=True,
            colors="red", legend_names="Power", grid=False, display=False,
        )
        axis = fig.xy_axis
        self.assertEqual(axis.get_xscale(), "linear")
        self.assertEqual(axis.get_yscale(), "log")
        self.assertEqual(axis.lines[0].get_color(), "red")
        self.assertEqual(axis.get_legend().get_texts()[0].get_text(), "Power")
        self.assertFalse(any(line.get_visible() for line in axis.get_xgridlines()))
        fig.set_vrange((1, 10000))
        np.testing.assert_allclose(axis.get_ylim(), (10000, 1))

    def test_grid_option_overrides_visibility_without_mutating_style(self):
        style = {"visible": False, "alpha": 0.4}
        fig = tplotxy(x=[0, 1], y=[1, 2], grid=True, grid_properties=style, display=False)
        self.assertTrue(fig.xy_axis.get_xgridlines()[0].get_visible())
        self.assertFalse(style["visible"])

    def test_invalid_array_inputs(self):
        for inputs in (
            {"x": [1]}, {"y": [1]}, {"x": [], "y": []},
            {"x": [1], "y": [1, 2]}, {"x": [[1]], "y": [1]},
            {"tvars": "orbit", "x": [1], "y": [2]},
        ):
            with self.subTest(inputs=inputs), self.assertRaises(ValueError):
                tplotxy(**inputs, display=False)


class PlotRangeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        store_data(
            "tplotxy_range_test",
            data={"x": np.arange(3), "y": np.array([[0, 1, 2], [3, 4, 5], [6, 7, 8]])},
        )
        set_units("tplotxy_range_test", "re")

    @classmethod
    def tearDownClass(cls):
        del_data("tplotxy_range_test")

    def tearDown(self):
        plt.close("all")

    def test_single_panel_ranges_follow_projected_axes(self):
        for plane in ("xy", "xz", "yz"):
            with self.subTest(plane=plane):
                tplotxy(
                    "tplotxy_range_test", plane=plane, hrange=(-10, 10),
                    vrange=(-20, 20), reverse_x=True, reverse_y=True,
                    show_centerbody=False, display=False,
                )
                axis = plt.gcf().axes[0]
                np.testing.assert_allclose(axis.get_xlim(), (10, -10))
                np.testing.assert_allclose(axis.get_ylim(), (20, -20))
                plt.close("all")

    def test_three_panel_ranges_follow_spatial_coordinates(self):
        fig = tplotxy3(
            "tplotxy_range_test", xrange=(-10, 10), yrange=(-20, 20),
            zrange=(-30, 30), reverse_x=True, show_centerbody=False,
            display=False,
        )
        for axis in (fig.xy_plane, fig.xz_plane):
            np.testing.assert_allclose(axis.get_xlim(), (10, -10))
        np.testing.assert_allclose(fig.xy_plane.get_ylim(), (20, -20))
        np.testing.assert_allclose(fig.yz_plane.get_xlim(), (-20, 20))
        for axis in (fig.xz_plane, fig.yz_plane):
            np.testing.assert_allclose(axis.get_ylim(), (-30, 30))

    def test_unspecified_ranges_keep_default_behavior(self):
        fig = tplotxy3(
            "tplotxy_range_test", xrange=(-10, 10),
            show_centerbody=False, display=False,
        )
        np.testing.assert_allclose(fig.xy_plane.get_xlim(), (-10, 10))
        np.testing.assert_allclose(fig.xz_plane.get_xlim(), (-10, 10))
        np.testing.assert_allclose(fig.xz_plane.get_ylim(), fig.yz_plane.get_ylim())

    def test_single_panel_methods_preserve_axis_direction(self):
        for reverse in (False, True):
            with self.subTest(reverse=reverse):
                fig = tplotxy(
                    "tplotxy_range_test", plane="yz", reverse_x=reverse,
                    reverse_y=reverse, show_centerbody=False, display=False,
                )
                fig.set_hrange((-11, 12))
                fig.set_vrange((-21, 22))
                expected_x = (12, -11) if reverse else (-11, 12)
                expected_y = (22, -21) if reverse else (-21, 22)
                np.testing.assert_allclose(fig.xy_axis.get_xlim(), expected_x)
                np.testing.assert_allclose(fig.xy_axis.get_ylim(), expected_y)
                plt.close(fig)

    def test_three_panel_methods_preserve_axis_direction(self):
        for reverse in (False, True):
            with self.subTest(reverse=reverse):
                fig = tplotxy3(
                    "tplotxy_range_test", reverse_x=reverse,
                    show_centerbody=False, display=False,
                )
                fig.set_xrange((-11, 12))
                fig.set_yrange((-21, 22))
                fig.set_zrange((-31, 32))
                expected_x = (12, -11) if reverse else (-11, 12)
                expected_xy_y = (22, -21) if reverse else (-21, 22)
                for axis in (fig.xy_plane, fig.xz_plane):
                    np.testing.assert_allclose(axis.get_xlim(), expected_x)
                np.testing.assert_allclose(fig.xy_plane.get_ylim(), expected_xy_y)
                np.testing.assert_allclose(fig.yz_plane.get_xlim(), (-21, 22))
                for axis in (fig.xz_plane, fig.yz_plane):
                    np.testing.assert_allclose(axis.get_ylim(), (-31, 32))
                plt.close(fig)


if __name__ == "__main__":
    unittest.main()

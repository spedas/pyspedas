from pyspedas.tplot_tools import tplot_wildcard_expand, get_data, get_coords, get_units
import logging
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Wedge
from types import MethodType
from ._plot_range import set_axis_range
from .save_plot import save_plot


def _set_hrange(fig, limits):
    """Set the horizontal plot limits without changing their display direction."""
    set_axis_range(fig.xy_axis, limits, "x")
    fig.canvas.draw_idle()


def _set_vrange(fig, limits):
    """Set the vertical plot limits without changing their display direction."""
    set_axis_range(fig.xy_axis, limits, "y")
    fig.canvas.draw_idle()


def tplotxy(tvars=None,
            plane='xy',
            center_origin=True,
            reverse_x = False,
            reverse_y = False,
            plot_units='re',
            title=None,
            colors=('k', 'b', 'g', 'r', 'c', 'm', 'y'),
            linestyles=('solid'),
            linewidths=(None),
            markers=(None),
            startmarkers=(None),
            endmarkers=(None),
            markevery=10,
            markersize=5,
            legend_names=None,
            legend_location='upper right',
            show_centerbody=True,
            centerbody_size_re=1.0,
            save_png='',
            save_eps='',
            save_jpeg='',
            save_pdf='',
            save_svg='',
            dpi=300,
            display=None,
            fig=None,
            axis=None,
            hrange=None,
            vrange=None,
            *,
            x=None,
            y=None,
            xlabel=None,
            ylabel=None,
            xlog=False,
            ylog=False,
            grid=None,
            grid_properties=None,
            ):
    """
    Plot a pair of 1-D arrays or project 3-D tplot variables onto a coordinate plane.

    Pass either ``x`` and ``y`` or ``tvars``. Array plots use the supplied values
    directly, with independent axis limits and no central body. The projection
    options ``plane``, ``plot_units``, ``center_origin``, ``show_centerbody`` and
    ``centerbody_size_re`` only apply to tplot variables.

    Parameters
    ----------
    tvars: string or list of strings, optional
        Tplot variables to be plotted (wildcards accepted).  The data array should be ntimesx3,
        or in the case of field line plots, ntimesxnpointsx3
    plane: string
        Plane to project the 3d vectors onto. Valid options: 'xy', 'xz', 'yz'. Default: 'xy'
    center_origin: bool
        If True, center the plot on the origin.
    plot_units: str, optional
        Units for projected coordinates, e.g. 'km' or 're' (default).
    reverse_x: bool
        If True, reverse the x-axis of the plot (more positive values to the left).  This is handy
        for GSE-like orbit plots if you want the sun depicted toward the left
    reverse_y: bool
        If True, reverse the y-axis of the plot (more positive values to the bottom)
        If reverse_x is set, and you're projecting onto the xy plane, this keeps the coordinate system right-handed.
    colors: list or tuple of strings
        Colors to use if multiple variables are plotted. Default: ('k', 'b', 'g', 'r', 'c', 'm', 'y').
        If number of variables exceeds number of colors, they will cycle.
    linestyles: list or tuple of strings
        Line styles to use for each variable. Default: ('solid').
        If number of variables exceeds number of linestyles, they will cycle.
    linewidths: list or tuple of strings
        Line widths to use for each variable. If number of variables exceeds number of linewidths, they will cycle.
        Default: (None) (use matplotlib default)
    markers: list or tuple of str
        marker style for the data points (default: (None))
    startmarkers: list or tuple of str
        marker style for the start of each trace (default: (None))
    endmarkers: list or tuple of str
        marker style for the end of each trace (default: (None))
    markevery: int or sequence of int
        plot a marker at every n-th data point (default: 10)
    markersize: float
        size of the marker in points (default: 5)
    legend_names: list of str
        If set, labels to use in the plot legend.
    legend_location: str
        Placement of legend relative to the plot window.
    show_centerbody: bool
        If True, draw the central body at the origin
    centerbody_size_re: float
        The size in Re of the center body. Default: 1.0
    save_png : str, optional
        A full file name and path.
        If this option is set, the plot will be automatically saved to the file name provided in PNG format.
    save_eps : str, optional
        A full file name and path.
        If this option is set, the plot will be automatically saved to the file name provided in EPS format.
    save_jpeg : str, optional
        A full file name and path.
        If this option is set, the plot will be automatically saved to the file name provided in JPEG format.
    save_pdf : str, optional
        A full file name and path.
        If this option is set, the plot will be automatically saved to the file name provided in PDF format.
    save_svg : str, optional
        A full file name and path.
        If this option is set, the plot will be automatically saved to the file name provided in SVG format.
    dpi: float, optional
        The resolution of the plot in dots per inch
    display: bool, optional
        If True, display the plot; if False, suppress display. If omitted, use
        ``pyspedas.plotting.global_display`` (default: True).
    fig: Matplotlib figure object
        Use an existing figure to plot in (mainly for recursive calls to render composite variables)
    axis: Matplotlib axes object
        Use an existing set of axes to plot on (mainly for recursive calls to render composite variables)
    hrange: two-element sequence, optional
        Horizontal limits in array units or projected plot_units.
    vrange: two-element sequence, optional
        Vertical limits in array units or projected plot_units.
        The returned figure provides set_hrange and set_vrange methods for
        changing the limits after plotting.
    x, y: array-like, optional
        Nonempty one-dimensional arrays of equal length, e.g. frequency and power.
    xlabel, ylabel: str, optional
        Axis labels. For projected data these override the coordinate labels.
    xlog, ylog: bool, optional
        Use a logarithmic scale for the corresponding array axis.
    grid: bool, optional
        Show or hide grid lines. By default, keep the Matplotlib setting.
        This option takes precedence over ``visible`` in ``grid_properties``.
    grid_properties: dict, optional
        Keyword arguments for Matplotlib's ``Axes.grid`` when ``grid=True``,
        e.g. ``{"which": "both", "linestyle": "--", "alpha": 0.4}``.

    Returns
    -------
    Matplotlib figure with set_hrange and set_vrange methods
    """

    if display is None:
        from pyspedas.config import CONFIG

        display = CONFIG["plotting"]["global_display"]

    if x is not None or y is not None:
        if tvars is not None or x is None or y is None:
            raise ValueError("Supply either tvars or both x and y")
        x, y = np.asanyarray(x), np.asanyarray(y)
        if x.ndim != 1 or y.ndim != 1 or x.size == 0 or x.size != y.size:
            raise ValueError("x and y must be nonempty 1-D arrays of equal length")
        ntraces = 1
    else:
        if xlog or ylog:
            raise ValueError("xlog and ylog require array inputs x and y")
        tvars = tplot_wildcard_expand(tvars)
        if len(tvars) < 1:
            logging.error("No matching variables found to plot")
            return

        plane = plane.lower()
        if plane not in ['xy', 'xz', 'yz']:
            logging.error(f'Invalid plane {plane}: must be one of "xy", "xz", "yz"')
            return
        ntraces = len(tvars)

    xsize=4.0
    ysize=4.0

    if not isinstance(colors, (list, np.ndarray,tuple)):
        colors = [colors]
    if not isinstance(markers, (list, np.ndarray,tuple)):
        markers = [markers]
    if not isinstance(startmarkers, (list, np.ndarray,tuple)):
        startmarkers = [startmarkers]
    if not isinstance(endmarkers, (list, np.ndarray,tuple)):
        endmarkers = [endmarkers]
    if not isinstance(linestyles, (list, np.ndarray,tuple)):
        linestyles = [linestyles]
    if not isinstance(linewidths, (list, np.ndarray,tuple)):
        linewidths = [linewidths]

    if legend_names is not None:
        if not isinstance(legend_names, (list, np.ndarray,tuple)):
            legend_names = [legend_names]
        if len(legend_names) != ntraces:
            logging.warning("Length of legend_names (%d) does not match number of traces (%d), disabling legends",
                            len(legend_names), ntraces)
            legend_names = None

    if fig is None and axis is None:
        fig, axis = plt.subplots(sharey=True, sharex=True, figsize=(xsize, ysize), layout='constrained')

    if title is not None and title != '':
        fig.suptitle(title)

    def plot_trace(index, proj_x, proj_y):
        color = colors[index % len(colors)]
        style = linestyles[index % len(linestyles)]
        width = linewidths[index % len(linewidths)]
        marker = markers[index % len(markers)]
        start = startmarkers[index % len(startmarkers)]
        end = endmarkers[index % len(endmarkers)]

        lines = axis.plot(proj_x, proj_y, color=color, linestyle=style, linewidth=width,
                          marker=marker, markersize=markersize, markevery=markevery)
        if start is not None:
            axis.plot(proj_x[0], proj_y[0], color=color, linestyle=style, marker=start, markersize=markersize)
        if end is not None:
            axis.plot(proj_x[-1], proj_y[-1], color=color, linestyle=style, marker=end, markersize=markersize)

        # A field-line variable can draw several lines but needs only one legend entry.
        if legend_names is not None and lines:
            lines[0].set_label(legend_names[index])

    if x is not None:
        if xlog:
            axis.set_xscale("log")
        if ylog:
            axis.set_yscale("log")
        plot_trace(0, x, y)
    elif not _plot_orbits(axis, tvars, plane, plot_units, center_origin, show_centerbody, centerbody_size_re, plot_trace):
        return

    if xlabel is not None:
        axis.set_xlabel(xlabel)
    if ylabel is not None:
        axis.set_ylabel(ylabel)
    if grid:
        grid_options = dict(grid_properties or {})
        grid_options["visible"] = True
        axis.grid(**grid_options)
    elif grid is not None:
        axis.grid(visible=False, which="both")

    if reverse_x:
        axis.invert_xaxis()
    if reverse_y:
        axis.invert_yaxis()

    fig.xy_axis = axis
    fig.set_hrange = MethodType(_set_hrange, fig)
    fig.set_vrange = MethodType(_set_vrange, fig)
    if hrange is not None:
        fig.set_hrange(hrange)
    if vrange is not None:
        fig.set_vrange(vrange)

    if legend_names is not None:
        axis.legend(loc=legend_location, markerfirst=True)

    fig.canvas.draw()

    save_plot(save_png=save_png, save_eps=save_eps, save_jpeg=save_jpeg, save_pdf=save_pdf, save_svg=save_svg, dpi=dpi)

    if display:
        plt.show()

    return fig


def _plot_orbits(axis, tvars, plane, plot_units, center_origin, show_centerbody, centerbody_size_re, plot_trace):
    """Project tplot variables and draw them on equally scaled spatial axes."""
    # Get maximum range of each variable to set plot x/y range
    max_x = 0
    max_y = 0
    min_x = 0
    min_y = 0

    km_in_re = 6371.2
    if plot_units is None:
        plot_units = get_units(tvars[0])
    if isinstance(plot_units, (list, np.ndarray)):
        plot_units = plot_units[0]
    if plot_units is None:
        plot_units = 'None'
        unit_annotation=""
    else:
        unit_annotation=f' ({plot_units})'

    plot_coords = get_coords(tvars[0])
    if plot_coords is None:
        plot_coords = 'Unknown'
        coord_annotation=""
    else:
        coord_annotation=f"-{plot_coords}"

    full_annotation=coord_annotation+unit_annotation

    if plane=='xy':
        axis.set_xlabel('X' + full_annotation)
        axis.set_ylabel('Y' + full_annotation)

    elif plane=='xz':
        axis.set_xlabel('X' + full_annotation)
        axis.set_ylabel('Z' + full_annotation)

    elif plane=='yz':
        axis.set_xlabel('Y' + full_annotation)
        axis.set_ylabel('Z' + full_annotation)

    for index,tvar in enumerate(tvars):
        units=get_units(tvar)
        if isinstance(plot_units, (list, np.ndarray)):
            units=units[0]
        if units is None:
            units="None"
        unit_conv = 1.0
        if plot_units.lower() == 'km':
            if units.lower() == 'km':
                unit_conv = 1.0
            elif units.lower() == 're':
                unit_conv = km_in_re
            else:
                logging.warning(f"Input variable {tvar} has units {units}, unable to convert to plot_units {plot_units}")
        elif plot_units.lower() == 're':
            if units.lower() == 'km':
                unit_conv = 1.0/km_in_re
            elif units.lower() == 're':
                unit_conv = 1.0
            else:
                logging.warning(f"Input variable {tvar} has units {units.lower()}, unable to convert to plot_units {plot_units.lower()}")
        elif plot_units.lower() != units.lower():
                logging.warning(f"Input variable {tvar} has units {units.lower()}, unable to convert to plot_units {plot_units.lower}")
        d=get_data(tvar)
        ndim = len(d.y.shape)
        if ndim == 2: # orbits, foot points, hodograms, etc
            if plane=='xy':
                proj_x = d.y[:,0] * unit_conv
                proj_y = d.y[:,1] * unit_conv

            elif plane=='xz':
                proj_x = d.y[:,0] * unit_conv
                proj_y = d.y[:,2] * unit_conv

            elif plane=='yz':
                proj_x = d.y[:,1] * unit_conv
                proj_y = d.y[:,2] * unit_conv
        elif ndim == 3: # multiple field line traces
            # Matplotlib interprets 2D arrays as one trace per column.
            # So we need to transpose here to get the plots to come out right.
            if plane == 'xy':
                proj_x = d.y[:,:, 0].T * unit_conv
                proj_y = d.y[:,:, 1].T * unit_conv

            elif plane == 'xz':
                proj_x = d.y[:,:, 0].T * unit_conv
                proj_y = d.y[:,:, 2].T * unit_conv

            elif plane == 'yz':
                proj_x = d.y[:,:, 1].T * unit_conv
                proj_y = d.y[:,:, 2].T * unit_conv
        else:
            logging.error(f"Input variable {tvar} with {ndim} dimensions is not supported")
            return None

        local_xmax = np.nanmax(proj_x)
        local_ymax = np.nanmax(proj_y)
        local_xmin = np.nanmin(proj_x)
        local_ymin = np.nanmin(proj_y)

        max_x = np.nanmax([local_xmax, max_x])
        max_y = np.nanmax([local_ymax, max_y])
        min_x = np.nanmin([local_xmin, min_x])
        min_y = np.nanmin([local_ymin, min_y])

        plot_trace(index, proj_x, proj_y)

    if center_origin:
        x_halfwidth = np.nanmax(np.abs([max_x, min_x]))
        y_halfwidth = np.nanmax(np.abs([max_y, min_y]))
        # Add 5% to each boundary to give a little margin
        all_halfwidth = 1.05 * np.nanmax([x_halfwidth, y_halfwidth])
        axis.set_xlim((-all_halfwidth, all_halfwidth))
        axis.set_ylim((-all_halfwidth, all_halfwidth))
    else:
        # Adjust the X and Y ranges by equal increments to give a little margin
        x_adjust = .05*(max_x - min_x)
        y_adjust = .05*(max_y - min_y)
        all_adjust = np.nanmax([x_adjust, y_adjust])
        xr = (min_x-all_adjust, max_x+all_adjust)
        yr = (min_y-all_adjust, max_y+all_adjust)
        axis.set_xlim(xr)
        axis.set_ylim(yr)

    if show_centerbody:
        if plot_units == 're':
            cb_radius = centerbody_size_re
        else:
            cb_radius = centerbody_size_re * km_in_re

        theta1, theta2 = -90, 90
        if plane=='xy' or plane=='xz':
            w1 = Wedge((0, 0), cb_radius, theta1, theta2, fc='white', edgecolor='black')
            w2 = Wedge((0, 0), cb_radius, theta2, theta1, fc='black', edgecolor='black')
            axis.add_artist(w1)
            axis.add_artist(w2)
        else:
            theta1,theta2 = 0,360
            w1 = Wedge((0, 0), cb_radius, theta1, theta2, fc='white', edgecolor='black')
            axis.add_artist(w1)

    axis.set_aspect('equal')
    return True

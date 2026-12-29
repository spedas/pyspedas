"""
Creates a new tplot variable as the time average of original.

    Notes
    -----
    Similar to avg_data.pro in IDL SPEDAS.

"""
import logging
import numpy as np
from pyspedas.tplot_tools import store_data, get_data, tnames, time_double


def avg_data(names, trange=None, res=None, width=None,
             newname=None, suffix=None, overwrite=False, median=False):
    """
    Get a new tplot variable with averaged data.

    Parameters
    ----------
    names: str/list of str
        List of pytplot names.
    trange: list of float, optional
        Start time, end time.
        If empty, the data start and end time will be used.
    res: float, optional
        Time resolution in seconds for averaging data.
        It can be less than 1 sec.
        Default is 60 sec.
    width: int, optional
        Number of consecutive samples per averaging window. The timestamp
        of each complete window is the mean of its sample times, or the
        median if median=True. Samples with NaN data still contribute
        their timestamps. Windows may span gaps in the data.
        Use res for fixed-duration windows.
        If res is set, then width is ignored.
    newname: str/list of str, optional
        List of new names for tplot variables.
        If not given, then a suffix is applied.
    suffix: str, optional
        A suffix to apply.
        Default is '-avg'.
    overwrite: bool, optional
        Replace the existing tplot name.
        Default is False.
    median: bool, optional
        Use the median instead of the arithmetic mean for data values and
        time-dependent coordinates, ignoring NaNs. For width windows this
        also selects the median sample time. Fixed-duration res bins keep
        their midpoint timestamps. Default is False.

    Returns
    -------
    n_names: str/list of str
        List of new pytplot names.

    """

    reduce_bin = np.nanmedian if median else np.nanmean
    old_names = tnames(names)

    if res is None and width is None:
        res = 60  # Default is 60 sec

    if names is None or len(old_names) < 1:
        logging.error('avg_data: No valid tplot names were provided.')
        return

    if suffix is None:
        # IDL SPEDAS default suffix is '_avg'
        suffix = '-avg'

    if overwrite:
        n_names = old_names
    elif newname is None:
        n_names = [s + suffix for s in old_names]
    else:
        n_names = newname

    if isinstance(n_names, str):
        n_names = [n_names]

    if len(n_names) != len(old_names):
        n_names = [s + suffix for s in old_names]

    for old_idx, old in enumerate(old_names):
        new = n_names[old_idx]

        # Get times and data
        d = get_data(old)
        metadata = get_data(old, metadata=True)

        time = d[0]
        time = np.array(time_double(time))
        time_len = len(time)

        data = np.array(d[1])
        dim = data.shape
        dim0 = dim[0]
        if dim0 != time_len:
            logging.error('avg_data: Data and time length mismatch.')
            continue
        if len(dim) < 2:
            dim1 = 1
        else:
            dim1 = dim[1]

        # Data may also contain v, v1, v2, v3
        process_energies = []
        retain_energies = []
        for i, lend in enumerate(d):
            if i > 1:
                if len(lend) == len(time):
                    process_energies.append(i)
                else:
                    # These will retained in the results as-is
                    retain_energies.append(i)

        process_v = {}
        for i in process_energies:
            process_v[d._fields[i]] = []

        # Find start and end times
        if trange is not None and len(trange) == 2 and trange[0] < trange[1]:
            time_start = time_double(trange[0])
            time_end = time_double(trange[1])
        elif res is not None:
            # Define start and end times similar to IDL
            time_start = np.floor(time[0] / res) * res
            time_end = np.floor(time[-1] / res + 1) * res
        else:
            time_start = time[0]
            time_end = time[-1]

        # Check for empty set
        in_range = (time >= time_start) & (time <= time_end)
        count_in_range = np.count_nonzero(in_range)
        if time_end <= time_start or count_in_range < 2:
            logging.error('avg_data: No time values in provided time range.')
            continue

        # Find time bins
        time_duration = time_end - time_start

        if res is not None:
            # Given the resolution, compute bins
            dt = res
            bin_count = int(time_duration / dt)
            ind = np.floor((time - time_start) / dt)
        else:
            if width <= 0 or int(width) != width:
                logging.error('avg_data: width must be a positive integer.')
                continue
            width = int(width)
            bin_count = count_in_range // width

        if bin_count < 2:
            msg = 'avg_data: too few bins. Bins=' + str(bin_count) \
                + ', Data points=' + str(count_in_range)
            logging.error(msg)
            continue

        if res is None:
            # Use the same sample indices for the timestamps, data and energies.
            # Drop any incomplete final window.
            indices = np.flatnonzero(in_range)[:bin_count * width]
            windows = indices.reshape(bin_count, width)
            new_times = reduce_bin(time[windows], axis=1)
            max_ind = bin_count
        else:
            # Round the number of time bins to the nearest integer.
            mdt = time_duration / dt
            if mdt - int(mdt) >= 0.5:
                max_ind = np.ceil(mdt)
            else:
                max_ind = np.floor(mdt)
            ind[(ind < 0) | (ind >= max_ind)] = -1
            mx = np.max(ind) + 1
            new_times = (np.arange(mx) + 0.5) * dt + time_start

        # Find new data
        new_data = []
        for i in range(int(max_ind)):
            if res is None:
                idx0 = windows[i]
            else:
                idx0 = np.flatnonzero(ind == i)
            isempty = idx0.size == 0

            if dim1 < 2:
                nd0 = np.nan if isempty else reduce_bin(data[idx0])
            else:
                nd0 = []
                for j in range(dim1):
                    tmp = np.nan if isempty else reduce_bin(data[idx0, j])
                    nd0.append(tmp)

            new_data.append(nd0)

            for ii in process_energies:
                # The following processes v, v1, v2, v3
                dime1 = len(d[ii][0])
                if dime1 < 2:
                    nd1 = np.nan if isempty else reduce_bin(d[ii][idx0])
                else:
                    nd1 = []
                    for j in range(dime1):
                        tmp = np.nan if isempty else reduce_bin(d[ii][idx0, j])
                        nd1.append(tmp)
                process_v[d._fields[ii]].append(nd1)

        # Create the new tplot variable
        data_dict = {'x': new_times, 'y': new_data}
        for i in retain_energies:
            data_dict[d._fields[i]] = d[i]
        for i in process_energies:
            data_dict[d._fields[i]] = process_v[d._fields[i]]

        store_data(new, data=data_dict, attr_dict=metadata)

        logging.info('avg_data was applied to: %s', new)

    return n_names

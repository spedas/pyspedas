import logging
import re

import numpy as np
from astropy import units as u

from pyspedas.tplot_tools import get_data
from pyspedas.tplot_tools import tplot_wildcard_expand


def get_any(name,tag_name):
    """

    This function returns an arbitrary value from the data_att dictionary within the metdata of a tplot variable.
    It is intended to be called by other tag-specific getters and setters.

    Parameters
    ----------
        name: str
            name of the tplot variable

        tag_name: str
            The name of the attribute to be returned

    Notes
    ----------
        The metadata values are stored in the variable's metadata at:
            metadata['data_att'][tag_name]

    Returns
    ----------
        Contents of specified tag name in the data_att structure, or None if not present.

    Examples
    ----------
        >>> import pyspedas
        >>> pyspedas.projects.themis.state(trange=['2007-06-23', '2007-06-24'], probe='a')
        >>> pyspedas.get_any('tha_pos', 'coord_sys')

    """
    metadata = get_data(name, metadata=True)
    if metadata is None:
        return None

    if metadata.get('data_att'):
        if metadata['data_att'].get(tag_name):
            return metadata['data_att'][tag_name]

    logging.debug('Tag name ' + tag_name + ' not found for variable ' + name)
    return None


def set_any(name, tag_name, tag_value):

    """

    This function sets an arbitrary attribute in the data_att dictionary within the metadata of a tplot variable.
    It is intended to be called by other tag-specific getters and setters.

    Parameters
    ----------
        name: str
            name of the tplot variable

        tag_name: str
            The name of the attribute to be stored

        tag_value: Any
            The value of the attribute to be stored

    Notes
    ----------
        The metadata values are stored in the variable's metadata at:
            metadata['data_att'][tag_name]

    Returns
    ----------
        Contents of specified tag name in the data_att structure, or None if not present.

    Examples
    ----------
        >>> import pyspedas
        >>> pyspedas.projects.themis.state(trange=['2007-06-23', '2007-06-24'], probe='a')
        >>> pyspedas.set_any('tha_pos', 'coord_sys', 'GSE')

    """
    # check that the variable exists
    data = get_data(name)
    if data is None:
        return False

    metadata = get_data(name, metadata=True)

    # note: updating the metadata dict directly updates
    # the variable's metadata in memory, so there's
    # no need to update the variable with store_data

    data_att = metadata.get('data_att')
    if data_att is None:
        metadata['data_att'] = {tag_name:tag_value}
    else:
        data_att[tag_name] = tag_value

    return True


def get_coords(name):
    """

    This function returns the coordinate system of a tplot variable

    Parameters
    ----------
        name: str
            name of the tplot variable

    Notes
    ----------
        The coordinate system is stored in the variable's metadata at:
            metadata['data_att']['coord_sys']

        See pyspedas.get_coords() to update the coordinate system

    Returns
    ----------
        Coordinate system of the tplot variable
        or
        None if the coordinate system isn't set

    Examples
    ----------
        >>> import pyspedas
        >>> pyspedas.projects.themis.state(trange=['2007-06-23', '2007-06-24'], probe='a')
        >>> pyspedas.get_coords('tha_pos')

    """

    return get_any(name,'coord_sys')

def set_coords(name, coords):
    """
    This function sets the coordinate system of a tplot variable, and updates legend names
    and axis labels if they include the coordinate system.

    Parameters
    ----------
        name: str or list[str]
            names of tplot variables to update (wildcards accepted)

        coord: str
            Abbreviated name of the coordinate system (upper case recommended)

    Notes
    ----------
        The coordinate system is stored in the variable's metadata at:
            metadata['data_att']['coord_sys']

        See pyspedas.get_coords() to return the coordinate system

    Returns
    ----------
        bool: True/False depending on if the operation was successful

    Examples
    ----------
        >>> import pyspedas
        >>> pyspedas.projects.themis.state(trange=['2007-06-23', '2007-06-24'], probe='a')
        >>> pyspedas.set_coords('tha_pos', 'GEI')
    """

    namelist = tplot_wildcard_expand(name)
    if len(namelist) == 0:
        logging.warning("set_coords: No valid tplot variables were found, returning.")
        return False

    for name in namelist:
        logging.info("Setting coordinate system for " + name)

        # Get the current value of the coordinate system, if present
        coord_in = get_coords(name)

        # Set the new coordinate system
        set_any(name,'coord_sys',coords)

        # Update other related metadata fields, if needed
        metadata=get_data(name,metadata=True)

        # should also update the legend, if it includes the coordinate system
        # for this to work, the coordinate system should be in all upper case

        # If we're setting coordinates to None, after updating the metadata, change it
        # to the string "None" to update the legends

        if coords is None:
            coords="None"
        if (coord_in is not None) and (metadata.get('plot_options') is not None):
            if metadata['plot_options'].get('yaxis_opt') is not None:
                if metadata['plot_options']['yaxis_opt'].get('legend_names') is not None:
                    legend = metadata['plot_options']['yaxis_opt'].get('legend_names')
                    updated_legend = [item.replace(coord_in.upper(), coords.upper()) for item in legend]
                    metadata['plot_options']['yaxis_opt']['legend_names'] = updated_legend
                if metadata['plot_options']['yaxis_opt'].get('axis_label') is not None:
                    ytitle = metadata['plot_options']['yaxis_opt'].get('axis_label')
                    metadata['plot_options']['yaxis_opt']['axis_label'] = ytitle.replace(coord_in.upper(),
                                                                                         coords.upper())
    return True


def _common_unit(units):
    """Keep CDF spelling variants like km/KM without conflating mV and MV."""
    distinct = set(units)
    if len(distinct) == 1:
        return units[0]
    if len({unit.lower() for unit in distinct}) != 1:
        return None
    parsed = [u.Unit(unit, parse_strict='silent') for unit in distinct]
    known = {unit for unit in parsed if not isinstance(unit, u.UnrecognizedUnit)}
    return units[0] if len(known) <= 1 else None


def _replace_unit(label, old, new):
    """Change a unit such as 'h' in 'hours (h)' without changing the word."""
    if not old or not isinstance(label, str):
        return label
    return re.sub(r'(?<!\w)' + re.escape(old) + r'(?!\w)', lambda _: new, label)


def get_units(name, *, per_component=False):
    """Return the units of a tplot variable.

    Parameters
    ----------
    name : str
        Name of the tplot variable.
    per_component : bool, optional
        If True, return a copy of the component units when available.
        Variables with one unit for the whole variable still return a string.

    Returns
    -------
    str, list of str or None
        By default, return a single unit, a string representation of mixed
        units, or None if unset. With ``per_component=True``, a list preserves
        the component order from the CDF or from ``set_units``.

    Examples
    --------
    >>> import pyspedas
    >>> pyspedas.projects.themis.state(trange=['2007-06-23', '2007-06-24'], probe='a')
    >>> pyspedas.get_units('tha_pos')
    """
    metadata = get_data(name, metadata=True)
    if not isinstance(metadata, dict):
        return None
    data_att = metadata.get('data_att') or {}
    units = data_att.get('units')
    if per_component and 'component_units' in data_att:
        return data_att['component_units'].copy()
    # Older saved variables may store the array directly in units.
    if isinstance(units, (list, tuple, np.ndarray)):
        units = np.asarray(units).flatten().tolist()
        if per_component:
            return units
        common = _common_unit(units)
        return common if common is not None else str(units)
    return units or None


def set_units(name, units):
    """Set unit metadata and update units in legend names and axis labels.

    Parameters
    ----------
    name : str or list of str
        Names of tplot variables to update (wildcards accepted).
    units : str, sequence of str or None
        A shared unit, one unit per vector component, or None to clear units.
        This changes the metadata without converting the data values.

    Returns
    -------
    bool
        True if the units were set, False if no variables matched or the
        component units did not match the data.

    Examples
    --------
    >>> import pyspedas
    >>> pyspedas.projects.themis.state(trange=['2007-06-23', '2007-06-24'], probe='a')
    >>> pyspedas.set_units('tha_pos', 're')
    """
    namelist = tplot_wildcard_expand(name)
    if len(namelist) == 0:
        logging.warning("set_units: No valid tplot variables were found, returning.")
        return False

    components = None
    if isinstance(units, (list, tuple, np.ndarray)):
        components = units.tolist() if isinstance(units, np.ndarray) else list(units)
        if not isinstance(components, list) or not components or not all(isinstance(unit, str) for unit in components):
            logging.warning("set_units: Expected a nonempty sequence of unit strings.")
            return False
        common = _common_unit(components)
        units = common if common is not None else str(components)

    # Check all matches before changing any of them.
    for variable in namelist:
        data = get_data(variable, xarray=True)
        if not hasattr(data, 'attrs'):
            logging.warning("set_units: %s cannot store unit metadata.", variable)
            return False
        if components is not None and (data.ndim != 2 or data.shape[1] != len(components)):
            logging.warning("set_units: Expected one unit per vector component for %s.", variable)
            return False

    for variable in namelist:
        logging.info("Setting units for " + variable)
        units_in = get_units(variable)
        old_components = get_units(variable, per_component=True)
        set_any(variable, 'units', units)
        metadata = get_data(variable, metadata=True)
        if components is None:
            metadata['data_att'].pop('component_units', None)
        else:
            metadata['data_att']['component_units'] = components.copy()

        yaxis = (metadata.get('plot_options') or {}).get('yaxis_opt')
        if not units_in or not yaxis:
            continue
        if isinstance(yaxis.get('axis_label'), str):
            yaxis['axis_label'] = _replace_unit(yaxis['axis_label'], units_in, str(units))
        if yaxis.get('axis_subtitle') == f'[{units_in}]':
            yaxis['axis_subtitle'] = f'[{units}]'
        labels = yaxis.get('legend_names')
        if labels is not None:
            if not isinstance(old_components, list) or len(old_components) != len(labels) or _common_unit(old_components):
                old_components = [units_in] * len(labels)
            new_components = components if components and len(components) == len(labels) else [str(units)] * len(labels)
            yaxis['legend_names'] = [
                _replace_unit(label, old, new)
                for label, old, new in zip(labels, old_components, new_components)
            ]

    return True

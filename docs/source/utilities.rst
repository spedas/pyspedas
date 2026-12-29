Utilities
====================================

.. toctree::
   :maxdepth: 2

Time Conversions
----------------

Most routines in PySPEDAS will accept or produce times in one of two representations: either
as floating-point values interpreted as a count of seconds since the Unix
epoch 1970-01-01/00:00  (often called "Unix time"), or as strings, for example '2018-04-01/12:00:00.001'.

The PySPEDAS time_string(), time_float(), and time_double() can be used
to convert single timestamps, or lists or arrays of timestamps, between these
representations.

The format of PySPEDAS timestamps is somewhat flexible...basically enything
that can be handled via the dateutil.parser parse() or isoparse() utilities.

Internally, PySPEDAS currently uses Numpy datetime64() objects with nanosecond precision
as the time representation of tplot variables and Matplotlib plots.  This is an
implementation detail that should not be relied on in user code!  The PySPEDAS get_data
and store_data() routines (described below) for using and creating tplot variables
do the appropriate conversions between the internal time representation and
the Unix times or string timestamps used elsewhere in PySPEDAS.

The use of Unix times in much of PySPEDAS (and indeed, Python in general) leads to potential pitfalls when
dealing with leap seconds, which are by definition ignored when converting between
Unix times and string timestamps.  This is a bit of a sore point in the scientific
Python community.  The Astropy package has one of the few fully leap-second-aware time representations,
but the lack of support for it in commonly used scientific Python packages (e.g. Numpy, Pandas, xarray)
are a hindrance to adopting it as a common time representation in PySPEDAS and
elsewhere in the PyHC ecosystem.


.. autofunction:: pyspedas.time_string
   :no-index:

Example
^^^^^^^^^

.. code-block:: python

   from pyspedas import time_string
   time_string(1444953600.0)

.. code-block:: python

   '2015-10-16 00:00:00.000000'

.. autofunction:: pyspedas.time_double
   :no-index:

Example
^^^^^^^^^

.. code-block:: python

   from pyspedas import time_double
   time_double('2015-10-16/14:00')

.. code-block:: python

   1445004000.0



There may be occasions (for example, when passing times to routines
in other packages) when it might be useful to convert to/from Python datetime
objects. time_datetime() accepts either Unix times or strings, and returns Python datetime objects.

.. autofunction:: pyspedas.time_datetime
   :no-index:

Example
^^^^^^^^^

.. code-block:: python

   from pyspedas import time_datetime
   time_datetime('2015-10-16/14:00')


.. code-block:: python

   datetime.datetime(2015, 10, 16, 14, 0, tzinfo=datetime.timezone.utc)


.. autofunction:: pyspedas.time_ephemeris

.. autofunction:: pyspedas.tai2unix(tinput)

.. autofunction:: pyspedas.unix2tai(tinput)

Creating and Managing Tplot Variables
-------------------------------------

.. autofunction:: pyspedas.get_data

A few notes about get_data:

The type of the return value will differ depending on what is being requested.   If metadata=True is
passed, the return value will be a dictionary containing the various metadata attributes, CDF metadata, plot
options, and so forth.  Otherwise, the returned value will be a Python tuple, with a number of named fields.
The first two fields returned will always be 'times' (the timestamps or X values), and 'y' (the data values).
There may be additional fields, depending on whether v, v1, v2 (etc) attributes are defined for higher
dimensional data types.  So be cautious about constructs like this:

``mytimes, myvals = get_data('some_tplot_variable')``

If 'some_tplot_variable' contains 'v', 'v1'. 'v2', or other DEPEND_N attributes, this will cause errors or
warnings like 'too many values to unpack'.  Unless you already know how much metadata to expect,
it's safer to do this:

``mydata = get_data('some_tplot_variable')``

then reference ``mydata.times``, ``mydata.y``, ``mydata.v``, etc.

In some cases, due to the internal represenation of tplot variables as xarray and pandas objects,
the arrays returned by get_data may be read-only views of pandas indexes or other parts of the data
structure.  If pandas-3.0.0 or above is installed in the PySPEDAS environment,
the time and data arrays returned by get_data should always be writeable, but the v, v1`, v2 (etc) elements might be read-only.
In the (somewhat rare) case where you need to modify the returned arrays, you can specify ``ensure_writeable=True``
in the get_data call. In this case, get_data will return read-write copies of the arrays, rather than read-only
views.  The default setting is ``ensure_writeable=False``, to avoid unnecessary copies and save memory.


.. autofunction:: pyspedas.store_data
.. autofunction:: pyspedas.tplot_names
.. autofunction:: pyspedas.tnames
.. autofunction:: pyspedas.join_vec
.. autofunction:: pyspedas.split_vec
.. autofunction:: pyspedas.del_data
.. autofunction:: pyspedas.data_exists
.. autofunction:: pyspedas.get_timespan
.. autofunction:: pyspedas.tres
.. autofunction:: pyspedas.get_ylimits
.. autofunction:: pyspedas.replace_data
.. autofunction:: pyspedas.replace_metadata
.. autofunction:: pyspedas.tplot_copy
.. autofunction:: pyspedas.tplot_rename
.. autofunction:: pyspedas.tplot_wildcard_expand

Tplot Variable Metadata Getters/Setters
----------------------------------------

Some PySPEDAS routines (for example, coordinate transforms and magnetic field models)
need access to certain metadata to operate properly.  When loading from external data sources,
this is often taken care of automatically, but if your code needs to create its own tplot variables
or inspect metadata for input variables, these routines can help.

For a vector containing latitude, longitude and radius, the three components
can have different units. Use ``per_component=True`` to read them in order.
Without this option, ``get_units`` keeps returning a string for plot labels.
For example, given a three-column variable named ``position``:

.. code-block:: python

    pyspedas.set_units("position", ["deg", "deg", "km"])
    units = pyspedas.get_units("position", per_component=True)
    # units[2] is "km"

``cdf_to_tplot`` also reads component units from CDF ``UNITS`` or ``UNIT_PTR``.
Use ``split_vec`` to work with each component in its own unit.
Setting a single unit replaces any previous component units without
rescaling the data.

.. autofunction:: pyspedas.get_coords
.. autofunction:: pyspedas.set_coords
.. autofunction:: pyspedas.rotmat_set_coords
.. autofunction:: pyspedas.rotmat_get_coords
.. autofunction:: pyspedas.get_units
.. autofunction:: pyspedas.set_units

Arithmetic
----------
.. autofunction:: pyspedas.add
.. autofunction:: pyspedas.subtract
.. autofunction:: pyspedas.multiply
.. autofunction:: pyspedas.divide

.. autofunction:: pyspedas.add_across
.. autofunction:: pyspedas.avg_data

   For one-minute averages, use ``pyspedas.avg_data("signal", res=60)``.
   Each timestamp marks the center of a minute, even when the sampling
   rate changes. To group consecutive samples instead, use
   ``pyspedas.avg_data("signal", width=69, median=True)``. This takes the
   median of each group of 69 timestamps and the median of the non-NaN
   values in each component. A group can span a gap in the observations.

   .. list-table::
      :header-rows: 1

      * - Behavior
        - ``res``
        - ``width``
      * - Ignores NaN data when averaging values
        - Yes
        - Yes
      * - Retains NaN samples when defining windows
        - Yes
        - Yes
      * - Output timestamp
        - Fixed bin midpoint
        - Mean or median of sample timestamps
      * - All-NaN window
        - NaN
        - NaN
      * - Creates bins during missing observations
        - Yes
        - No

   **The important distinction is that res calculates output timestamps
   independently of both the data values and the distribution of samples
   within each bin.**

.. autofunction:: pyspedas.derive
.. autofunction:: pyspedas.deriv_data
.. autofunction:: pyspedas.tkm2re
.. autofunction:: pyspedas.avg_res_data
.. autofunction:: pyspedas.subtract_average
.. autofunction:: pyspedas.subtract_median

Matrix/Vector Operations
-------------------------
.. autofunction:: pyspedas.tdotp
.. autofunction:: pyspedas.tcrossp
.. autofunction:: pyspedas.tnormalize
.. autofunction:: pyspedas.tvector_rotate
.. autofunction:: pyspedas.tvectot


Data Cleanup Operations
------------------------

.. autofunction:: pyspedas.clean_spikes
.. autofunction:: pyspedas.clip
.. autofunction:: pyspedas.crop
.. autofunction:: pyspedas.time_clip
.. autofunction:: pyspedas.deflag
.. autofunction:: pyspedas.degap
.. autofunction:: pyspedas.makegap
.. autofunction:: pyspedas.tsmooth

Interpolation Tools
--------------------

See :doc:`interpolation` for time-series interpolation, gap limits, rotation
interpolation, and the existing interpolation utilities.


Wave, Polarization, Power Spectrum operations
---------------------------------------------
.. autofunction:: pyspedas.dpwrspc
.. autofunction:: pyspedas.twavpol
.. autofunction:: pyspedas.pwr_spec
.. autofunction:: pyspedas.pwrspc
.. autofunction:: pyspedas.tpwrspc
.. autofunction:: pyspedas.tdpwrspc
.. autofunction:: pyspedas.spec_mult

Download utilities
-------------------

.. autofunction:: pyspedas.download
.. autofunction:: pyspedas.download_ftp
.. autofunction:: pyspedas.dailynames

Per-identity version selection
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
``download(last_version=True, versioned_regex=pattern)`` chooses one filename
per logical identity for HTTP, S3/fsspec and offline cache searches. Without
``versioned_regex``, ``last_version=True`` keeps its existing behavior of choosing
one lexicographically last match overall. With ``last_version=False``, all
matches are returned and ``versioned_regex`` is ignored.

``last_version_per_identity()`` implements the selection as a string-only helper.
A caller supplies a regex with a named ``identity`` group; an optional ``version``
group is accepted for future use. The regex fully matches basenames and the
helper returns the original paths or URLs. All candidates belong to one known
directory. No files are read and no network access is performed.

For example, to preserve every timestamp while choosing one version per file::

    files = pyspedas.download(
        remote_path="https://example.org/data/",
        remote_file="product_*_v??.cdf",
        last_version=True,
        versioned_regex=r"(?P<identity>product_\d{8})_v(?P<version>\d{2})\.cdf",
    )

Selection is deliberately lexicographic: ``v2.9.0`` sorts after ``v2.10.0``.
Callers must account for their naming convention. Invalid regexes, missing or
nonparticipating identity groups, and unmatched filenames raise explicit errors.

.. autofunction:: pyspedas.utilities.last_version_per_identity.last_version_per_identity

.. autofunction:: pyspedas.load_leap_table

File Format Readers/Writers
----------------------------

.. autofunction:: pyspedas.tplot_ascii
.. autofunction:: pyspedas.tplot_save
.. autofunction:: pyspedas.cdf_to_tplot
.. autofunction:: pyspedas.netcdf_to_tplot
.. autofunction:: pyspedas.sts_to_tplot
.. autofunction:: pyspedas.tplot_restore

Miscellaneous utilities
------------------------

.. autofunction:: pyspedas.find_datasets
.. autofunction:: pyspedas.find_ip_address
.. autofunction:: pyspedas.is_gzip
.. autofunction:: pyspedas.libs
.. autofunction:: pyspedas.wildcard_expand
.. autofunction:: pyspedas.mpause_2
.. autofunction:: pyspedas.mpause_t96



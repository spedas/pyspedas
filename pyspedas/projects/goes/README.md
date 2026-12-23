# GOES

Load GOES space environment data with `pyspedas.projects.goes`.
There are **two science file formats**: the original netCDF format and the
newer GOES-R format (also netCDF).

## Choose the data files

| Satellites | Files | Supported instrument loaders | How to select |
| --- | --- | --- | --- |
| GOES-15 and earlier | Original netCDF | `fgm`, `eps`, `epead`, `maged`, `magpd`, `hepad`, `xrs` | Default: `goes_r=False` |
| GOES-8–15 | Reprocessed data in GOES-R format | `mag` (high resolution only), `xrs` | Set `goes_r=True` |
| GOES-16 and later | GOES-R format, level 2 | `mag`, `xrs`, `euvs`, `mpsh`, `sgps` | Selected automatically by `probe`; no flag needed |
| GOES-16 and later | GOES-R format, level 1 | `mag`, `xrs`, `euvs`, `mpsh`, `sgps` | Set `level='l1'` |

For GOES-15 and earlier, original and reprocessed files are separate datasets.
Reprocessed coverage is limited to GOES-8–15 MAG and XRS; it does not include
the older particle instruments. Use **`fgm` for original magnetometer files**
and **`mag` for GOES-R-format magnetometer files**. 

Location for original netCDF files:
https://www.ncei.noaa.gov/data/goes-space-environment-monitor/access/

For GOES-16 through 19, MAG, MPSH and SGPS use
[NOAA's public S3 archive](https://archive.data.noaa.gov/satellite-spaceweather#GOES-R/).
XRS and EUVS continue to use the
[NGDC archive](https://data.ngdc.noaa.gov/platforms/solar-space-observing-satellites/goes/).

Location for reprocessed netCDF files for GOES8-15, in GOES-R file format:
https://www.ncei.noaa.gov/data/goes-space-environment-monitor/access/science/

Instrument and date availability varies by satellite. In the original archive,
`eps` is for GOES-8–12; `epead`, `maged`, and `magpd` are for GOES-13–15.
The loader names refer to magnetometers (`fgm`, `mag`), X-ray and extreme
ultraviolet sensors (`xrs`, `euvs`), and particle instruments (`eps`, `epead`,
`maged`, `magpd`, `hepad`, `mpsh`, `sgps`).

## Loading examples

Specify the satellite and time range explicitly. Each instrument function is
a shortcut for `goes.load(instrument="...")` and returns the created tplot
variable names.

```python
from pyspedas.projects import goes
from pyspedas import tplot

# Original netCDF: GOES-15 magnetometer, 1-minute averages
names = goes.fgm(probe="15", trange=["2013-11-05", "2013-11-06"], datatype="1min")
tplot("g15_fgm_BX_1")

# Reprocessed GOES-13 magnetometer in GOES-R format
names = goes.mag(probe="13", trange=["2015-01-01", "2015-01-02"], goes_r=True, datatype="hi")
tplot("g13_mag_b_gsm")

# Reprocessed GOES-13 XRS in GOES-R format, 1-minute averages
names = goes.xrs(probe="13", trange=["2015-01-20", "2015-01-21"], goes_r=True, datatype="1min")

# GOES-18: GOES-R format is selected automatically for probes 16+
names = goes.mag(probe="18", trange=["2023-01-01", "2023-01-02"], datatype="1min")
tplot(["g18_mag_b_gsm", "g18_mag_b_total"])
```

## GOES-R cloud downloads

For GOES-16 through 19 MAG, MPSH and SGPS, both Level 1b and Level 2 use
the latest matching file per day. No AWS account or additional packages are
needed. Both archives use the same local files, so `no_update=True` works
with previously downloaded data.

```python
from pyspedas.projects import goes

files = goes.mag(probe=19, trange=["2026-12-01", "2026-12-02"], downloadonly=True)
```

Use `cloud_download` on a loader call to override the GOES configuration.
It corresponds to `source.cloud_download` in IDL SPEDAS `goesr_load_data`.

| Value | Source for these products |
| --- | --- |
| `None` (default) | Follow GOES `CONFIG["cloud_download"]`. Automatic selection uses 2 with NOAA's default URL and 0 with a custom `remote_goes_r` mirror. |
| `0` | Use the original server. |
| `1` | Try the original server first and check S3 for each missing file. |
| `2` | Use only S3. |

The GOES settings `cloud_type`, `cloud_url` and `cloud_dir` specify the
provider (`aws`), public bucket URL and prefix (`GOES-R/`). The
`force_download` flag controls whether to refresh a cached file.

## Levels and resolution

GOES-R-format data default to **Level 2** (`level="l2"`). For GOES-16 and later,
choose the L2 resolution with `datatype`:

| Instrument | Resolution choices |
| --- | --- |
| `mag` | `"1min"` or `"hi"` (0.1 seconds) |
| `xrs` | `"1min"` or `"hi"` (1 second) |
| `euvs` | `"1min"` or `"low"` (1 day) |
| `mpsh`, `sgps` | `"1min"` or `"5min"` |

Reprocessed GOES-8–15 MAG always loads high-resolution data; XRS offers
`"1min"` averages or `"hi"` unaveraged data. For original netCDF files, choices
depend on the instrument and satellite: `"1min"`, `"5min"`, or `"full"` where
available (`fgm` also accepts `"512ms"`). EPS has averaged data only, and the
MAGPD loader offers `"1min"` or `"full"`. These keywords are not interchangeable
across instruments.

**Level 1b** is supported for GOES-16–19 with `mag`, `xrs`, `euvs`, `mpsh`, and
`sgps`. Select it with `level="l1"`; data use their native cadence, so `datatype`
does not select a resolution. Set `get_support_data=True` for auxiliary variables.

```python
names = goes.xrs(probe="16", trange=["2025-01-01", "2025-01-02"], level="l1")
tplot("g16_xrs_irradiance_xrsa1")
```

By default, variable names start with `g<probe>_<instrument>_`, and data are
clipped to `trange` (`time_clip=True`). Use `suffix` to distinguish repeated
loads, `downloadonly=True` to return filenames, or `no_update=True` to use only
cached files. Orbit data are loaded separately with `goes.orbit(...)` from SPDF
CDF files.

For Level 1b science loads, `get_support_data=False` (the default) selects the
primary science variables. Set `get_support_data=True` to also load available
auxiliary variables, such as quality flags and instrument temperatures. This
keyword has no effect on Level 2 or original netCDF science loads.

## X-ray flare class annotations

Use `goes.add_goes_xray_annotations()` to add A/B/C/M/X labels and dashed
horizontal flux boundaries to an XRS panel. The scale refers to the **1-8
Angstrom channel** (`xrsb_flux` for GOES-R), with irradiance in **W/m²**. Pass
the desired panel explicitly; do not pass every variable returned by `xrs()`.
Names and units are not checked, and no data conversion is performed.

```python
from pyspedas import tplot
from pyspedas.projects import goes

goes.xrs(probe="18", trange=["2023-01-01", "2023-01-02"])
goes.add_goes_xray_annotations("g18_xrs_xrsb_flux", yrange=[1e-8, 1e-3])
tplot("g18_xrs_xrsb_flux")
```

Alternatively, load the data and annotate a combined panel. Component
decorations also appear when overplotted, so apply the helper once to the
combined panel:

```python
from pyspedas import store_data, tplot
from pyspedas.projects import goes

# Show both wavelength channels together, with one class scale for XRS-B.
goes.xrs(probe="18", trange=["2023-01-01", "2023-01-02"])
store_data("combined_xrs", data=["g18_xrs_xrsa_flux", "g18_xrs_xrsb_flux"])
goes.add_goes_xray_annotations("combined_xrs", yrange=[1e-8, 1e-3])
tplot("combined_xrs")
```

The helper accepts names, lists and wildcards, enables logarithmic y scaling,
and returns the annotated names. Without `yrange`, the current limits are
preserved; labels outside the visible range are clipped. Use `color` and
`fontsize` to style the decorations. Existing annotations and bars are retained,
and repeated calls replace only this helper's decorations. For separate left
and right y axes, the class scale uses the left axis.

The thresholds are A: `1e-8`, B: `1e-7`, C: `1e-6`, M: `1e-5`, and X:
`1e-4` W/m². The line at `1e-3` marks X10, not an upper limit on X-class
flares. See the [NOAA flare classification](https://www.swpc.noaa.gov/phenomena/solar-flares-radio-blackouts)
and [GOES X-ray plots](https://www.swpc.noaa.gov/products/goes-x-ray-flux).

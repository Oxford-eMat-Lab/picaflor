"""Standard solar spectra at any wavelength resolution.

The package holds the ASTM G173-03 reference spectra (derived from SMARTS v. 2.9.2) at their own resolution: 2002
wavelengths from 280 to 4000 nm, in steps of 0.5 nm to 400 nm, 1 nm to 1700 nm and 5 nm beyond; the global spectrum on
the 37° tilted surface (AM1.5G, 1000.4 W/m² as distributed), the direct + circumsolar one (AM1.5D, 900.1 W/m²) and
the extraterrestrial one. The functions here put them on any wavelength grid by integrating the spectral irradiance over
each bin (linear between the table's points), so that a coarser or finer grid holds the same power:

* :func:`astm_g173`: the table itself (nm, W m⁻² nm⁻¹);
* :func:`standard_table`: a spectrum table for a device (:meth:`picaflor.device.PC3DDevice.with_spectrum`, which also
  takes the names ``"AM1.5G"`` and ``"AM1.5D"`` directly);
* :func:`photon_flux`: the photon flux of each bin of a wavelength grid (cm⁻² s⁻¹), for optics that take a grid and a
  flux (:mod:`picaflor.pvk.optics`);
* :func:`power`: the irradiance between two wavelengths (W/m²);
* :func:`incident_power`: the power of the whole spectrum (W/m²), to which a device's efficiency is referred
  (:attr:`picaflor.device.PC3DDevice.incident_power`).

The named global and direct spectra are used at their nominal powers, 1000 W/m² (standard test conditions) and
900 W/m²: :func:`spectrum` scales the table by the nominal power over its integral (1000/1000.370656 and
900/900.139329), so that photon flux and power agree with the reference power of the efficiency. The extraterrestrial spectrum is used as distributed (1347.93 W/m²). :func:`astm_g173` gives
the three as distributed.

The default spectrum table of a device is PC3D's (59 wavelengths, 310 to 4000 nm, 1000 W/m², "AM1.5g-type") and is not
changed by this module. The bins of a grid run from half-way to the neighbouring wavelength on each side (the outer
bins as wide outside as inside), as in :func:`picaflor.data.spectrum_table`.
"""
from __future__ import annotations

import numpy as np

from .data import spectrum_table

__all__ = ["astm_g173", "spectrum", "standard_table", "photon_flux", "power", "incident_power", "bin_edges", "grid",
           "SPECTRA", "NOMINAL"]

#: accepted names (case and spaces ignored) and the column of the table
SPECTRA = {"global": 2, "am1.5g": 2, "am15g": 2, "astmg173": 2, "g173": 2, "direct": 3, "am1.5d": 3, "am15d": 3,
           "extraterrestrial": 1}
#: nominal power (W/m²) of a named spectrum, by its column of the table: the global spectrum at the 1000 W/m² of
#: standard test conditions, the direct one at 900 W/m²; the extraterrestrial one has
#: none and is used at its integral
NOMINAL = {2: 1000.0, 3: 900.0}
_HC_J_NM = 6.62607015e-34 * 2.99792458e8 * 1e9        # h c in J nm (exact SI values)
_CACHE = {}


def _column(which):
    key = str(which).lower().replace(" ", "").replace("-", "").replace("_", "")
    if key not in SPECTRA:
        raise ValueError(f"spectrum {which!r}: one of 'AM1.5G' ('global', 'ASTM G173'), 'AM1.5D' ('direct'), "
                         "'extraterrestrial'")
    return SPECTRA[key]


def is_name(which):
    """True if ``which`` is a text that names one of the spectra."""
    if not isinstance(which, str):
        return False
    try:
        _column(which)
    except ValueError:
        return False
    return True


def astm_g173(which="global"):
    """(wavelengths in nm, spectral irradiance in W m⁻² nm⁻¹) of the ASTM G173-03 table: ``which`` = "global" (also
    "AM1.5G"; 37° tilted surface), "direct" ("AM1.5D"; direct + circumsolar) or "extraterrestrial". Copies."""
    if "table" not in _CACHE:
        from ._astm_g173 import TABLE
        _CACHE["table"] = np.array(TABLE, dtype=float)
    t = _CACHE["table"]
    return t[:, 0].copy(), t[:, _column(which)].copy()


def _whole(which):
    """Integral of the table as distributed over all its wavelengths (W/m²), linear between its points."""
    key = ("whole", _column(which))
    if key not in _CACHE:
        lam, irr = astm_g173(which)
        _CACHE[key] = float(_integral(lam, irr, np.array([lam[0], lam[-1]]))[0])
    return _CACHE[key]


def spectrum(which="global"):
    """(wavelengths in nm, spectral irradiance in W m⁻² nm⁻¹) of the spectrum ``which`` as the package uses it: the
    global and direct spectra scaled to their nominal powers (:data:`NOMINAL`: the table times 1000/1000.370656 and
    900/900.139329), the extraterrestrial one as distributed. Copies."""
    lam, irr = astm_g173(which)
    col = _column(which)
    if col in NOMINAL:
        irr = irr * (NOMINAL[col] / _whole(which))
    return lam, irr


def incident_power(which="global", scale=1.0):
    """Power of the whole spectrum ``which`` (W/m²) times ``scale``: its nominal power (1000 W/m² global, 900 W/m²
    direct) or, for the extraterrestrial spectrum, its integral. The reference of a device's efficiency."""
    col = _column(which)
    p = NOMINAL[col] if col in NOMINAL else _whole(which)
    return p * float(scale)


def bin_edges(wavelengths_nm):
    """Edges of the bins of a wavelength grid (increasing, at least 3 values): half-way between neighbours, the first
    and last bins as wide on their outer side as on their inner side."""
    c = np.asarray(wavelengths_nm, float)
    if c.ndim != 1 or len(c) < 3 or np.any(np.diff(c) <= 0):
        raise ValueError("at least 3 increasing wavelengths")
    mid = 0.5 * (c[1:] + c[:-1])
    return np.concatenate([[c[0] - (mid[0] - c[0])], mid, [c[-1] + (c[-1] - mid[-1])]])


def grid(step, lambda_min=300.0, lambda_max=1200.0):
    """Centres of bins of width ``step`` (nm) that fill ``lambda_min`` to ``lambda_max`` (the last bin ends at or
    below ``lambda_max``)."""
    n = int(np.floor((float(lambda_max) - float(lambda_min)) / float(step) + 1e-9))
    if not (step > 0 and n >= 3):
        raise ValueError("grid: a positive step that gives at least 3 bins")
    return float(lambda_min) + float(step) * (np.arange(n) + 0.5)


def _integral(lam, val, edges):
    """Integrals over the bins of ``edges`` of the function linear between (lam, val), zero outside."""
    inside = np.clip(edges, lam[0], lam[-1])
    pts = np.unique(np.concatenate([lam, inside]))
    v = np.interp(pts, lam, val)
    cum = np.concatenate([[0.0], np.cumsum(0.5 * (v[1:] + v[:-1]) * np.diff(pts))])
    return np.diff(np.interp(inside, pts, cum))


def power(which="global", lambda_min=None, lambda_max=None):
    """Irradiance of the spectrum between two wavelengths (nm; default the whole table), W/m², as :func:`spectrum`
    gives it (the global and direct spectra at their nominal powers)."""
    lam, irr = spectrum(which)
    lo = lam[0] if lambda_min is None else float(lambda_min)
    hi = lam[-1] if lambda_max is None else float(lambda_max)
    return float(_integral(lam, irr, np.array([lo, hi]))[0])


def standard_table(step=None, wavelengths=None, which="global", lambda_min=300.0, lambda_max=1200.0, absorption=None,
                   filter=100.0, scale=1.0):
    """A device spectrum table of the standard spectrum ``which`` (rows: wavelength nm, power per bin W/m², absorption
    coefficient 1/cm, filter %), for :meth:`picaflor.device.PC3DDevice.with_spectrum`.

    The wavelengths are ``wavelengths`` (increasing, any spacing) or the centres of bins of width ``step`` (nm) from
    ``lambda_min`` to ``lambda_max``; the power of each row is the integral of the spectral irradiance over its bin,
    times ``scale``. ``absorption`` and ``filter`` as in :func:`picaflor.data.spectrum_table` (None: PC3D's silicon
    table). The spectrum is that of :func:`spectrum` (the global and direct ones at their nominal powers). The result is
    a :class:`picaflor.data.SpectrumTable` whose ``incident_power`` is :func:`incident_power` (``which``, ``scale``): the
    power of the whole spectrum, whatever the bins cover."""
    if (step is None) == (wavelengths is None):
        raise ValueError("standard_table: give either step or wavelengths")
    c = grid(step, lambda_min, lambda_max) if wavelengths is None else np.asarray(wavelengths, float)
    lam, irr = spectrum(which)
    return spectrum_table(lam, irr * float(scale), c, absorption=absorption, filter=filter,
                          incident_power=incident_power(which, scale))


def photon_flux(wavelengths_nm, which="global", scale=1.0):
    """Photon flux in each bin of a wavelength grid (nm, increasing), cm⁻² s⁻¹: the integral over the bin of the
    spectral photon flux E(λ) λ / (h c), taken linear between the table's points, of the spectrum as :func:`spectrum`
    gives it (the global and direct ones at their nominal powers). Bins as in :func:`bin_edges`."""
    lam, irr = spectrum(which)
    phi = irr * lam / _HC_J_NM * 1e-4                    # photons cm-2 s-1 nm-1
    return _integral(lam, phi, bin_edges(wavelengths_nm)) * float(scale)

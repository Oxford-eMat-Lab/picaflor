"""Optical generation by the transfer-matrix method.

Coherent transfer matrices at normal incidence (Pettersson, Roman and Inganäs, J. Appl. Phys. 86 (1999) 487) for a stack
of layers between a semi-infinite incidence medium of real index n_in and a semi-infinite exit medium n_out. With the
complex index ñ = n + ik of layer j and ξ_j = 2π ñ_j / λ, the interface matrix of j|k is (1/t_jk) [[1, r_jk], [r_jk, 1]],
r_jk = (ñ_j − ñ_k)/(ñ_j + ñ_k), t_jk = 2ñ_j/(ñ_j + ñ_k), and the layer matrix diag(e^(−iξd), e^(iξd)). The field in layer
j at the distance z from its first face, for a unit incident amplitude, is

    E_j(z) = E_j+ (e^(iξz) + r''_j e^(iξ(2d − z))),   E_j+ = S''_11 / (S'_11 S''_11 + S'_12 S''_21 e^(2iξd)),
    r''_j = S''_21 / S''_11,

with S' the product of the matrices before layer j and S'' that after it. The power absorbed per volume over the incident
intensity is ``Q_j(z) = α_j n_j |E_j(z)|² / n_in``, ``α_j = 4π k_j / λ``; the generation G(z) = Σ_λ Φ_λ Q(z, λ), Φ_λ the incident
photon flux of each wavelength bin. An incoherent superstrate (glass) is treated by intensities: with
R_ag, T_ag and R_ga, T_ga the Fresnel intensities of its outer face from outside and inside, P = exp(−4π k_g d_g / λ) one
pass through it and R_s the coherent stack's reflectance seen from it, the intensity reaching the stack is
T_ag P / (1 − R_s R_ga P²), which scales the coherent profile; R = R_ag + T_ag T_ga R_s P² / (1 − R_s R_ga P²). Not
covered: oblique incidence, generation in the transport layers (absorbed there, not converted). Measured optical
constants: :mod:`picaflor.pvk.materials`. Equations: :doc:`/perovskite/modelling/optics`."""
from dataclasses import dataclass
from typing import Any, Optional

import numpy as np

__all__ = ["OpticalLayer", "TransferMatrix", "tmm_generation", "am15_photon_flux", "hemispherical_reflectance",
           "EmissionShares", "emission_shares", "SubgapAbsorption", "subgap_absorption", "PVKSubgapAbsorptionWarning",
           "SUBGAP_MARGIN", "SUBGAP_FRACTION"]

H_PLANCK = 6.62607015e-34
C_LIGHT = 2.99792458e8
K_B_EV = 8.617333262e-5          # eV/K
Q_ELEMENTARY = 1.602176634e-19   # C

#: Absorption below the gap (limitation LP32): photons count as "below the gap" when their energy is more than this far
#: (eV) under the perovskite's gap E_c - E_v. A choice of the warning, not a physical parameter: about 4 kT at 300 K, so
#: that the band edge's own tail and a small difference between the electrical gap and the table's edge do not warn.
SUBGAP_MARGIN = 0.1
#: The share of the perovskite's generation that such photons may give before :class:`PVKSubgapAbsorptionWarning`
#: appears. A choice of the warning, not a physical parameter.
SUBGAP_FRACTION = 0.01


class PVKSubgapAbsorptionWarning(UserWarning):
    """An optical table gives the perovskite a marked absorption below its gap (limitation LP32). The module takes the
    table as given: nothing in the result is changed by the warning."""

    @property
    def limit(self):
        """The identifier of the limitation that the message names (``"LP32"``), or None."""
        from .limits import limit_of
        return limit_of(self)


@dataclass
class SubgapAbsorption:
    """The perovskite's absorption below its gap (:func:`subgap_absorption`): ``cutoff`` (nm), the wavelength of
    photons ``margin`` (eV) under the gap ``gap`` (eV); ``below`` and ``total`` (mA/cm2): q times the photons absorbed
    in the perovskite beyond the cut-off and in all (per junction area when the generation is); ``fraction``: their
    ratio."""
    gap: float
    margin: float
    cutoff: float
    below: float
    total: float

    @property
    def fraction(self):
        return self.below / self.total if self.total > 0 else 0.0


def subgap_absorption(generation, gap, margin=SUBGAP_MARGIN):
    """How much of a generation comes from photons more than ``margin`` (eV) below the gap ``gap`` (eV, the stack's
    E_c - E_v): a :class:`SubgapAbsorption`, or None for a generation that does not carry its spectrum (a function
    that was not made by :func:`tmm_generation` or :func:`picaflor.pvk.tandem.tandem_optics`). The optical tables are taken
    as given; this only reports what they imply (limitation LP32)."""
    lam = getattr(generation, "lam", None)
    spec = getattr(generation, "absorbed_spectrum", None)
    if lam is None or spec is None:
        return None
    lam, spec = np.asarray(lam, float), np.asarray(spec, float)
    if gap - margin <= 0:
        raise ValueError("subgap_absorption: the gap must exceed the margin")
    cutoff = H_PLANCK * C_LIGHT / (Q_ELEMENTARY * (gap - margin)) * 1e9
    k = 1e3 * Q_ELEMENTARY
    return SubgapAbsorption(gap=float(gap), margin=float(margin), cutoff=float(cutoff),
                            below=k * float(np.sum(spec[lam > cutoff])), total=k * float(np.sum(spec)))


def warn_subgap(generation, gap, name="the perovskite", stacklevel=3):
    """Give :class:`PVKSubgapAbsorptionWarning` when more than :data:`SUBGAP_FRACTION` of the generation comes from
    photons more than :data:`SUBGAP_MARGIN` below the gap. Returns the :class:`SubgapAbsorption` (None without a
    spectrum). Called by :class:`picaflor.pvk.PVKStack`."""
    import warnings
    from .limits import with_reference
    sa = subgap_absorption(generation, gap)
    if sa is not None and sa.fraction > SUBGAP_FRACTION:
        warnings.warn(with_reference(
            f"picaflor.pvk.optics: {100 * sa.fraction:.1f} % of the generation in {name} ({sa.below:.2f} of "
            f"{sa.total:.2f} mA/cm2) comes from photons beyond {sa.cutoff:.0f} nm, more than {sa.margin:g} eV below its "
            f"gap of {sa.gap:.3f} eV: the optical table absorbs there. The table is taken as given, so this light "
            "generates carriers in the perovskite and does not reach what lies behind it. If the absorption is not "
            "real (a floor of an ellipsometry fit), use a table without it", "LP32"),
            PVKSubgapAbsorptionWarning, stacklevel=stacklevel)
    return sa


@dataclass
class OpticalLayer:
    """A layer of the optical stack. ``thickness`` in cm; ``index``: a complex number, a function of the wavelength (nm)
    returning ñ = n + ik, or a table (wavelengths nm, n, k) interpolated linearly."""
    thickness: float
    index: Any
    name: Optional[str] = None

    def n(self, wavelengths):
        lam = np.asarray(wavelengths, float)
        ix = self.index
        if callable(ix):
            return np.asarray(ix(lam), complex) * np.ones_like(lam)
        if isinstance(ix, (tuple, list)) and len(ix) == 3:
            w, n, k = (np.asarray(q, float) for q in ix)
            return np.interp(lam, w, n) + 1j * np.interp(lam, w, k)
        return complex(ix) * np.ones_like(lam, dtype=complex)


def _medium(index, lam):
    """A medium's complex index at the wavelengths ``lam``: a number, a function of the wavelength (nm), a table
    (wavelengths nm, n, k) or an array of one value per wavelength of ``lam``."""
    if np.ndim(index) == 1 and len(index) == len(lam) and not callable(index):
        return np.asarray(index, complex)
    return np.asarray(OpticalLayer(0.0, index).n(lam), complex)


class TransferMatrix:
    """The coherent optics of ``layers`` (OpticalLayer, first met by the light first) at the given wavelengths (nm).
    ``n_out``: the exit medium's index, a number, a function of the wavelength (nm) or a table (wavelengths nm, n, k), as
    for a layer; with an absorbing exit medium (silicon under a top cell) T is the power that enters it."""

    def __init__(self, layers, wavelengths, n_in=1.0, n_out=1.0, superstrate=None, angle=0.0, polarisation=None,
                 kx=None):
        """``superstrate``: an OpticalLayer treated incoherently (a glass sheet) between the incidence medium n_in and
        the coherent ``layers``: by intensities, with its front reflection, its absorption both ways and
        the multiple reflections between its outer face and the coherent stack. R, T are then those of the whole;
        ``profile`` and ``absorption`` per incident intensity in n_in; ``A_superstrate`` the glass's absorption.
        ``angle``: the angle of incidence in n_in (degrees from the layers' normal; 0 by default), with
        ``polarisation`` "s", "p" or None for unpolarised light (the mean of the two); ``profile`` is then per unit
        depth along the normal. Not with a superstrate. ``kx``: in place of ``angle``, the in-plane index n_in sin(angle)
        (conserved through the layers), one value or one per wavelength, between 0 (exclusive) and the real part of n_in
        (inclusive); with it the angle may differ between wavelengths."""
        self.layers = list(layers)
        self.lam = np.atleast_1d(np.asarray(wavelengths, float))
        self.angle = float(angle)
        self.kx = None if kx is None else np.asarray(kx, float)
        self.polarisation = polarisation
        self._pair = None
        oblique = self.angle != 0.0 or self.kx is not None
        if oblique:
            if superstrate is not None:
                raise ValueError("TransferMatrix: an angle of incidence is not available with a superstrate")
            if self.kx is None and not (0.0 < self.angle < 90.0) or polarisation not in (None, "s", "p"):
                raise ValueError("TransferMatrix: angle between 0 and 90 degrees, polarisation 's', 'p' or None")
            if self.kx is not None and (np.any(self.kx <= 0.0) or self.angle != 0.0):
                raise ValueError("TransferMatrix: kx is positive, and given in place of angle")
            if polarisation is None:
                self._pair = tuple(TransferMatrix(layers, wavelengths, n_in=n_in, n_out=n_out, angle=angle, polarisation=q,
                                                  kx=kx) for q in ("s", "p"))
                a, b = self._pair
                self.n_out, self.nt, self.d, self.superstrate = a.n_out, a.nt, a.d, None
                self.R, self.T = 0.5 * (a.R + b.R), 0.5 * (a.T + b.T)
                self.scale = np.ones(len(self.lam))
                return
        self.n_out = _medium(n_out, self.lam)                       # the exit medium's index at every wavelength
        self.superstrate = superstrate
        nl = len(self.lam)
        spectral_in = callable(n_in) or np.ndim(n_in) > 0
        if spectral_in and superstrate is not None:
            raise ValueError("TransferMatrix: an incidence medium whose index depends on the wavelength is not available "
                             "with a superstrate")
        if spectral_in:                                              # its real part: the incidence medium is lossless
            n_spec = _medium(n_in, self.lam).real * np.ones(nl)
            n_in = 1.0
        self.n_air = complex(n_in)
        if superstrate is not None:
            n_first = np.asarray(superstrate.n(self.lam), complex) * np.ones(nl)   # the coherent part's incidence medium
        elif spectral_in:
            n_first = n_spec + 0j
        else:
            n_first = np.full(nl, complex(n_in))
        self.n_in = complex(n_in) if superstrate is None and not spectral_in else n_first
        L = len(self.layers)
        lam_cm = self.lam * 1e-7
        self.nt = np.array([n_first] + [ly.n(self.lam) for ly in self.layers] +
                           [self.n_out])                  # (L + 2, wavelengths)
        self.d = np.array([0.0] + [ly.thickness for ly in self.layers] + [0.0])
        self.xi = 2.0 * np.pi * self.nt / lam_cm                                   # 1/cm
        self.cs = None
        if oblique:
            # Snell's law with complex indices; the branch of the cosine that travels (or decays) forward
            s0 = n_first * np.sin(np.radians(self.angle)) if self.kx is None else self.kx * np.ones(nl) + 0j
            cs = np.sqrt(1.0 - (s0[None, :] / self.nt) ** 2 + 0j)
            nc = self.nt * cs
            back = np.where(np.abs(nc.imag) > 1e-12 * np.abs(nc), nc.imag < 0, nc.real < 0)
            self.cs = np.where(back, -cs, cs)
            self.xi = self.xi * self.cs
        # interface matrices I[j] between medium j and j + 1, layer matrices for j = 1 .. L
        nl = len(self.lam)
        I = np.zeros((L + 1, nl, 2, 2), complex)
        for j in range(L + 1):
            a, b = self.nt[j], self.nt[j + 1]
            if self.cs is None:
                r, t = (a - b) / (a + b), 2 * a / (a + b)
            elif self.polarisation == "s":
                ca, cb = self.cs[j], self.cs[j + 1]
                r, t = (a * ca - b * cb) / (a * ca + b * cb), 2 * a * ca / (a * ca + b * cb)
            else:
                ca, cb = self.cs[j], self.cs[j + 1]
                r, t = (b * ca - a * cb) / (b * ca + a * cb), 2 * a * ca / (b * ca + a * cb)
            I[j, :, 0, 0] = I[j, :, 1, 1] = 1.0 / t
            I[j, :, 0, 1] = I[j, :, 1, 0] = r / t
        Lm = np.zeros((L + 2, nl, 2, 2), complex)
        for j in range(1, L + 1):
            ph = self.xi[j] * self.d[j]
            Lm[j, :, 0, 0] = np.exp(-1j * ph)
            Lm[j, :, 1, 1] = np.exp(1j * ph)
        # S'_j = I_0 L_1 I_1 ... I_(j-1); S''_j = I_j L_(j+1) ... I_L
        eye = np.broadcast_to(np.eye(2, dtype=complex), (nl, 2, 2))
        Sp = [None] * (L + 2)
        Spp = [None] * (L + 2)
        acc = eye.copy()
        for j in range(1, L + 2):
            acc = acc @ I[j - 1]
            Sp[j] = acc.copy()
            if j <= L:
                acc = acc @ Lm[j]
        acc = eye.copy()
        for j in range(L, -1, -1):
            acc = I[j] @ acc
            Spp[j] = acc.copy()
            if j >= 1:
                acc = Lm[j] @ acc
        S = Sp[L + 1]
        self.r = S[:, 1, 0] / S[:, 0, 0]
        self.t = 1.0 / S[:, 0, 0]
        nfr = n_first.real
        self.R = np.abs(self.r) ** 2
        if self.cs is None:
            self.T = (self.n_out.real / nfr) * np.abs(self.t) ** 2
        elif self.polarisation == "s":
            self.T = (self.n_out * self.cs[-1]).real / (n_first * self.cs[0]).real * np.abs(self.t) ** 2
        else:
            self.T = (self.n_out * np.conj(self.cs[-1])).real / (n_first * np.conj(self.cs[0])).real * np.abs(self.t) ** 2
        self._Sp, self._Spp = Sp, Spp
        self.scale = np.ones(nl)                                    # intensity reaching the coherent stack per incident
        if superstrate is not None:
            a, g = np.full(nl, self.n_air), n_first
            R_ag, T_ag = np.abs((a - g) / (a + g)) ** 2, np.abs(2 * a / (a + g)) ** 2 * g.real / a.real
            R_ga, T_ga = np.abs((g - a) / (g + a)) ** 2, np.abs(2 * g / (g + a)) ** 2 * a.real / g.real
            P = np.exp(-4.0 * np.pi * g.imag * superstrate.thickness / lam_cm)   # one pass through the glass
            Rs, Ts = self.R, self.T                                  # the coherent stack seen from the glass
            den = 1.0 - Rs * R_ga * P * P
            self.scale = T_ag * P / den
            self.R = R_ag + T_ag * T_ga * Rs * P * P / den
            self.T = self.scale * Ts
            self.R_stack, self.T_stack = Rs, Ts

    @property
    def A_superstrate(self):
        """The superstrate's absorption: the rest of the power balance, 1 − R − T − Σ_j A_j (as tmm's inc_tmm closes
        it; in an absorbing incidence medium the incident and reflected waves' cross term makes 1 − R_s differ from the
        power entering the stack by about k_g / n_g, 1e-6 for soda-lime glass, so the intensity series alone does not
        close the balance)."""
        if self.superstrate is None:
            return np.zeros(len(self.lam))
        return 1.0 - self.R - self.T - sum(self.absorption(j, points=256) for j in range(1, len(self.layers) + 1))

    def waves(self, j, z):
        """The forward and the backward wave amplitude in layer j (1 .. L) at z (cm) from its first face, each
        (wavelengths, z) complex."""
        if self._pair is not None:
            raise ValueError("TransferMatrix: unpolarised light at an angle has no single field; ask one polarisation")
        z = np.atleast_1d(np.asarray(z, float))
        Sp, Spp = self._Sp[j], self._Spp[j]
        xi, d = self.xi[j][:, None], self.d[j]
        Ep = Spp[:, 0, 0] / (Sp[:, 0, 0] * Spp[:, 0, 0] + Sp[:, 0, 1] * Spp[:, 1, 0] * np.exp(2j * self.xi[j] * d))
        rpp = Spp[:, 1, 0] / Spp[:, 0, 0]
        return Ep[:, None] * np.exp(1j * xi * z[None, :]), (Ep * rpp)[:, None] * np.exp(1j * xi * (2 * d - z[None, :]))

    def field(self, j, z):
        """E_j(z) for layer j (1 .. L), z (cm) from its first face: (wavelengths, z) complex (the sum of the two
        waves: the field itself for normal incidence and for s polarisation)."""
        z = np.atleast_1d(np.asarray(z, float))
        Sp, Spp = self._Sp[j], self._Spp[j]
        xi, d = self.xi[j][:, None], self.d[j]
        Ep = Spp[:, 0, 0] / (Sp[:, 0, 0] * Spp[:, 0, 0] + Sp[:, 0, 1] * Spp[:, 1, 0] * np.exp(2j * self.xi[j] * d))
        rpp = Spp[:, 1, 0] / Spp[:, 0, 0]
        return Ep[:, None] * (np.exp(1j * xi * z[None, :]) + rpp[:, None] * np.exp(1j * xi * (2 * d - z[None, :])))

    def profile(self, j, z):
        """Absorbed power per volume over the incident intensity in layer j (1/cm): (wavelengths, z)."""
        if self._pair is not None:
            return 0.5 * (self._pair[0].profile(j, z) + self._pair[1].profile(j, z))
        if self.cs is not None:
            # per unit depth along the layers' normal (Byrnes, arXiv:1603.02720, the position-resolved absorption)
            n, c, kz = self.nt[j][:, None], self.cs[j][:, None], self.xi[j][:, None]
            Ef, Eb = self.waves(j, z)
            if self.polarisation == "s":
                return (n * c * kz).imag * np.abs(Ef + Eb) ** 2 / (self.nt[0] * self.cs[0]).real[:, None]
            return ((n * np.conj(c) * (kz * np.abs(Ef - Eb) ** 2 - np.conj(kz) * np.abs(Ef + Eb) ** 2)).imag
                    / (self.nt[0] * np.conj(self.cs[0])).real[:, None])
        lam_cm = self.lam * 1e-7
        n = self.nt[j]
        alpha = 4.0 * np.pi * n.imag / lam_cm
        return (self.scale * alpha * n.real / self.nt[0].real)[:, None] * np.abs(self.field(j, z)) ** 2

    def absorption(self, j, points=64):
        """The fraction of the incident power absorbed in layer j (Gauss-Legendre over its thickness)."""
        x, w = np.polynomial.legendre.leggauss(points)
        d = self.d[j]
        z = 0.5 * d * (x + 1.0)
        return 0.5 * d * self.profile(j, z) @ w


def am15_photon_flux(wavelengths=None, spectrum=None):
    """Photon flux per wavelength bin (cm-2 s-1). ``spectrum`` None: PC3D's AM1.5 table (``picaflor.data``: power per
    bin at its wavelengths), at the table's wavelengths (default) or the bins' power at the given ones by linear
    interpolation of the power per bin (right only for a grid of about the table's spacing). ``spectrum`` "AM1.5G",
    "AM1.5D" or "extraterrestrial": the ASTM G173-03 spectrum (:mod:`picaflor.spectra`) integrated over each bin of
    ``wavelengths`` (any spacing; the bins run half-way to the neighbouring wavelengths), so that the photon flux
    between two wavelengths does not depend on the grid."""
    if spectrum is not None:
        from ..spectra import photon_flux
        if wavelengths is None:
            raise ValueError("am15_photon_flux: a standard spectrum needs the wavelengths")
        w = np.asarray(wavelengths, float)
        return w, photon_flux(w, spectrum)
    from ..data import DEFAULT_LAMBDA_NM, DEFAULT_POWER_W_PER_M2
    lam = np.asarray(DEFAULT_LAMBDA_NM, float)
    P = np.asarray(DEFAULT_POWER_W_PER_M2, float) * 1e-4                     # W/cm2 per bin
    if wavelengths is not None:
        w = np.asarray(wavelengths, float)
        P = np.interp(w, lam, P)
        lam = w
    return lam, P / (H_PLANCK * C_LIGHT / (lam * 1e-9))


def tmm_generation(layers, absorber, wavelengths, photon_flux, n_in=1.0, n_out=1.0, through="ETL", superstrate=None):
    """G(z) (cm-3 s-1) of the absorbing layer ``absorber`` (its index in ``layers``, listed from the ETL side to the HTL
    side) on the perovskite's coordinate z (0 at the ETL interface), for the light through the ETL (``layers`` as given)
    or the HTL (``layers`` reversed, n_in and n_out the media on the HTL and ETL side). Returns a function of z for
    ``PVKStackDevice.generation``; its attribute ``matrix`` holds the TransferMatrix. ``superstrate``: an incoherent
    OpticalLayer on the side the light comes from (glass)."""
    if through not in ("ETL", "HTL"):
        raise ValueError("tmm_generation: through must be 'ETL' or 'HTL'")
    lay = list(layers)
    k = absorber
    if through == "HTL":
        lay = lay[::-1]
        k = len(lay) - 1 - absorber
    tm = TransferMatrix(lay, wavelengths, n_in=n_in, n_out=n_out, superstrate=superstrate)
    phi = np.asarray(photon_flux, float)
    d = layers[absorber].thickness

    def G(z):
        z = np.asarray(z, float)
        zz = z if through == "ETL" else d - z
        vals = phi @ tm.profile(k + 1, zz.ravel())
        return vals.reshape(zz.shape) if zz.ndim else float(vals[0])
    G.matrix = tm
    G.layer, G.through = k + 1, through                                     # the absorber among the matrix's layers
    G.absorbed = float(phi @ tm.absorption(k + 1))                          # photons absorbed per cm2 and s
    G.lam, G.absorbed_spectrum = tm.lam, phi * tm.absorption(k + 1)         # the same per wavelength (LP32)
    return G


# ---------------------------------------------------------------------------------------------- light from inside
def _defined_range(media, lo=280.0, hi=2500.0, step=1.0):
    """The wavelengths (nm) on a grid of ``step`` where every medium (an OpticalLayer, a function of the wavelength or a
    number) has an index: the longest run of grid points inside every table."""
    grid = np.arange(lo, hi + 0.5 * step, step)
    ok = np.ones(len(grid), bool)
    for m in media:
        ly = m if isinstance(m, OpticalLayer) else OpticalLayer(0.0, m)
        try:
            ly.n(grid)
            continue
        except ValueError:
            pass
        for i, w in enumerate(grid):
            if ok[i]:
                try:
                    ly.n(np.array([w]))
                except ValueError:
                    ok[i] = False
    if not ok.any():
        raise ValueError("the optical tables share no wavelength")
    edges = np.flatnonzero(np.diff(np.r_[0, ok.astype(int), 0]))
    runs = list(zip(edges[::2], edges[1::2]))
    a, b = max(runs, key=lambda r: r[1] - r[0])
    return grid[a:b]


def _kx_nodes(breaks, n_max, points):
    """Nodes and weights of int_0^{n_max} f(s) ds (one row per wavelength), on panels between the sorted breakpoints
    (the media's real indices below n_max: the critical in-plane indices). On a panel [a, b] the variable is the cosine
    c = sqrt(1 - (s/b)^2) of the medium whose index is b, from 0 to c_a = sqrt(1 - (a/b)^2), mapped as
    c = c_a sin^2(pi t / 2) with Gauss-Legendre in t: graded towards grazing (c -> 0), where the absorption of a weakly
    absorbing layer changes over a small range of c, and clustered at the other end, where the next medium's critical
    angle gives an inverse square root. ``breaks``: (k, wavelengths), ``n_max``: (wavelengths,). Returns (s, w), each
    (nodes, wavelengths)."""
    n_max = np.asarray(n_max, float)
    b = np.clip(np.asarray(breaks, float).reshape(-1, len(n_max)), 0.0, n_max)
    edges = np.sort(np.vstack([np.zeros(len(n_max)), b, n_max]), axis=0)
    x, w = np.polynomial.legendre.leggauss(int(points))
    t = 0.5 * (x + 1.0)
    S, W = [], []
    for lo, hi in zip(edges[:-1], edges[1:]):
        ok = hi > lo
        hb = np.where(ok, hi, 1.0)
        ca = np.where(ok, np.sqrt(np.maximum(1.0 - (lo / hb) ** 2, 0.0)), 0.0)
        for ti, wi in zip(t, w):
            c = ca * np.sin(0.5 * np.pi * ti) ** 2
            dcdt = ca * 0.5 * np.pi * np.sin(np.pi * ti)
            si = hb * np.sqrt(1.0 - c * c)
            # ds = b^2 c dc / s; a node at the critical index itself (c below 1e-7: weight below 1e-14) is dropped
            ok_i = ok & (c > 1e-7)
            si = np.where(ok_i, si, hb * (1.0 - 1e-6))
            wgt = np.where(ok_i, 0.5 * wi * hb * hb * c * dcdt / np.maximum(si, 1e-300), 0.0)
            S.append(np.where(ok, si, 0.5 * hb))
            W.append(wgt)
    S, W = np.array(S), np.array(W)
    keep = (W > 0).any(axis=1)
    return S[keep], W[keep]


def _breaks(media_indices, lam):
    """The real parts of the media's indices at the wavelengths: the critical in-plane indices (k, wavelengths)."""
    return np.array([_medium(m.n(lam) if isinstance(m, OpticalLayer) else m, lam).real for m in media_indices])


def hemispherical_reflectance(layers, wavelengths, n_in, n_out=1.0, points=96):
    """R averaged over a Lambertian (cosine-weighted) hemisphere of incidence in the lossless medium n_in:
    2 int_0^1 R(mu) mu d mu = (2 / n_in^2) int_0^{n_in} R(s) s ds, s = n_in sin(angle) the in-plane index, integrated on
    panels between the media's real indices (``points`` Gauss-Legendre nodes each; unpolarised)."""
    lam = np.atleast_1d(np.asarray(wavelengths, float))
    nin = _medium(n_in, lam).real
    s, w = _kx_nodes(_breaks(list(layers) + [n_out], lam), nin, points)
    out = np.zeros(len(lam))
    for si, wi in zip(s, w):
        si = np.maximum(si, 1e-9 * nin)
        out += wi * si * TransferMatrix(layers, lam, n_in=nin, n_out=n_out, kx=si).R
    return 2.0 * out / nin ** 2


@dataclass
class EmissionShares:
    """Where the radiative recombination of each depth of an absorbing layer goes (:func:`emission_shares`). ``z`` (cm)
    from the layer's face towards the medium above; ``below``, ``above``: the shares of the internal spontaneous
    emission at each z that leave into the medium below and above (after the glass: out of it); the rest is reabsorbed
    in the layer or absorbed in the others. ``lam`` (nm) and ``spectrum``: the internal emission spectrum per nm
    (normalised to a sum of 1 over the grid)."""
    z: np.ndarray
    below: np.ndarray
    above: np.ndarray
    lam: np.ndarray
    spectrum: np.ndarray
    temperature: float

    def mean(self, which="below"):
        """The share averaged over the layer's thickness (uniform emission)."""
        v = getattr(self, which)
        return float(np.trapezoid(v, self.z) / (self.z[-1] - self.z[0]))


def emission_shares(layers, absorber, temperature, n_below, n_above=1.0, superstrate=None, wavelengths=None, step=1.0,
                    points=32, depths=201, cut=1e-10, onset=None):
    """The shares of the spontaneous emission of the layer ``absorber`` (its index in ``layers``, listed from the medium
    above to the medium below) that leave into the medium below (``n_below``, lossless: its real part is used; a
    number, a function of the wavelength, a table or one value per wavelength) and above (``n_above``, a number, or the
    glass ``superstrate`` between the layers and air: incoherent).

    By reciprocity the photon flux emitted from depth z into an outer medium M is the absorption at z of light incident
    from M times M's black-body radiance n_M^2 L0(E), over its hemisphere; the internal emission per volume is
    4 pi n_r^2 alpha L0(E) (van Roosbroeck and Shockley), L0 ~ E^2 exp(-E/kT), alpha = 4 pi k / lambda and n_r the real
    part of the absorber's index. With s = n_M sin(angle), the in-plane index, n_M^2 cos dOmega = 2 pi s ds, so

        w_M(z) = int dE L0 2 pi int_0^{n_M} a_M(z; s) s ds  /  int dE L0 4 pi n_r^2 alpha,

    a_M the absorbed power per depth per incident power (unpolarised), integrated on panels between the media's real
    indices (critical angles; ``points`` nodes each). Waves that are evanescent in the absorber (s > n_r) are included:
    near an interface they carry emission into a denser medium. With glass, light emitted into it at s escapes with
    T_ga P and returns with R_ga P^2 (Fresnel at the glass-air face, per polarisation; P its one-pass transmission),
    and the stack passes T_s(s) of returning light to the medium below and reflects R_s(s): the share below gains
    e_g R_ga P^2 T_s / (1 - R_ga P^2 R_s), the share above is e_g T_ga P / (1 - R_ga P^2 R_s).
    ``wavelengths``: a grid (nm); default ``step`` nm over the range every table covers, where the emission is more than
    ``cut`` of its peak. Spectral sums are plain sums over the grid (uniform steps). ``onset`` (eV): band-to-band
    emission only at photon energies at or above it (the absorber's band gap; None: wherever the table absorbs, which
    lets an optical table's absorption below the gap emit)."""
    if not temperature > 0:
        raise ValueError("emission_shares: the temperature is positive (K)")
    lay = list(layers)
    L = len(lay)
    absl = lay[absorber]
    if wavelengths is None:
        media = lay + [n_below] + ([superstrate] if superstrate is not None else [n_above])
        lam = _defined_range(media, step=step)
    else:
        lam = np.atleast_1d(np.asarray(wavelengths, float))
    na = np.asarray(absl.n(lam), complex)
    alpha = 4.0 * np.pi * np.maximum(na.imag, 0.0) / (lam * 1e-7)
    E = H_PLANCK * C_LIGHT / (lam * 1e-9) / 1.602176634e-19                 # eV
    if onset is not None:
        alpha = np.where(E >= float(onset), alpha, 0.0)
    kT = K_B_EV * temperature
    pos = alpha > 0
    if not pos.any():
        raise ValueError("emission_shares: the absorbing layer has no absorption in the range of the optical tables")
    lnL0 = 2.0 * np.log(E) - (E - E.min()) / kT + np.log(E / lam)         # ln of L0 |dE/dlambda|, up to a constant
    lnS = np.where(pos, lnL0 + np.log(np.where(pos, alpha, 1.0)) + 2.0 * np.log(na.real), -np.inf)
    if wavelengths is None:
        keep = lnS >= lnS.max() + np.log(cut)
        lo, hi = np.flatnonzero(keep)[[0, -1]]
        sl = slice(lo, hi + 1)
        lam, na, alpha, lnL0, lnS = lam[sl], na[sl], alpha[sl], lnL0[sl], lnS[sl]
    top = lnS.max()
    L0 = np.exp(lnL0 - top)                                                # L0 per nm, on the scale of the spectrum
    spec = np.exp(lnS - top)                                               # n_r^2 alpha L0 per nm
    e_int = 4.0 * np.pi * float(spec.sum())
    d = absl.thickness
    z = np.linspace(0.0, d, int(depths))
    nb = _medium(n_below, lam).real
    glass = superstrate
    if glass is not None:
        ng_c = np.asarray(glass.n(lam), complex)
        front = ng_c.real
    else:
        front = _medium(n_above, lam).real
    up = lay[::-1]
    ku = L - 1 - absorber
    brk = _breaks(lay, lam)
    below = np.zeros(len(z))
    above = np.zeros(len(z))
    # into the medium below: light incident from below (the layers reversed); depth from the face below
    s_b, w_b = _kx_nodes(np.vstack([brk, front[None, :]]), nb, points)
    for si, wi in zip(s_b, w_b):
        tb = TransferMatrix(up, lam, n_in=nb, n_out=front, kx=si)
        below += 2.0 * np.pi * ((L0 * wi * si) @ tb.profile(ku + 1, d - z))
    # into the front medium (air or the glass)
    extra = [nb] + ([np.ones(len(lam))] if glass is not None else [])
    s_a, w_a = _kx_nodes(np.vstack([brk] + [x[None, :] for x in extra]), front, points)
    for si, wi in zip(s_a, w_a):
        if glass is None:
            ta = TransferMatrix(lay, lam, n_in=front, n_out=nb, kx=si)
            above += 2.0 * np.pi * ((L0 * wi * si) @ ta.profile(absorber + 1, z))
            continue
        mu_g = np.sqrt(np.maximum(1.0 - (si / front) ** 2, 0.0))
        P = np.exp(-4.0 * np.pi * ng_c.imag * glass.thickness / (lam * 1e-7) / np.maximum(mu_g, 1e-12))
        ca = np.sqrt(1.0 - si ** 2 + 0j)                                    # the cosine in air (imaginary beyond 1)
        for pol in ("s", "p"):
            tg = TransferMatrix(lay, lam, n_in=front, n_out=nb, kx=si, polarisation=pol)
            e_g = 0.5 * 2.0 * np.pi * (L0 * wi * si)[:, None] * tg.profile(absorber + 1, z)
            if pol == "s":
                r = (front * mu_g - ca) / (front * mu_g + ca)
            else:
                r = (mu_g - front * ca) / (mu_g + front * ca)
            R_ga = np.where(si >= 1.0, 1.0, np.abs(r) ** 2)
            den = 1.0 - R_ga * P * P * tg.R
            below += ((R_ga * P * P * tg.T / den)[:, None] * e_g).sum(axis=0)
            above += (((1.0 - R_ga) * P / den)[:, None] * e_g).sum(axis=0)
    return EmissionShares(z=z, below=below / e_int, above=above / e_int, lam=lam, spectrum=spec / spec.sum(),
                          temperature=float(temperature))

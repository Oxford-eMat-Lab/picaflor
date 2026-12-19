"""Fermi-Dirac statistics of electrons and holes for the stack solver (opt-in: ``PVKStackDevice.statistics``).

``n = Nc F_1/2(eta)``, ``F_1/2`` the normalised Fermi-Dirac integral ``(2/sqrt(pi)) int_0^inf t^(1/2) / (1 + exp(t - eta)) dt``
(Sze and Ng 2007, ch. 1). Evaluated by the construction of the surface add-on of picaflor (the module has its own copy and
imports nothing from the add-on): the series sum (-1)^(k+1) e^(k eta) / k^(3/2) for eta <= -4, Chebyshev interpolants on [-4, 0], [0, 6],
[6, 20], [20, 60] made at the first use from adaptive quadrature at the Chebyshev points, and the Sommerfeld expansion
above 60. Its derivative ``F_-1/2`` from the same pieces (term by term, the Chebyshev derivative). The inverse by Newton's
method from the approximation of Joyce and Dixon (Appl. Phys. Lett. 31 (1977) 354) below y = 8 and the degenerate
limit above.

``"fermi-dirac-bednarczyk"``: ``F_1/2`` by the approximation of Bednarczyk and Bednarczyk (Phys. Lett. A 64 (1978) 409) as
ChargeTransport.jl 1.11.0 writes it (``FermiDiracOneHalfBednarczyk``), for comparisons with that package.

With the logarithm of the density as the unknown, the solver needs the excess chemical potential
``mu(l) = eta - l``, ``l = ln(n / N)``, and ``dmu/dl = F_1/2(eta) / F_-1/2(eta) - 1`` (0 for Boltzmann statistics)."""
import math
from functools import lru_cache

import numpy as np

_SERIES_TERMS = 40
_CHEB = ((-4.0, 0.0, 48), (0.0, 6.0, 48), (6.0, 20.0, 48), (20.0, 60.0, 48))
STATISTICS = ("boltzmann", "fermi-dirac", "fermi-dirac-bednarczyk")


def fd_half_quad(eta):
    """``F_1/2(eta)`` by adaptive quadrature (scipy), for the interpolants and the tests."""
    from scipy.integrate import quad
    eta = float(eta)
    f = lambda t: math.sqrt(t) / (1.0 + math.exp(t - eta)) if t - eta < 700 else 0.0     # noqa: E731
    top = max(eta, 0.0) + 60.0
    pts = [eta] if 0 < eta < top else None
    v, _ = quad(f, 0.0, top, points=pts, limit=400, epsabs=0.0, epsrel=2e-14)
    return 2.0 / math.sqrt(math.pi) * v


@lru_cache(maxsize=None)
def _cheb():
    out = []
    for a, b, deg in _CHEB:
        k = np.arange(deg + 1)
        x = np.cos(np.pi * (k + 0.5) / (deg + 1))
        eta = 0.5 * (b - a) * x + 0.5 * (b + a)
        c = np.polynomial.chebyshev.chebfit(x, np.array([fd_half_quad(e) for e in eta]), deg)
        out.append((a, b, c, np.polynomial.chebyshev.chebder(c) * 2.0 / (b - a)))
    return tuple(out)


@lru_cache(maxsize=None)
def _sommerfeld():
    from scipy.special import zeta
    cs = []
    for k in range(1, 6):
        fall = 1.0
        for m in range(2 * k):
            fall *= (1.5 - m)
        cs.append(2.0 * (1.0 - 2.0 ** (1 - 2 * k)) * float(zeta(2 * k)) * fall)
    return tuple(cs)


def fd_half(eta, derivative=False):
    """``F_1/2(eta)``, or its derivative ``F_-1/2(eta)``, for a real array."""
    e = np.asarray(eta, float)
    out = np.zeros(e.shape)
    lo = e <= _CHEB[0][0]
    if lo.any():
        x = e[lo]
        s = np.zeros(x.shape)
        terms = min(_SERIES_TERMS, int(np.ceil(37.0 / max(-float(x.max()), 4.0))) + 1)     # e^(k eta) below 1e-16
        for k in range(terms, 0, -1):
            s = s + (-1.0) ** (k + 1) * np.exp(k * x) * (k ** -1.5 if not derivative else k ** -0.5)
        out[lo] = s
    for a, b, c, dc in _cheb():
        m = (e > a) & (e <= b)
        if m.any():
            x = (2 * e[m] - (a + b)) / (b - a)
            out[m] = np.polynomial.chebyshev.chebval(x, dc if derivative else c)
    hi = e > _CHEB[-1][1]
    if hi.any():
        x = e[hi]
        g = math.gamma(2.5)
        s, ds = np.ones(x.shape), np.zeros(x.shape)
        for k, ck in enumerate(_sommerfeld(), start=1):
            s = s + ck * x ** (-2 * k)
            ds = ds - 2 * k * ck * x ** (-2 * k - 1)
        out[hi] = (1.5 * x ** 0.5 * s + x ** 1.5 * ds) / g if derivative else x ** 1.5 / g * s
    return out if out.ndim else out[()]


def bednarczyk(eta, derivative=False):
    """``F_1/2`` by the approximation of Bednarczyk (ChargeTransport.jl's ``FermiDiracOneHalfBednarczyk``), or its
    derivative."""
    x = np.asarray(eta, float)
    g = np.exp(-0.17 * (x + 1.0) ** 2)
    a = x ** 4 + 33.6 * x * (1.0 - 0.68 * g) + 50.0
    c = 0.75 * math.sqrt(math.pi)
    den = c * a ** (-0.375) + np.exp(-x)
    if not derivative:
        return 1.0 / den
    da = 4 * x ** 3 + 33.6 * (1.0 - 0.68 * g) + 33.6 * x * 0.68 * g * 0.34 * (x + 1.0)
    return (0.375 * c * a ** (-1.375) * da + np.exp(-x)) / den ** 2


def _bednarczyk_both(eta):
    x = np.asarray(eta, float)
    g = np.exp(-0.17 * (x + 1.0) ** 2)
    a = x ** 4 + 33.6 * x * (1.0 - 0.68 * g) + 50.0
    c = 0.75 * math.sqrt(math.pi)
    ex = np.exp(-x)
    den = c * a ** (-0.375) + ex
    da = 4 * x ** 3 + 33.6 * (1.0 - 0.68 * g) + 33.6 * x * 0.68 * g * 0.34 * (x + 1.0)
    return 1.0 / den, (0.375 * c * a ** (-1.375) * da + ex) / den ** 2


def compiled_tables(kind):
    """The arguments of the compiled assembly for a statistics: (flag, lower and upper ends of the Chebyshev
    intervals, the coefficients of ``F_1/2`` and of ``F_-1/2`` (zero-padded to equal length, which leaves Clenshaw's sums
    unchanged), the Sommerfeld coefficients). Flag 0 Boltzmann, 1 Fermi-Dirac, 2 Bednarczyk."""
    if kind == "boltzmann":
        z = np.zeros(1)
        return 0, z, z, np.zeros((1, 1)), np.zeros((1, 1)), z
    ch = _cheb()
    n = max(len(c) for _, _, c, _ in ch)
    fC, fD = np.zeros((len(ch), n)), np.zeros((len(ch), n))
    for i, (_, _, c, dc) in enumerate(ch):
        fC[i, :len(c)], fD[i, :len(dc)] = c, dc
    return (1 if kind == "fermi-dirac" else 2, np.array([a for a, _, _, _ in ch]), np.array([b for _, b, _, _ in ch]), fC, fD,
            np.array(_sommerfeld()))


class Statistics:
    """F, F', the inverse and the excess chemical potential of one statistics."""

    def __init__(self, kind):
        if kind not in STATISTICS[1:]:
            raise ValueError(f"picaflor.pvk.fermi: statistics must be one of {STATISTICS}")
        self.kind = kind
        self._F = fd_half if kind == "fermi-dirac" else bednarczyk

    def F(self, eta):
        return self._F(eta)

    def dF(self, eta):
        return self._F(eta, derivative=True)

    def inv(self, y):
        """eta with F(eta) = y (y > 0), by Newton's method on ln F from the Joyce-Dixon approximation; each entry is
        iterated until its step is below 1e-14 (relative to ``max(1, |eta|)``)."""
        y = np.asarray(y, float)
        scalar = y.ndim == 0
        y = np.atleast_1d(y)
        ly = np.log(y)
        e = np.where(y < 8.0, ly + y / np.sqrt(8.0) - (3.0 / 16.0 - np.sqrt(3.0) / 9.0) * y * y,
                     (0.75 * np.sqrt(np.pi) * y) ** (2.0 / 3.0))
        idx = np.arange(len(y))
        for _ in range(30):
            f, df = self.density(e[idx])
            step = (np.log(f) - ly[idx]) * f / df
            e[idx] -= step
            idx = idx[np.abs(step) > 1e-14 * np.maximum(1.0, np.abs(e[idx]))]
            if not len(idx):
                break
        return e[0] if scalar else e

    def mu(self, l):
        """Excess chemical potential mu = eta - l of l = ln(n / N) and dmu/dl."""
        l = np.asarray(l, float)
        e = self.inv(np.exp(l))
        f, df = self.density(e)
        return e - l, f / df - 1.0

    def density(self, eta):
        """F(eta) and dF/deta (the density per unit of N and its derivative)."""
        if self.kind == "fermi-dirac-bednarczyk":
            return _bednarczyk_both(eta)
        return self.F(eta), self.dF(eta)

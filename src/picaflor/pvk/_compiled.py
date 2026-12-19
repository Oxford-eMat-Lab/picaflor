"""Compiled assembly of the coupled system of :class:`picaflor.pvk.stack.PVKStack` (the default; Boltzmann and Fermi-Dirac
statistics).

The residual and the Jacobian of Poisson's equation, the carriers of the perovskite, the vacancies (at rest, frozen or a
step in time) and, with ``majority="solved"``, the transport layers' majority carriers, assembled in one function
compiled by numba into the band array that LAPACK's ``dgbsv`` takes, row-scaled there. The equations are those of the
numpy assembly in ``PVKStack._coupled``, term by term in the same order; that assembly stays the reference.

numba is a dependency of ``picaflor``. :func:`kernel` returns None when it does not import; the stack solver then assembles with numpy and warns once (``PVKPerformanceWarning``)."""

_KERNEL = None
_TRIED = False


def available():
    return kernel() is not None


def kernel():
    """The compiled assembly function, compiled at the first call (cached on disk where numba can), or None."""
    global _KERNEL, _TRIED
    if _TRIED:
        return _KERNEL
    _TRIED = True
    try:
        from . import _kernels
    except ImportError:
        return None
    _KERNEL = _kernels.assemble
    return _KERNEL


def kernel2():
    """The compiled functions of a second ionic species (its terms, and the row scaling after them), or None."""
    if kernel() is None:
        return None
    from . import _kernels
    return _kernels.species2, _kernels.scale_rows

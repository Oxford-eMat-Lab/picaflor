"""Current through the contacts, per face and per carrier (opt-in, nothing in the solve is changed).

After a solve the contact term gc·(V − φ) that closes the flux balance of every surface node is the current density
that leaves the semiconductor through the contact at that node (the term the solver itself adds to the node balance,
``Calculations.CalculateNodalFluxErrors``). Averaged over the cell area with the solver's own surface average
(half weights on edge nodes) it is a current density of the cell. In the sign of the solver the hole contacts carry
``-J`` and the electron contacts ``+J`` (J the generated current, positive), so that for a converged solve both sums
equal ``j_terminal`` in magnitude, to the convergence of the solve (some tenths of a per cent to about 2 % on the
coarse 3D grid of the IBC example). Contact laws and free metal enter through the same
``_cterms`` call the solver uses."""
import numpy as np

FRONT, REAR, HOLES, ELECTRONS = 0, 1, 0, 1


def _surf_avg(a):
    nx, ny = a.shape
    wx = np.ones(nx); wx[[0, -1]] = 0.5
    wy = np.ones(ny); wy[[0, -1]] = 0.5
    s = float(wx @ a @ wy)
    if nx - 1 > 1:
        s /= nx - 1
    if ny - 1 > 1:
        s /= ny - 1
    return s


def contact_currents(solver):
    """Contact currents of the last solve of ``solver`` (a Solver2D/3D, also the fast ones).

    Returns a dict ``{"front": {"holes": J, "electrons": J}, "rear": {...}, "holes": J, "electrons": J,
    "nodes": {"front": {"holes": (nx, ny) array, ...}, ...}}`` with J in A/cm² of cell area (mean over the surface);
    ``"holes"`` and ``"electrons"`` at the top level are the sums over both faces. The node arrays hold the contact
    current density of each node in A/cm² (area weights not applied) so that a caller can sum over any group of nodes."""
    vp, vn = solver._contact_potentials()
    out, nodes = {}, {}
    tot = {"holes": 0.0, "electrons": 0.0}
    for s, name in ((FRONT, "front"), (REAR, "rear")):
        th, te = solver._cterms(s, (slice(None), slice(None)), vp, vn)
        th, te = np.asarray(th, float), np.asarray(te, float)
        out[name] = {"holes": _surf_avg(th), "electrons": _surf_avg(te)}
        nodes[name] = {"holes": th, "electrons": te}
        tot["holes"] += out[name]["holes"]
        tot["electrons"] += out[name]["electrons"]
    out.update(tot)
    out["nodes"] = nodes
    return out

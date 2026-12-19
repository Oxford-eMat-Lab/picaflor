"""Whole-cell workflow: unit-cell table, edge table and metallisation geometry in one call (opt-in).

``picaflor_s`` is not imported: picaflor-s results enter as the numbers of the device's surface regions, as in ``picaflor_s.coupling``.
"""
from __future__ import annotations

import copy
import warnings
from typing import Optional, Sequence

import numpy as np

from .edge import EdgeTable, Wall, edge_table_from_device
from .fullcell import EdgeLaw, FullCellCase, build
from .network import UnitCellTable
from .simulate import Simulation

_CACHE: dict = {}


class EdgeCutWarning(UserWarning):
    """The edge table cuts the unit cell through the middle of a finger, while the outline of a full-cell design lies in
    the middle of a gap (see :func:`wall_cut`)."""


def wall_cut(dev, wall: Wall):
    """Where the wall of the edge table cuts the unit cell of ``dev``: ``"finger"``, ``"gap"`` or None.

    The edge table of :func:`picaflor.edge.edge_table_from_device` cuts the unit cell at the layout's x = 0 side
    (``wall.flip`` False, the default) or at its x = W side (``flip`` True). The front contact of the edge device's
    regions says where the finger lies: a contact in the first column and none in the last is a finger at x = 0, the
    reverse a finger at x = W (for a 3D device every row of the column counts). ``"finger"`` when the wall is on the
    finger's side, through the middle of the finger; ``"gap"`` on the other side. None when it cannot be told: a front
    layout, no front contact, contacts at both ends, or a device the edge solver refuses."""
    try:
        if dev.front_layout is not None:
            return None
        if dev.requires_3d():
            from .edge3d import EdgeDevice3D
            c = np.asarray(EdgeDevice3D.from_pc3d(dev).front.contact)
            first, last = bool(np.all(c[:, 0] > 0)), bool(np.all(c[:, -1] > 0))
        else:
            from .edge import EdgeDevice
            c = np.asarray(EdgeDevice.from_pc3d(dev).front.contact)
            first, last = bool(c[0] > 0), bool(c[-1] > 0)
    except (NotImplementedError, ValueError):
        return None
    if first == last:
        return None
    return "finger" if first != bool(wall.flip) else "gap"


def full_cell(dev, case: FullCellCase, voltages: Sequence[float], suns: Sequence[float] = (0.0, 0.5, 1.0, 1.2),
              wall: Optional[Wall] = None, edge_periods: Optional[int] = None, edge_level: Optional[int] = None, gen: float = 0.0,
              p_in: float = 0.1, table: Optional[UnitCellTable] = None, edge_table: Optional[EdgeTable] = None,
              cache: bool = True):
    """Light I-V and loss breakdown of the whole cell.

    ``dev``: a picaflor device with ``series_r = 0`` (the geometry supplies the lateral resistance). ``case``: the
    metallisation geometry. ``wall``: the cut face (None: the case's own edge law); the edge table of a 2D ``dev`` is
    that of :mod:`picaflor.edge` (``edge_periods`` 4 and ``edge_level`` 1 when not given), of a 3D ``dev`` that of
    :mod:`picaflor.edge3d` (4 periods, level 0, voltage nodes 0.025 V apart; see ``edge_table_from_device``). ``gen``: the uniform
    generation (cm⁻³ s⁻¹ at 1 sun) used by the edge cell; the unit-cell table uses the device's own generation.
    Tables are cached by device and arguments in this process. Returns a dict with ``iv`` (Isc, Voc, Vmp, Pmax, FF,
    Eff), ``losses`` at the maximum power point, ``solver`` and the two tables.

    The outline of a design lies half a pitch from its first finger, in the middle of a gap. When the edge table is made
    here and its wall cuts the unit cell through the middle of a finger (:func:`wall_cut`), an :class:`EdgeCutWarning`
    names the other value of ``Wall.flip``; nothing is computed differently. A table passed as ``edge_table`` is not
    examined."""
    key = (repr(dev), tuple(voltages), tuple(suns))
    if table is None:
        if cache and key in _CACHE:
            table = _CACHE[key]
        else:
            table = UnitCellTable.from_simulation(Simulation(dev), voltages, suns)
            if cache:
                _CACHE[key] = table
    if edge_table is None and wall is not None:
        if wall_cut(dev, wall) == "finger":
            warnings.warn(EdgeCutWarning(
                "picaflor: the edge table cuts the unit cell through the middle of a finger (the finger lies at the layout's "
                f"x = {'W' if wall.flip else '0'} side and Wall.flip is {bool(wall.flip)}), while the outline of a full-cell "
                "design lies in the middle of a gap, half a finger pitch from the first finger. For the edge of such a design "
                f"use Wall(flip={not wall.flip})."), stacklevel=2)
        ekey = ("edge", repr(dev), repr(wall), tuple(voltages), tuple(suns), edge_periods, edge_level, gen)
        if cache and ekey in _CACHE:
            edge_table = _CACHE[ekey]
        else:
            edge_table = edge_table_from_device(dev, wall, voltages, suns, edge_periods, edge_level, gen)
            if cache:
                _CACHE[ekey] = edge_table
    sv = build(case, table, edge_table)
    iv = sv.light_iv(p_in)
    sv.solve(iv["Vmp"])
    return {"iv": iv, "losses": sv.losses(), "solver": sv, "table": table, "edge_table": edge_table}


def feature_losses(case: FullCellCase, table: UnitCellTable, edge_table: Optional[EdgeTable] = None, p_in: float = 0.1):
    """The power lost to shading, to the contacts and to the edge, each as the difference of the maximum power of the case
    with that feature switched off and of the case as given (W; positive when the feature loses power).

    Shading off: every line's ``shade_width`` 0 and ``maps.extra_shading`` 0. Contacts off: every line's ``rho_c`` 0 (the
    "rho_c" and "tlm" contacts); a contact inside the unit-cell table (``contact="table"``) cannot be switched off here and
    is not in this number. Edge off: ``EdgeLaw("none")``. The case is copied, never changed. Returns a dict with ``pmax``
    (the case as given) and ``shading``, ``contact``, ``edge``, and ``pmax_without`` (the three runs)."""
    def pmax(c):
        return build(c, table, edge_table).light_iv(p_in)["Pmax"]

    base = pmax(copy.deepcopy(case))
    no_shade = copy.deepcopy(case)
    for ln in no_shade.lines:
        ln.shade_width = 0.0
    no_shade.maps.extra_shading = 0.0
    no_contact = copy.deepcopy(case)
    for ln in no_contact.lines:
        ln.rho_c = 0.0
    no_edge = copy.deepcopy(case)
    no_edge.edge = EdgeLaw("none")
    without = {"shading": pmax(no_shade), "contact": pmax(no_contact), "edge": pmax(no_edge)}
    out = {k: p - base for k, p in without.items()}
    out["pmax"] = base
    out["pmax_without"] = without
    return out

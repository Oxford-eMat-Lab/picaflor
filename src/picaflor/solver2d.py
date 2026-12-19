"""PC3D's 2D electrical solver, transliterated from the v1.7 VBA (spec §5–9).

State variables and call order follow the VBA closely so that the iteration path (not only the converged
answer) can be compared with PC3D::

    Solver.SolveSurfaces / RefineLocal / RefineSurfaces / LUSolve
    Adjust2D.AdjustSurfaces2D and helpers (coarse finite-difference Newton on 4 element nodes)
    Calc2D.* (Fourier bulk, y-uniform), Calculations.* (fluxes, conductances, Jacobians, recombination)
    SpreadsheetInterface.MapSurfaceParameters / AllocateNodesToRegions / AssignNodesToElementNodes

2D layout: nHarmonicsY = 1, so surface arrays carry nNodesY = 2 identical rows (j = 0, 1), as in PC3D.
Volume arrays are stored once per (x, z) because Calc2D only ever reads j = 1.
Photogeneration is supplied by the caller (:class:`picaflor.simulate.Simulation` computes PC3D's own field).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Sequence

import math

import numpy as np

from . import fourier as fz
from . import materials as mat
from . import state as st
from .units import PI, Q
from . import metal as _mtl                                                       # Gate F6
from . import skinrv as _srv                                                     # Gate F3
from . import reverse as _rev
from .contacts import (fold_minority_slopes, solver_has_minority, solver_minority,  # Gate F2
                       solver_minority_recombination)

FRONT, REAR = 0, 1
HOLES, ELECTRONS = 0, 1
GAMMA, PSI = 0, 1
TR, TL, BL, BR = 0, 1, 2, 3
N_ELEMENTS = 3                         #: GlobalVariables.nElements
N_ELEMENT_NODES = N_ELEMENTS + 1
N_GRID = 10                            #: GlobalVariables.nGrid
N_MAX_ITERATIONS = 30                  #: GlobalVariables.nMaxIterations


# ============================================================== surface layout (MapSurfaceParameters)
@dataclass
class SurfaceTable:
    """Row 1 of a Device/Recombination sheet surface table (2D layout): 5 columns."""
    width: Sequence[float]             #: column widths, % of W or mm
    width_is_pct: Sequence[bool]
    contact: Sequence[float]           #: contact resistivity, mΩ·cm² (0 = none)
    sheet_rho: Sequence[float]         #: Ω/sq, signed (0 = undoped)
    jo1: Sequence[float]               #: fA/cm²
    jo2: Sequence[float]               #: nA/cm²
    gsh: Sequence[float]               #: mS/cm²


def _column_boundaries(tab: SurfaceTable, width_cm: float):
    """Upper boundaries of the surface regions in mm.  [VBA: SpreadsheetInterface.MapSurfaceParameters]"""
    out, s = [], 0.0
    for w, pct in zip(tab.width, tab.width_is_pct):
        s = s + (w * 10 * width_cm / 100 if pct else w)
        out.append(s)
    return out


def _id_element(pos, bounds):
    """[VBA: Functions.IDelement] (nodes on a boundary go to the lower-numbered region)."""
    e = 1
    for k in range(len(bounds) - 1):
        if pos > bounds[k]:
            e = k + 2
    return e


def map_surface(tab: SurfaceTable, width_cm: float, nx: int, ny: int, p_type: bool):
    """Node arrays (nx, ny): J01 (A/cm²), J02 (A/cm²), Gsh (S/cm²), signed sheet conductance σ (S),
    contact conductance for holes and electrons (S/cm²).  [VBA: SpreadsheetInterface.MapSurfaceParameters]"""
    bounds = _column_boundaries(tab, width_cm)
    dx_mm = 10 * width_cm / (nx - 1)
    jo1 = np.zeros((nx, ny)); jo2 = np.zeros((nx, ny)); gsh = np.zeros((nx, ny))
    sig = np.zeros((nx, ny)); gcp = np.zeros((nx, ny)); gcn = np.zeros((nx, ny))
    w = 1.0 / N_GRID ** 2
    for i in range(nx):
        for m in range(1, N_GRID + 1):
            rx = i * dx_mm + (m - (N_GRID + 1) / 2) * dx_mm / N_GRID
            if rx < 0:
                rx = -rx
            if rx > 10 * width_cm:
                rx = 20 * width_cm - rx
            e = _id_element(rx, bounds) - 1
            for _n in range(N_GRID):                  # y samples: 2D layout uses row 1 for every y
                jo1[i, :] += 1e-15 * tab.jo1[e] * w
                jo2[i, :] += 1e-9 * tab.jo2[e] * w
                gsh[i, :] += 1e-3 * tab.gsh[e] * w
                if tab.sheet_rho[e] != 0:
                    sig[i, :] += (1 / tab.sheet_rho[e]) * w
                if tab.contact[e] > 0:
                    to_electrons = tab.sheet_rho[e] < 0 if p_type else tab.sheet_rho[e] <= 0
                    if to_electrons:
                        gcn[i, :] += (1000 / tab.contact[e]) * w
                    else:
                        gcp[i, :] += (1000 / tab.contact[e]) * w
    return jo1, jo2, gsh, sig, gcp, gcn


def element_layout(width_cm: float, nx: int):
    """Coarse elements: equal thirds of the width (mm), region allocation weights and node ranges.
    [VBA: SpreadsheetInterface.MapSurfaceParameters; AllocateNodesToRegions; AssignNodesToElementNodes;
    DefineRegionBoundaries].  Indices returned 0-based."""
    b = [10 * width_cm * (k + 1) / N_ELEMENTS for k in range(N_ELEMENTS)]
    total = b[-1]
    rb = [b[0] / 2] + [b[k - 1] + (b[k] - b[k - 1]) / 2 for k in range(1, N_ELEMENTS)] + [total]
    d = total / (nx - 1)
    h = d / 2
    alloc = np.zeros((nx, N_ELEMENT_NODES))
    for i in range(nx):
        pos = i * d
        for r in range(N_ELEMENT_NODES):
            left = pos if r == 0 else pos - rb[r - 1]
            right = rb[r] - pos
            if left > -h and right > -h:
                if left < h and right < h:
                    alloc[i, r] = (left + right) / d
                if left < h <= right:
                    alloc[i, r] = (left + h) / d
                if right < h <= left:
                    alloc[i, r] = (h + right) / d
                if left >= h and right >= h:
                    alloc[i, r] = 1.0
    reg_lo, reg_hi = [], []
    for r in range(N_ELEMENT_NODES):
        nz = [i for i in range(nx) if alloc[i, r] > 0]
        reg_lo.append(nz[0]); reg_hi.append(nz[-1])
    # nodes within each element (interior nodes on a boundary go to the lower element)
    el_lo, el_hi = [0], []
    hi = 0
    for i in range(nx):
        if total * i / (nx - 1) <= b[0]:
            hi = i
        else:
            break
    el_hi.append(hi)
    for e in range(1, N_ELEMENTS - 1):
        el_lo.append(el_hi[e - 1] + 1)
        hi = el_hi[e - 1]
        for i in range(el_lo[e], nx):
            if total * i / (nx - 1) <= b[e]:
                hi = i
            else:
                break
        el_hi.append(hi)
    el_lo.append(el_hi[-1] + 1); el_hi.append(nx - 1)
    return dict(boundaries=b, alloc=alloc, reg_lo=reg_lo, reg_hi=reg_hi, el_lo=el_lo, el_hi=el_hi)


# ============================================================== device
@dataclass
class Device2D:
    """Input of :class:`Solver2D` in solver units (cm, s, A); :class:`picaflor.simulate.Simulation` builds it."""
    width: float                       #: W, cm (solution width)
    length: float                      #: L, cm (only enters dy in 2D)
    height: float                      #: H, cm
    doping: float                      #: signed doping, cm⁻³ (≥ 0 p-type)
    ni: float                          #: intrinsic density, cm⁻³
    vt: float                          #: thermal voltage, V
    dn: float                          #: electron diffusivity, cm²/s
    dp: float                          #: hole diffusivity, cm²/s
    tau_n: float                       #: SRH electron lifetime, s
    tau_p: float                       #: SRH hole lifetime, s
    ca: float                          #: Auger coefficient, cm⁶/s
    front: SurfaceTable                #: row 1 of the front surface tables
    rear: SurfaceTable                 #: row 1 of the rear surface tables
    mx: int = 20                       #: harmonics along x
    mz: int = 20                       #: harmonics along z
    defects: object = None             #: defects.DefectSpec (bulk defects), or None
    series_r: float = 0.0              #: ohm cm2, enters FELA only
    physics: object = None             #: physics.Physics (extension switches), None = PC3D v1.7
    front_nodes2d: object = None       #: (jo1, jo2, gsh, σ, gcp, gcn) from a layout, else mapped here
    rear_nodes2d: object = None
    contact_rho: object = None         #: (front, rear) contact ρc in Ω cm² for the MIS / ρ_v laws

    @property
    def eq(self):
        """Equilibrium state of the bulk."""
        return mat.equilibrium(self.doping, self.ni, self.vt)


@dataclass
class Result2D:
    """One converged (or abandoned) 2D solve."""
    voltage: float                     #: contact voltage V of the solve (the final estimate in Voc mode), V
    open_circuit: bool                 #: True for a Voc-mode solve
    converged: bool                    #: True if the convergence test was met within 30 iterations
    iterations: int                    #: outer iterations used
    j_terminal: float                  #: terminal current density q·(G_tot − R_tot), A/cm² (positive = generated current)
    r_tot: float                       #: total recombination per area (front + rear + bulk), cm⁻² s⁻¹
    g_tot: float                       #: total generation per area, cm⁻² s⁻¹
    voc_contacts: float                #: φp averaged over hole contacts − φn averaged over electron contacts, V
    gamma: np.ndarray                  #: excess carrier density Γ(x, z) on the volume nodes, cm⁻³, shape (nx, nz)
    surf_gamma: np.ndarray             #: Γ on the front and rear surface nodes, cm⁻³, shape (2, nx)
    surf_psi: np.ndarray               #: excess potential Ψ on the surface nodes, V, shape (2, nx)
    errors: list = field(default_factory=list)   #: convergence error after each outer iteration
    r_defect: float = 0.0              #: defect part of the bulk recombination, cm^-2 s^-1 (Recombination!H13 / q)
    fela: dict = None                  #: FreeEnergyAnalysis (Models!C24:N28), None if not converged
    newton: dict = None                #: Numerics(outer="newton"): converged, steps, gmres, residual


class Solver2D:
    """PC3D 2D solver (Calc2D/Adjust2D). Call ``solve(V, G(x, z), G_tot, open_circuit, convergence)``."""

    def __init__(self, dev: Device2D):
        self.dev = d = dev
        self.eq = e = dev.eq
        from .simodels import bulk_physics
        self.bulk = bulk_physics(d, d.physics)          # Phase E models (Gate 13); None = PC3D v1.7
        if self.bulk is not None:
            self.eq = e = self.bulk.eq
        self.p_type, self.n_type = e.p_type, not e.p_type
        self.nx, self.ny, self.nz = d.mx + 1, 2, d.mz + 1
        self.dx = d.width / (self.nx - 1)
        self.dy = d.length / (self.ny - 1)
        # surface node arrays  [MapSurfaceParameters]
        f = d.front_nodes2d if d.front_nodes2d is not None else map_surface(d.front, d.width, self.nx, self.ny, self.p_type)
        r = d.rear_nodes2d if d.rear_nodes2d is not None else map_surface(d.rear, d.width, self.nx, self.ny, self.p_type)
        self.jo1 = np.stack([f[0], r[0]]); self.jo2 = np.stack([f[1], r[1]]); self.gsh = np.stack([f[2], r[2]])
        self.sigma = np.stack([f[3], r[3]])
        self.contact = np.zeros((2, 2, self.nx, self.ny))            # [surface, carrier, i, j]
        self.contact[FRONT, HOLES], self.contact[FRONT, ELECTRONS] = f[4], f[5]
        self.contact[REAR, HOLES], self.contact[REAR, ELECTRONS] = r[4], r[5]
        from .contacts import ContactLaws                # Phase E Gate 16 (None = PC3D v1.7)
        self.claws = ContactLaws.from_physics(d.physics, (self.contact[FRONT, HOLES], self.contact[REAR, HOLES]),
                                              (self.contact[FRONT, ELECTRONS], self.contact[REAR, ELECTRONS]), self.eq.vt,
                                              d.contact_rho, e.p_type)
        from .skins import SkinLaws                      # Phase E Gate 14 (None = PC3D v1.7)
        self.skins = SkinLaws.from_physics(d.physics)
        if self.skins is not None:
            self.skin_mask = np.stack([self.skins.mask((self.contact[s, HOLES] > 0) | (self.contact[s, ELECTRONS] > 0))
                                       for s in (FRONT, REAR)])
        self.skinrv = _srv.SkinRV.from_physics(d.physics, self.sigma, e.vt)      # Phase F Gate F3 (None = PC3D)
        self.metal = _mtl.Metal.from_physics(d.physics, self.contact, self.dx, self.dy, False)   # Gate F6 (None = PC3D)
        self.el = element_layout(d.width, self.nx)
        self._transforms()
        self.bulk_defects = None
        self.dgdr = None
        if d.defects is not None and d.defects.any:
            from .defects import BulkDefects, delta_gamma_delta_r
            self.dgdr = delta_gamma_delta_r(d.width, d.length, d.height, d.mx, 1, d.mz, self.inv_l2, self.eq, d.dn, d.dp)
            self.bulk_defects = BulkDefects(d.defects, d.width, d.length, d.height, self.nx, self.ny, self.nz,
                                            self.eq, self.dgdr, row2d=True)

    #: lifetime (s) of the reference diffusion length L of the bulk solution; None = the device lifetime (PC3D)
    tau_reference = None
    #: (rows, kind) of the bulk lifetime table that sets the reference and the Voc estimate (:meth:`use_table`); None = PC3D
    tau_table = None

    def use_table(self, rows, kind):
        """Take the bulk lifetime table ``rows`` ((Δn, τ), ...) of kind "total" or "extrinsic" into the numerics: the
        reference diffusion length of the bulk solution from :func:`picaflor.srh.table_reference_lifetime` and the table's
        term in :meth:`voc_estimate`. The physics (the recombination of the table) is set by ``Physics`` either way; this
        only chooses how the iteration starts and splits the bulk operator (``Numerics.table_reference``)."""
        from .srh import table_reference_lifetime
        d = self.dev
        self.tau_table = (tuple(tuple(r) for r in rows), kind)
        self.use_reference_lifetime(table_reference_lifetime(rows, kind, d.tau_n if self.p_type else d.tau_p))

    def use_reference_lifetime(self, tau):
        """Set the lifetime of the reference diffusion length L² = D·τ of the bulk solution (None: the device lifetime, as
        PC3D). The bulk solution splits ∇²Γ − Γ/L² (solved by the analytic depth terms) from the rest of the
        recombination (a source updated each pass); the converged state solves the same equations for any L, but the
        passes diverge when the true recombination rate per Γ is far above 1/τ_ref. Rebuilds the transforms and the
        response of bulk defects, which depend on L."""
        self.tau_reference = None if tau is None else float(tau)
        d = self.dev
        self._transforms()
        if self.dgdr is not None:
            from .defects import BulkDefects, delta_gamma_delta_r
            self.dgdr = delta_gamma_delta_r(d.width, d.length, d.height, d.mx, 1, d.mz, self.inv_l2, self.eq, d.dn, d.dp)
            self.bulk_defects = BulkDefects(d.defects, d.width, d.length, d.height, self.nx, self.ny, self.nz,
                                            self.eq, self.dgdr, row2d=True)

    # ---------------------------------------------------------- CalculateTransforms
    def _transforms(self):
        d, e = self.dev, self.eq
        tau_ref = self.tau_reference
        if tau_ref is None:                              # PC3D: the device lifetime of the minority carrier
            inv_l2 = 1 / (d.dn * d.tau_n) if self.p_type else 1 / (d.dp * d.tau_p)
        else:                                            # use_reference_lifetime (a lifetime table, ER7)
            inv_l2 = 1 / (d.dn * tau_ref) if self.p_type else 1 / (d.dp * tau_ref)
        self.inv_l2 = max(inv_l2, 1.0)
        mx, mz = d.mx, d.mz
        self.f2rX, self.r2fX = fz.f2r(mx), fz.r2f(mx)
        self.f2rZ, self.r2fZ = fz.f2r(mz), fz.r2f(mz)
        self.f2r2X = self.f2rX * self.r2fX
        m = np.arange(mx + 1)
        km = m * PI / d.width
        kg = np.sqrt(km ** 2 + self.inv_l2)
        fk_g = kg * fz.cosh_c(kg * d.height) / fz.sinh_c(kg * d.height)
        fk_p = np.where(km == 0, 1.0, km * fz.cosh_c(km * d.height) / np.where(km == 0, 1.0, fz.sinh_c(km * d.height)))
        self.abs_dgrad_gamma = np.repeat((self.f2r2X @ fk_g)[:, None], self.ny, axis=1)   # (nx, ny)
        self.abs_dgrad_psi = np.repeat((self.f2r2X @ fk_p)[:, None], self.ny, axis=1)
        z = fz.node_positions(mz, d.height)
        self.z = z
        self.SgA = np.zeros((mx + 1, self.nz)); self.SgB = np.zeros_like(self.SgA)
        self.CgA = np.zeros_like(self.SgA); self.CgB = np.zeros_like(self.SgA)
        self.SpA = np.zeros_like(self.SgA); self.SpB = np.zeros_like(self.SgA)
        self.CpA = np.zeros_like(self.SgA); self.CpB = np.zeros_like(self.SgA)
        for mm in range(mx + 1):
            self.SgA[mm], self.SgB[mm], self.CgA[mm], self.CgB[mm] = fz.depth_terms(kg[mm], d.height, z)
            self.SpA[mm], self.SpB[mm], self.CpA[mm], self.CpB[mm] = fz.depth_terms(km[mm], d.height, z)
        self.sinX = fz.sin_terms(mx, d.width)
        self.sinZ = fz.sin_terms(mz, d.height)
        p = np.arange(mz + 1)
        self.kmp2 = (km[:, None]) ** 2 + (p[None, :] * PI / d.height) ** 2
        self.cos_pi_p = np.cos(PI * p)

    # ---------------------------------------------------------- InitializeGammaPsi
    sW = None                 #: reverse-bias surface unknown ln(n_min/n_min,0) (picaflor.reverse); None = not in use

    def _initialize(self, voltage):
        e = self.eq
        self.voltage = voltage
        php, phn = (0.0, -voltage) if self.p_type else (voltage, 0.0)
        g = st.function_gamma(php, phn, e)
        if g < e.n_min_eq:
            g = e.n_min_eq
        p = st.function_psi(php, phn, e)
        nx, ny, nz = self.nx, self.ny, self.nz
        self.phi = np.zeros((2, 2, nx, ny))                      # [surface, carrier, i, j]
        self.phi[:, HOLES] = php
        self.phi[:, ELECTRONS] = phn
        self.sGamma = np.full((2, nx, ny), g)
        self.sPsi = np.full((2, nx, ny), p)
        self.sW = None                                           # reverse bias (picaflor.reverse): ln(n_min/n_min,0) on the surfaces
        self.vGamma = np.full((nx, nz), g)
        self.vGradGX = np.zeros((nx, nz)); self.vGradGZ = np.zeros((nx, nz))
        self.vGradPX = np.zeros((nx, nz)); self.vGradPZ = np.zeros((nx, nz))
        self.vRecomb = np.zeros((nx, nz))
        self.sRecomb = np.zeros((2, nx, ny))
        self.sGradG = np.zeros((2, nx, ny)); self.sGradP = np.zeros((2, nx, ny))
        self.r_tot = 0.0
        self.r_defect = 0.0
        if self.bulk_defects is not None:
            self.bulk_defects.reset()

    def _contact_potentials(self):
        return (0.0, -self.voltage) if self.p_type else (self.voltage, 0.0)

    # ---------------------------------------------------------- CalculateNodalConductances
    def _nodal_conductances(self, open_circuit):
        nx, ny = self.nx, self.ny
        sig = self.sigma.copy()
        if open_circuit:
            area = self.dev.width ** 2                           # 2D: deviceWidth^2
            for s in (FRONT, REAR):
                pos = (sig[s] > 0) & (self.contact[s, HOLES] > 0)
                sig[s] = np.where(pos, sig[s] * (1 + self.contact[s, HOLES] * area), sig[s])
                neg = (sig[s] < 0) & (self.contact[s, ELECTRONS] > 0)
                sig[s] = np.where(neg, sig[s] * (1 + self.contact[s, ELECTRONS] * area), sig[s])
        q = np.zeros((2, 2, nx, ny, 4))
        for s in (FRONT, REAR):
            for i in range(nx):
                il = 1 if i == 0 else i - 1
                ir = nx - 2 if i == nx - 1 else i + 1
                for j in range(ny):
                    jt = 1 if j == 0 else j - 1
                    jb = ny - 2 if j == ny - 1 else j + 1
                    quads = {TR: (sig[s, i, j], sig[s, ir, j], sig[s, ir, jt], sig[s, i, jt]),
                             TL: (sig[s, i, j], sig[s, i, jt], sig[s, il, jt], sig[s, il, j]),
                             BL: (sig[s, i, j], sig[s, il, j], sig[s, il, jb], sig[s, i, jb]),
                             BR: (sig[s, i, j], sig[s, i, jb], sig[s, ir, jb], sig[s, ir, j])}
                    for k, v in quads.items():
                        q[s, HOLES, i, j, k] = 0.0 if min(v) <= 0 else sum(v) / 4
                        q[s, ELECTRONS, i, j, k] = 0.0 if max(v) >= 0 else sum(v) / 4
        self.quad = q

    # ---------------------------------------------------------- Calc2D
    def _calc_c(self, gen):
        """[VBA: Calc2D.CalculateC2D]"""
        e, d = self.eq, self.dev
        rg = self.vRecomb - gen
        psi_factor = e.vt * (d.dn - d.dp) / (d.dn * d.dp)
        gamma_factor = (e.p0 - e.n0) / (2 * e.vt)
        gg = self.vGradGX * self.vGradPX + self.vGradGZ * self.vGradPZ
        qpsi = (rg * psi_factor - 2 * gg) / (e.n0 + e.p0 + 2 * self.vGamma)
        qgam = rg / mat.d_amb(d.dn, d.dp) - gamma_factor * qpsi - self.vGamma * self.inv_l2
        if self.bulk is not None and self.bulk.variable_d:      # Phase E: D_n(Γ), D_p(Γ) in the source terms
            qgam, qpsi = self.bulk.q_terms(self.vGamma, rg, (self.vGradGX, self.vGradGZ),
                                           (self.vGradPX, self.vGradPZ), self.inv_l2)
        fqg = (self.r2fZ @ (self.r2fX @ qgam).T).T                  # (mx+1, mz+1)
        fqp = (self.r2fZ @ (self.r2fX @ qpsi).T).T
        self.psi_co = fqp[0, 0]
        self.fGC = fqg / (self.kmp2 + self.inv_l2)
        self.fPC = np.where(self.kmp2 > 0, fqp / np.where(self.kmp2 > 0, self.kmp2, 1.0), 0.0)
        self.csum = {"gF": self.fGC.sum(1), "gR": (self.fGC * self.cos_pi_p).sum(1),
                     "pF": self.fPC.sum(1), "pR": (self.fPC * self.cos_pi_p).sum(1)}

    def _calc_a(self):
        """[VBA: Calc2D.CalculateA2D] (column j = 1 of the surface arrays)"""
        self.fGA = self.r2fX @ self.sGamma[FRONT, :, 0] + self.csum["gF"]
        self.fPA = self.r2fX @ self.sPsi[FRONT, :, 0] + self.csum["pF"]

    def _calc_b(self):
        """[VBA: Calc2D.CalculateB2D]"""
        self.fGB = self.r2fX @ self.sGamma[REAR, :, 0] + self.csum["gR"]
        self.fPB = self.r2fX @ self.sPsi[REAR, :, 0] + self.csum["pR"]

    def _calc_ab(self):
        self._calc_a(); self._calc_b()

    def _real_gamma(self):
        """[VBA: Calc2D.CalculateRealGamma2D]"""
        save = self.vGamma
        vc = self.f2rX @ self.fGC @ self.f2rZ.T
        ab = self.fGA[:, None] * self.SgA + self.fGB[:, None] * self.SgB
        new = self.f2rX @ ab - vc
        if self.sW is not None:                                  # reverse bias (picaflor.reverse): the series as it comes
            self.vGamma = new
            return
        self.vGamma = np.where(new <= 0, save / 2, new)

    def _grad_gamma_psi(self):
        """[VBA: Calc2D.CalculateGradGammaPsi2D]"""
        ab = -self.fGA[:, None] * self.SgA - self.fGB[:, None] * self.SgB
        self.vGradGX = self.sinX @ ab + self.sinX @ (self.fGC @ self.f2rZ.T)
        ab = -self.fGA[:, None] * self.CgA + self.fGB[:, None] * self.CgB
        self.vGradGZ = self.f2rX @ ab + self.f2rX @ (self.fGC @ self.sinZ.T)
        ab = -self.fPA[:, None] * self.SpA - self.fPB[:, None] * self.SpB
        self.vGradPX = self.sinX @ ab + self.sinX @ (self.fPC @ self.f2rZ.T)
        ab = -self.fPA[:, None] * self.CpA + self.fPB[:, None] * self.CpB
        self.vGradPZ = (self.f2rX @ ab + self.f2rX @ (self.fPC @ self.sinZ.T)
                        + self.psi_co * (self.z - 0.5 * self.dev.height)[None, :])

    def _surface_grad(self):
        """[VBA: Calc2D.CalculateSurfaceGradGammaPsi2D]"""
        h = self.dev.height
        gf = self.f2rX @ (-self.fGA * self.CgA[:, 0] + self.fGB * self.CgB[:, 0])
        pf = self.f2rX @ (-self.fPA * self.CpA[:, 0] + self.fPB * self.CpB[:, 0]) - 0.5 * self.psi_co * h
        gr = self.f2rX @ (-self.fGA * self.CgA[:, -1] + self.fGB * self.CgB[:, -1])
        pr = self.f2rX @ (-self.fPA * self.CpA[:, -1] + self.fPB * self.CpB[:, -1]) + 0.5 * self.psi_co * h
        self.sGradG[FRONT] = gf[:, None]; self.sGradP[FRONT] = pf[:, None]
        self.sGradG[REAR] = gr[:, None]; self.sGradP[REAR] = pr[:, None]

    # ---------------------------------------------------------- recombination
    def _surf_recomb_node(self, s, i, j, g):
        """SurfaceRecombinationJo1 + SurfaceRecombinationJo2 (includes Gsh)."""
        e = self.eq
        v = e.vt * np.log(((e.p0 + g) * (e.n0 + g)) / self._ni2(g))
        r = (self.jo1[s, i, j] * (np.exp(v / e.vt) - 1) / Q
             + self.jo2[s, i, j] * (np.exp(v / (2 * e.vt)) - 1) / Q + self.gsh[s, i, j] * v / Q)
        x = self._skin_extra(s, g, (i, j))
        return r if x is None else r + x[0]

    def _surface_recombination(self):
        """[VBA: Calculations.CalculateSurfaceRecombination]"""
        e = self.eq
        g = self.sGamma
        if self.sW is not None:
            v = _rev.junction(self, g)
        else:
            v = e.vt * np.log(((e.p0 + g) * (e.n0 + g)) / self._ni2(g))
        self.sRecomb = (self.jo1 * (np.exp(v / e.vt) - 1) / Q + self.jo2 * (np.exp(v / (2 * e.vt)) - 1) / Q
                        + self.gsh * v / Q)
        if self.skins is not None:
            for s in (FRONT, REAR):
                self.sRecomb[s] = self.sRecomb[s] + self._skin_extra(s, g[s])[0]

    def _recombination(self):
        """[VBA: Calculations.CalculateRecombination] bulk SRH + Auger + defects, surfaces, total"""
        d = self.dev
        if self.sW is not None:                                  # reverse bias (picaflor.reverse)
            self.vRecomb = _rev.bulk_rate(self)
        elif self.bulk is None:
            self.vRecomb = mat.bulk_recombination(self.vGamma, self.eq, d.tau_n, d.tau_p, d.ca)
        else:
            self.vRecomb = self.bulk.recombination(self.vGamma)
        if self.bulk_defects is not None:
            rd = self.bulk_defects.rates(self.vGamma)
            self.vRecomb = self.vRecomb + rd
            self.r_defect = _trap2(rd) * d.height
        self._surface_recombination()
        avg_bulk = _trap2(self.vRecomb)
        self.r_tot = _surf_avg(self.sRecomb[FRONT]) + _surf_avg(self.sRecomb[REAR]) + avg_bulk * d.height
        if solver_has_minority(self):                    # Gate F2: MS minority path = contact recombination
            self.r_tot = self.r_tot + sum(_surf_avg(solver_minority_recombination(self, s)[0]) for s in (FRONT, REAR))

    # ---------------------------------------------------------- fluxes
    def _lateral_flow_in(self, s, c, i, j):
        """[VBA: Functions.LateralNodeFlowIn]"""
        nx, ny, dx, dy = self.nx, self.ny, self.dx, self.dy
        il = i + 1 if i == 0 else i - 1
        ir = i - 1 if i == nx - 1 else i + 1
        jt = j + 1 if j == 0 else j - 1
        jb = j - 1 if j == ny - 1 else j + 1
        ph = self.phi[s, c]
        q = self.quad[s, c, i, j]
        out = 0.0
        for k, ix, jy in ((TR, ir, jt), (TL, il, jt), (BL, il, jb), (BR, ir, jb)):
            if q[k] != 0:
                out += q[k] * dx / dy * (3 * (ph[i, jy] - ph[i, j]) + (ph[ix, jy] - ph[ix, j])) / 8
                out += q[k] * dy / dx * (3 * (ph[ix, j] - ph[i, j]) + (ph[ix, jy] - ph[i, jy])) / 8
        return out / (Q * dx * dy)

    def _surface_flux(self, s, c, i, j):
        """[VBA: Functions.SurfaceFlux]"""
        e = self.eq
        g, gg, gp = self.sGamma[s, i, j], self.sGradG[s, i, j], self.sGradP[s, i, j]
        dn, dp = self._dnp(g)
        sign = 1.0 if s == FRONT else -1.0
        if c == HOLES:
            return sign * dp * (gg + (e.p0 + g) * gp / e.vt)
        return sign * dn * (gg - (e.n0 + g) * gp / e.vt)

    # ---------------------------------------------------------- Phase E Gate 16 hook (None = PC3D's linear contacts)
    def _cterms(self, s, sl, vp, vn):
        """PC3D's contact terms gc·(V − φ) for holes and electrons at index sl of face s, or the contact laws."""
        th = self.contact[s, HOLES][sl] * (vp - self.phi[s, HOLES][sl])
        te = self.contact[s, ELECTRONS][sl] * (vn - self.phi[s, ELECTRONS][sl])
        if self.claws is not None and self.claws.active(s):
            th = self.claws.term(s, HOLES, vp - self.phi[s, HOLES][sl], self.contact[s, HOLES][sl])[0]
            te = self.claws.term(s, ELECTRONS, vn - self.phi[s, ELECTRONS][sl], self.contact[s, ELECTRONS][sl])[0]
        if self.metal is not None:                       # Gate F6: g·(φ_m − φ) at free metal nodes
            th, te = _mtl.patch_terms(self, s, sl, vp, vn, th, te)
        return th, te

    def _fela_contact_law(self):
        """For the loss analysis: (s, c) -> callable(delta, gc) giving the contact current term on a face with a
        contact law, or None (PC3D's ohmic formula). None overall when no law is set."""
        if self.claws is None:
            return None
        claws = self.claws

        def law(s, c):
            if not claws.active(s):
                return None
            return lambda delta, gc: np.asarray(claws.term(s, c, delta, gc)[0], float)
        return law

    def _fela_minority(self):
        """s -> the MS minority path's free-energy loss per node (W/cm²), or None."""
        if not solver_has_minority(self):
            return None
        return lambda s: solver_minority_recombination(self, s)[1]

    def _cslopes(self, s, sl):
        """Contact conductances in the Jacobian at index sl of face s: PC3D's gc, or the contact-law slopes."""
        if self.claws is None or not self.claws.active(s):
            gh, ge = self.contact[s, HOLES][sl], self.contact[s, ELECTRONS][sl]
        else:
            vp, vn = self._contact_potentials()
            gh = self.claws.jacobian_slope(s, HOLES, vp - self.phi[s, HOLES][sl], self.contact[s, HOLES][sl])
            ge = self.claws.jacobian_slope(s, ELECTRONS, vn - self.phi[s, ELECTRONS][sl], self.contact[s, ELECTRONS][sl])
        if self.skinrv is not None:                      # Gate F3: folded into the diagonal terms
            gh, ge = _srv.zero_contact_slopes(self, s, sl, gh, ge)
        if self.metal is not None:                       # Gate F6: the metal's diagonal slope
            gh, ge = _mtl.patch_slopes(self, s, sl, gh, ge)
        return gh, ge

    # ---------------------------------------------------------- Phase F Gate F3 hooks
    def _skinrv_ensure(self):
        """(Re)assemble the skin networks when the mode changed (or after a copy)."""
        self.skinrv.ensure(self)

    def _lateral_of(self, s, c, ph):
        """PC3D's lateral flow-in of carrier c on face s for the potential array ph (all nodes)."""
        save = self.phi[s, c].copy()
        try:
            self.phi[s, c] = ph
            return np.array([[self._lateral_flow_in(s, c, i, j) for j in range(self.ny)] for i in range(self.nx)])
        finally:
            self.phi[s, c] = save

    def _surface_flux_face(self, s, c):
        return np.array([[self._surface_flux(s, c, i, j) for j in range(self.ny)] for i in range(self.nx)])

    # ---------------------------------------------------------- Phase E Gate 14 hook (None = PC3D)
    def _skin_extra(self, s, g, sl=()):
        """Skin laws on side s at node index sl: (ΔR, ΔdR/dΓ) to add to PC3D's skin law, or None."""
        if self.skins is None:
            return None
        e = self.eq
        if self.sW is not None:                                  # reverse bias: the densities of the state
            p, n = _rev.densities(self, g, self.sW[s][sl])
        else:
            p, n = e.p0 + g, e.n0 + g
        return self.skins.rate_and_derivative(s, g, p, n, e.vt, self._ni2(g), self.jo1[s][sl], self.skin_mask[s][sl])

    # ---------------------------------------------------------- Phase E hooks (identity in PC3D mode)
    def _ni2(self, g):
        """n_i,eff² in the skin laws (J01, J02, Gsh): PC3D's n_i² by default, the local n_i,eff² with BGN, or a fixed reference (Physics.skin_nieff, Quokka3's SkinJ0nieff 'user-const')."""
        if self.bulk is not None and self.bulk.skin_ref2 is not None:
            return self.bulk.skin_ref2
        if self.bulk is None or not self.bulk.bgn_on:
            return self.eq.ni ** 2
        return self.bulk.nie2(g)

    def _dnp(self, g):
        if self.bulk is None or not self.bulk.variable_d:
            return self.dev.dn, self.dev.dp
        dn, dp = self.bulk.diffusivities(g)
        return (float(dn), float(dp)) if np.ndim(dn) == 0 else (dn, dp)

    def _nodal_flux_errors(self, nx, ny):
        """[VBA: Calculations.CalculateNodalFluxErrors] for i < nx, j < ny. Returns [surface, carrier, i, j]."""
        vp, vn = self._contact_potentials()
        err = np.zeros((2, 2, nx, ny))
        for i in range(nx):
            for j in range(ny):
                for s in (FRONT, REAR):
                    th, te = self._cterms(s, (i, j), vp, vn)
                    eh = self._surface_flux(s, HOLES, i, j) - self.sRecomb[s, i, j] + self._lateral_flow_in(s, HOLES, i, j)
                    if not (self.n_type and self.open_circuit):
                        eh += th / Q
                    ee = self._surface_flux(s, ELECTRONS, i, j) - self.sRecomb[s, i, j] + self._lateral_flow_in(s, ELECTRONS, i, j)
                    if not (self.p_type and self.open_circuit):
                        ee -= te / Q
                    if solver_has_minority(self):        # Gate F2: kept in open circuit
                        mh, me = solver_minority(self, s, (i, j))[:2]
                        eh += mh / Q
                        ee -= me / Q
                    err[s, HOLES, i, j], err[s, ELECTRONS, i, j] = eh, ee
        if self.skinrv is not None:                      # Gate F3: skin nodes take the vertical inflow
            self._skinrv_ensure()
            for (s, c) in self.skinrv.masks:
                full = _srv.flux_error_patch(self, s, c, np.zeros((self.nx, self.ny)))
                err[s, c] = np.where(self.skinrv.mask(s, c)[:nx, :ny], full[:nx, :ny], err[s, c])
        return err

    def _update_phi_node(self, i, j):
        e = self.eq
        if self.sW is not None:
            for s in (FRONT, REAR):
                lp, ln_, _, _ = _rev.logs(self, self.sGamma[s, i, j], (s, i, j))
                self.phi[s, HOLES, i, j] = self.sPsi[s, i, j] + e.vt * lp
                self.phi[s, ELECTRONS, i, j] = self.sPsi[s, i, j] - e.vt * ln_
            return
        for s in (FRONT, REAR):
            self.phi[s, HOLES, i, j] = st.phi_p(self.sGamma[s, i, j], self.sPsi[s, i, j], e)
            self.phi[s, ELECTRONS, i, j] = st.phi_n(self.sGamma[s, i, j], self.sPsi[s, i, j], e)

    # ---------------------------------------------------------- Jacobian pieces shared by local and surface Jacobians
    def _diag_terms(self, s, i, j):
        e = self.eq
        g = self.sGamma[s, i, j]
        d = _DnDp(*self._dnp(g))
        if self.sW is not None:
            _, _, p, n = _rev.logs(self, g, (s, i, j))
            v = _rev.junction(self, g, (s, i, j))
        else:
            p, n = e.p0 + g, e.n0 + g
            v = e.vt * np.log(p * n / self._ni2(g))
        gp = self.sGradP[s, i, j]
        a_g, a_p = self.abs_dgrad_gamma[i, j], self.abs_dgrad_psi[i, j]
        if s == FRONT:
            dfp_dg = d.dp * (-a_g + gp / e.vt); dfn_dg = d.dn * (-a_g - gp / e.vt)
        else:
            dfp_dg = d.dp * (-a_g - gp / e.vt); dfn_dg = d.dn * (-a_g + gp / e.vt)
        dfp_dp = d.dp * p * -a_p / e.vt
        dfn_dp = d.dn * n * a_p / e.vt
        dr_dg = ((self.jo1[s, i, j] / (Q * e.vt) * np.exp(v / e.vt) + self.jo2[s, i, j] / (2 * Q * e.vt) * np.exp(v / (2 * e.vt))
                  + self.gsh[s, i, j] / Q) * e.vt * (p + n) / (p * n))
        x = self._skin_extra(s, g, (i, j))
        if x is not None:
            dr_dg = dr_dg + x[1]
        dfp_dg, dfn_dg, dfp_dp, dfn_dp = fold_minority_slopes(self, s, (i, j), p, n, dfp_dg, dfn_dg, dfp_dp, dfn_dp, Q)
        if self.skinrv is not None:                      # Gate F3
            self._skinrv_ensure()
            cf = -1 / (8 * Q) * (3 / self.dx ** 2 + 3 / self.dy ** 2)
            dfp_dg, dfn_dg, dfp_dp, dfn_dp = _srv.fold_slopes(self, s, (i, j), p, n, dfp_dg, dfn_dg, dfp_dp, dfn_dp, cf)
        return p, n, dfp_dg, dfn_dg, dfp_dp, dfn_dp, dr_dg

    def _local_jacobian(self, s, i, j):
        """[VBA: Calculations.CalculateLocalJacobian] -> 2x2 [carrier, variable]"""
        e = self.eq
        cf = -1 / (8 * Q) * (3 / self.dx ** 2 + 3 / self.dy ** 2)
        p, n, dfp_dg, dfn_dg, dfp_dp, dfn_dp, dr_dg = self._diag_terms(s, i, j)
        gph, gpe = self._cslopes(s, (i, j))
        jac = np.zeros((2, 2))
        dfl = cf * self.quad[s, HOLES, i, j].sum()
        jac[HOLES, GAMMA] = dfp_dg - dr_dg + dfl * e.vt / p
        if not (self.n_type and self.open_circuit):
            jac[HOLES, GAMMA] -= gph / Q * e.vt / p
        jac[HOLES, PSI] = dfp_dp + dfl
        if not (self.n_type and self.open_circuit):
            jac[HOLES, PSI] -= gph / Q
        dfl = cf * self.quad[s, ELECTRONS, i, j].sum()
        jac[ELECTRONS, GAMMA] = dfn_dg - dr_dg - dfl * e.vt / n
        if not (self.p_type and self.open_circuit):
            jac[ELECTRONS, GAMMA] -= gpe / Q * e.vt / n
        jac[ELECTRONS, PSI] = dfn_dp + dfl
        if not (self.p_type and self.open_circuit):
            jac[ELECTRONS, PSI] += gpe / Q
        return jac

    # ---------------------------------------------------------- Solver.RefineLocal
    def _refine_local(self, update_psi):
        damping = 0.7
        nx, ny = self.nx, self.ny
        err = self._nodal_flux_errors(nx, ny)
        for j in range(ny):
            delta = np.zeros((2, 2, nx))
            for s in (FRONT, REAR):
                for i in range(nx):
                    jac = self._local_jacobian(s, i, j)
                    v1, v2 = err[s, HOLES, i, j], err[s, ELECTRONS, i, j]
                    a, b, c, dd = jac[0, 0], jac[0, 1], jac[1, 0], jac[1, 1]
                    det = a * dd - b * c
                    delta[s, GAMMA, i] = (-dd * v1 + b * v2) / det          # Functions.MSolve2x2
                    delta[s, PSI, i] = (c * v1 - a * v2) / det
            for i in range(nx):
                for s in (FRONT, REAR):
                    ng = self.sGamma[s, i, j] + damping * delta[s, GAMMA, i]
                    self.sGamma[s, i, j] = self.sGamma[s, i, j] / 2 if ng <= 0 else ng
                    if update_psi:
                        self.sPsi[s, i, j] += damping * delta[s, PSI, i]
                self._update_phi_node(i, j)

    # ---------------------------------------------------------- Solver.RefineSurfaces
    def _surface_jacobian(self, s):
        """[VBA: Calculations.CalculateSurfaceJacobian]"""
        e = self.eq
        nx, ny, dx, dy = self.nx, self.ny, self.dx, self.dy
        n = 2 * nx * ny
        m = np.zeros((n, n))
        cf = -1 / (8 * Q) * (3 / dx ** 2 + 3 / dy ** 2)
        xe = 1 / (8 * Q) * (3 / dx ** 2 - 1 / dy ** 2)
        ye = 1 / (8 * Q) * (3 / dy ** 2 - 1 / dx ** 2)
        co = 1 / (8 * Q) * (1 / dx ** 2 + 1 / dy ** 2)
        G = self.sGamma[s]
        for i in range(nx):
            for j in range(ny):
                il = i + 1 if i == 0 else i - 1
                ir = i - 1 if i == nx - 1 else i + 1
                jt = j + 1 if j == 0 else j - 1
                jb = j - 1 if j == ny - 1 else j + 1
                diag = 2 * (i * ny + j)
                col = lambda ii, jj, var: 2 * (ii * ny + jj) + var
                p, nn, dfp_dg, dfn_dg, dfp_dp, dfn_dp, dr_dg = self._diag_terms(s, i, j)
                gph, gpe = self._cslopes(s, (i, j))
                qh, qe = self.quad[s, HOLES, i, j], self.quad[s, ELECTRONS, i, j]
                rh, re_ = diag + HOLES, diag + ELECTRONS
                # holes
                dfl = cf * qh.sum()
                m[rh, diag + GAMMA] = dfp_dg - dr_dg + dfl * e.vt / p
                if not (self.n_type and self.open_circuit):
                    m[rh, diag + GAMMA] -= gph / Q * e.vt / p
                m[rh, diag + PSI] = dfp_dp + dfl
                if not (self.n_type and self.open_circuit):
                    m[rh, diag + PSI] -= gph / Q
                nbrs = ((xe * (qh[TL] + qh[BL]), il, j), (xe * (qh[TR] + qh[BR]), ir, j),
                        (ye * (qh[TL] + qh[TR]), i, jt), (ye * (qh[BL] + qh[BR]), i, jb),
                        (co * qh[TR], ir, jt), (co * qh[TL], il, jt), (co * qh[BL], il, jb), (co * qh[BR], ir, jb))
                if self.skinrv is not None and self.skinrv.active(s, HOLES) and self.skinrv.mask(s, HOLES)[i, j]:
                    nbrs = ()                            # Gate F3: the inflow's couplings are added below
                for f, ii, jj in nbrs:
                    m[rh, col(ii, jj, GAMMA)] += f * e.vt / (e.p0 + G[ii, jj])
                    m[rh, col(ii, jj, PSI)] += f
                # electrons
                dfl = cf * qe.sum()
                m[re_, diag + GAMMA] = dfn_dg - dr_dg - dfl * e.vt / nn
                if not (self.p_type and self.open_circuit):
                    m[re_, diag + GAMMA] -= gpe / Q * e.vt / nn
                m[re_, diag + PSI] = dfn_dp + dfl
                if not (self.p_type and self.open_circuit):
                    m[re_, diag + PSI] += gpe / Q
                nbrs = ((xe * (qe[TL] + qe[BL]), il, j), (xe * (qe[TR] + qe[BR]), ir, j),
                        (ye * (qe[TL] + qe[TR]), i, jt), (ye * (qe[BL] + qe[BR]), i, jb),
                        (co * qe[TR], ir, jt), (co * qe[TL], il, jt), (co * qe[BL], il, jb), (co * qe[BR], ir, jb))
                if self.skinrv is not None and self.skinrv.active(s, ELECTRONS) and self.skinrv.mask(s, ELECTRONS)[i, j]:
                    nbrs = ()
                for f, ii, jj in nbrs:
                    m[re_, col(ii, jj, GAMMA)] -= f * e.vt / (e.n0 + G[ii, jj])
                    m[re_, col(ii, jj, PSI)] += f
        if self.skinrv is not None:                      # Gate F3: the vertical inflow's couplings at skin rows
            self._skinrv_ensure()
            for c, eq0, sg in ((HOLES, e.p0, 1.0), (ELECTRONS, e.n0, -1.0)):
                if not self.skinrv.active(s, c):
                    continue
                ri, cj, f = _srv.neighbour_entries(self, s, c)
                for a_, b_, f_ in zip(ri, cj, f):
                    ib, jb_ = divmod(int(b_), ny)
                    m[2 * int(a_) + c, 2 * int(b_) + GAMMA] += sg * f_ * e.vt / (eq0 + G[ib, jb_])
                    m[2 * int(a_) + c, 2 * int(b_) + PSI] += f_
        if self.metal is not None:                       # Gate F6: the metal term's couplings at free metal rows
            _mtl.ensure(self)
            for c, eq0, sg in ((HOLES, e.p0, 1.0), (ELECTRONS, e.n0, -1.0)):
                if not self.metal.active(s, c):
                    continue
                ri, cj, f = _mtl.neighbour_entries(self, s, c)
                for a_, b_, f_ in zip(ri, cj, f):
                    ib, jb_ = divmod(int(b_), ny)
                    m[2 * int(a_) + c, 2 * int(b_) + GAMMA] += sg * f_ * e.vt / (eq0 + G[ib, jb_])
                    m[2 * int(a_) + c, 2 * int(b_) + PSI] += f_
        return m

    def _refine_surfaces(self):
        nx, ny = self.nx, self.ny
        n = 2 * nx * ny
        bw = 4 * ny + 7
        err = self._nodal_flux_errors(nx, ny)
        delta = np.zeros((2, 2, nx, ny))
        for s in (FRONT, REAR):
            v = np.zeros(n)
            for i in range(nx):
                for j in range(ny):
                    for c in (HOLES, ELECTRONS):
                        v[2 * (i * ny + j) + c] = err[s, c, i, j]
            m = self._surface_jacobian(s)
            v = lu_solve_banded(m, n, bw, v)
            for i in range(nx):
                for j in range(ny):
                    for c in (GAMMA, PSI):
                        delta[s, c, i, j] = -v[2 * (i * ny + j) + c]
        for i in range(nx):
            for j in range(ny):
                for s in (FRONT, REAR):
                    ng = self.sGamma[s, i, j] + delta[s, GAMMA, i, j]
                    self.sGamma[s, i, j] = self.sGamma[s, i, j] / 2 if ng <= 0 else ng
                    self.sPsi[s, i, j] += delta[s, PSI, i, j]
                self._update_phi_node(i, j)

    # ---------------------------------------------------------- Adjust2D
    def _interpolate_deltas(self, s, var, elem, edelta, damping):
        """[VBA: Adjust2D.InterpolateDeltas2D] elem 0-based; edelta[surface, variable, elementNode]"""
        b = self.el["boundaries"]
        e = self.eq
        if elem == 0:
            x0, dX = b[0] / 2, b[0]
        else:
            x0, dX = (b[elem - 1] + b[elem]) / 2, b[elem] - b[elem - 1]
        c0 = (edelta[s, var, elem + 1] + edelta[s, var, elem]) / 2
        c1 = (edelta[s, var, elem + 1] - edelta[s, var, elem]) / dX
        for i in range(self.el["el_lo"][elem], self.el["el_hi"][elem] + 1):
            for j in range(self.ny):
                dxm = i * 10 * self.dev.width / (self.nx - 1) - x0
                local = c0 + c1 * dxm
                if var == GAMMA:
                    ng = self.sGamma[s, i, j] + local
                    self.sGamma[s, i, j] = self.sGamma[s, i, j] / 2 if ng <= 0 else ng
                else:
                    if damping:
                        local = local * e.vt / (e.vt + abs(local))
                    self.sPsi[s, i, j] += local
                self._update_phi_node(i, j)

    def _update_element_recomb(self, s, elem):
        """[VBA: Adjust2D.UpdateElementRecombination2D] (j = 1 only)"""
        for i in range(self.el["el_lo"][elem], self.el["el_hi"][elem] + 1):
            self.sRecomb[s, i, 0] = self._surf_recomb_node(s, i, 0, self.sGamma[s, i, 0])

    def _increment_variable(self, s, var, node, delta):
        """[VBA: Adjust2D.IncrementVariable2D] node 0-based element node"""
        ed = np.zeros((2, 2, N_ELEMENT_NODES))
        ed[s, var, node] = delta
        if node > 0:
            self._interpolate_deltas(s, var, node - 1, ed, False)
            if var == GAMMA:
                self._update_element_recomb(s, node - 1)
        if node < N_ELEMENT_NODES - 1:
            self._interpolate_deltas(s, var, node, ed, False)
            if var == GAMMA:
                self._update_element_recomb(s, node)

    def _element_flux_errors(self):
        """[VBA: Adjust2D.ElementFluxErrors2D] -> vector of 16"""
        err = self._nodal_flux_errors(self.nx, 1)
        out = np.zeros(4 * N_ELEMENT_NODES)
        k = 0
        for s, c in ((FRONT, HOLES), (FRONT, ELECTRONS), (REAR, HOLES), (REAR, ELECTRONS)):
            for r in range(N_ELEMENT_NODES):
                lo, hi = self.el["reg_lo"][r], self.el["reg_hi"][r]
                w = self.el["alloc"][lo:hi + 1, r]
                tot = w.sum()
                out[k] = (w * err[s, c, lo:hi + 1, 0]).sum() / tot if tot > 0 else 0.0
                k += 1
        return out

    def _adjust_surfaces(self):
        """[VBA: Adjust2D.AdjustSurfaces2D]"""
        e = self.eq
        ne = N_ELEMENT_NODES
        jac = np.zeros((4 * ne, 4 * ne))
        self._surface_grad()
        f0 = self._element_flux_errors()
        d_gamma = 0.01 * st.function_gamma(self.voltage, 0.0, e) + e.n_min_eq     # FunctionDeltaGamma
        d_psi = 0.01 * e.vt                                                      # FunctionDeltaPsi
        for s, var, delta in ((FRONT, GAMMA, d_gamma), (FRONT, PSI, d_psi), (REAR, GAMMA, d_gamma), (REAR, PSI, d_psi)):
            for node in range(ne):
                save = (self.phi.copy(), self.sGamma[s].copy(), self.sPsi[s].copy(), self.sRecomb[s].copy())
                self._increment_variable(s, var, node, delta)
                self._calc_a() if s == FRONT else self._calc_b()
                self._surface_grad()
                f = self._element_flux_errors()
                jac[:, (2 * s + var) * ne + node] = (f - f0) / delta
                self.phi, self.sGamma[s], self.sPsi[s], self.sRecomb[s] = save
            self._calc_a() if s == FRONT else self._calc_b()
        neg = np.linalg.inv(jac) @ f0
        ed = np.zeros((2, 2, ne))
        ed[FRONT, GAMMA], ed[FRONT, PSI] = -neg[0:ne], -neg[ne:2 * ne]
        ed[REAR, GAMMA], ed[REAR, PSI] = -neg[2 * ne:3 * ne], -neg[3 * ne:4 * ne]
        for s in (FRONT, REAR):
            for var in (GAMMA, PSI):
                for elem in range(N_ELEMENTS):
                    self._interpolate_deltas(s, var, elem, ed, True)

    # ---------------------------------------------------------- Solver.SolveSurfaces
    def solve(self, voltage, gen, g_tot, open_circuit=False, convergence=1e-3, max_iterations=N_MAX_ITERATIONS):
        """Initialise (InitializeGammaPsi) and run SolveSurfaces. gen: (nx, nz) photogeneration, cm^-3 s^-1;
        g_tot: total generation per area as PC3D reports it (cm^-2 s^-1)."""
        gen = np.asarray(gen, dtype=float)
        self.open_circuit = open_circuit
        self._initialize(voltage)
        n_loops = 4
        self._nodal_conductances(open_circuit)
        self._calc_c(gen)
        self._calc_ab()
        for _ in range(n_loops):
            self._surface_grad(); self._surface_recombination(); self._refine_local(False); self._calc_ab()
        self._real_gamma(); self._recombination()
        previous, errors, converged, it = 1.0, [], False, 0
        for it in range(1, max_iterations + 1):
            save_r = self.r_tot
            self._grad_gamma_psi(); self._calc_c(gen); self._calc_ab()
            self._adjust_surfaces(); self._calc_ab()
            for _ in range(n_loops):
                self._surface_grad(); self._surface_recombination(); self._refine_local(True); self._calc_ab()
            self._real_gamma(); self._recombination()
            if not math.isfinite(self.r_tot):               # the iteration left the finite numbers: stop here
                return self.finish(voltage, gen, g_tot, open_circuit, False, it, errors, None)
            den = max(save_r, g_tot)
            err = abs((self.r_tot - save_r) / den) if den != 0 else 1.0
            errors.append(err)
            if err < convergence and previous < 2 * convergence:
                converged = True
                break
            if err > 1000:
                break
            previous = err
        self._surface_grad(); self._surface_recombination(); self._refine_surfaces(); self._calc_ab()
        self._real_gamma(); self._recombination()
        newton = None
        if getattr(getattr(self, "numerics", None), "outer", "pc3d") == "newton":    # numerics Gate N10
            from .outer_newton import polish
            newton = polish(self, gen, voltage, pc3d_converged=converged)
            converged = converged or newton["converged"] or bool(newton.get("equilibrium", False))
        return self.finish(voltage, gen, g_tot, open_circuit, converged, it, errors, newton)

    def finish(self, voltage, gen, g_tot, open_circuit, converged, it, errors, newton):
        """The end of :meth:`solve` on the present state: contact Voc, terminal current, loss analysis and the result
        (also used by the voltage continuation)."""
        voc = (self._contact_average(HOLES) - self._contact_average(ELECTRONS))
        if open_circuit and solver_has_minority(self):  # Gate F2: the kept contacts carry current
            vp, vn = self._contact_potentials()
            voc = vp - self._contact_average(ELECTRONS) if self.p_type else self._contact_average(HOLES) - vn
        j_term = Q * (g_tot - self.r_tot)
        fela = self.free_energy(gen, None if open_circuit else j_term) if converged else None
        return Result2D(voltage=voltage, open_circuit=open_circuit, converged=converged, iterations=it,
                        j_terminal=j_term, r_tot=self.r_tot, g_tot=g_tot, voc_contacts=voc,
                        gamma=self.vGamma.copy(), surf_gamma=self.sGamma[:, :, 0].copy(),
                        surf_psi=self.sPsi[:, :, 0].copy(), errors=errors, r_defect=self.r_defect, fela=fela,
                        newton=newton)

    def free_energy(self, gen, j_terminal):
        """[VBA: Calculations.FreeEnergyAnalysis] on the current solution (2D arrays carry PC3D's two y rows)."""
        from .defects import free_energy
        d = self.dev
        self._grad_gamma_psi()
        r3 = lambda a: np.repeat(np.asarray(a, float)[:, None, :], self.ny, axis=1)
        z3 = np.zeros((self.nx, self.ny, self.nz))
        grads = (r3(self.vGradGX), z3, r3(self.vGradGZ), r3(self.vGradPX), z3, r3(self.vGradPZ))
        return free_energy(eq=self.eq, dn=d.dn, dp=d.dp, height=d.height, dx=self.dx, dy=self.dy, b3d=False,
                           gamma=r3(self.vGamma), gen=r3(gen), recomb=r3(self.vRecomb), grads=grads, sigma=self.sigma,
                           quad=self.quad, phi=self.phi, s_gamma=self.sGamma, s_psi=self.sPsi, s_recomb=self.sRecomb,
                           contact=self.contact, open_circuit=self.open_circuit, voltage=self.voltage,
                           rs=d.series_r, j_terminal=j_terminal, contact_law=self._fela_contact_law(),
                           minority_power=self._fela_minority(), skin=_srv.fela_skin(self), metal=_mtl.fela_metal(self))

    def _contact_average(self, c):
        """[VBA: Functions.ContactAverage] over both surfaces, all nodes contacted for carrier c."""
        vs, ws = 0.0, 0.0
        for s in (FRONT, REAR):
            ph = self.phi[s, c] if self.skinrv is None else _srv.phi_for_contacts(self, s, c)   # Gate F3: φ_s
            for i in range(self.nx):
                for j in range(self.ny):
                    if self.contact[s, c, i, j] > 0:
                        w = 1.0
                        if i in (0, self.nx - 1):
                            w *= 0.5
                        if j in (0, self.ny - 1):
                            w *= 0.5
                        vs += w * ph[i, j]; ws += w
        return vs / ws if ws > 0 else 0.0

    def voc_estimate(self, g_tot):
        """[VBA: Functions.VocEstimate] with surface-averaged J01: the flat-band starting voltage of a Voc solve. With a
        lifetime table set by :meth:`use_table` the table's bulk term replaces or adds to PC3D's
        (:func:`picaflor.iv.voc_estimate_table`)."""
        from .iv import voc_estimate, voc_estimate_table
        d = self.dev
        if self.tau_table is not None:
            return voc_estimate_table(g_tot, self.surface_j01(), self.eq, d.height, d.tau_n, d.tau_p, d.ca, *self.tau_table)
        return voc_estimate(g_tot, self.surface_j01(), self.eq, d.height, d.tau_n, d.tau_p, d.ca)

    def surface_j01(self):
        """Sum of the surface-averaged J01 of the two surfaces, A/cm²."""
        return _surf_avg(self.jo1[FRONT]) + _surf_avg(self.jo1[REAR])


class _DnDp:
    """(dn, dp) holder so the Jacobian code reads d.dn, d.dp as before."""
    __slots__ = ("dn", "dp")

    def __init__(self, dn, dp):
        self.dn, self.dp = dn, dp


def lu_solve_banded(m, n, bw, v):
    """Banded LU without pivoting, then forward/back substitution.  [VBA: Solver.LUSolve]"""
    m = m.copy(); v = v.copy()
    hbw = (bw - 1) // 2
    for i in range(n):
        nmax = min(n - 1, i + hbw)
        for j in range(i + 1, nmax + 1):
            if m[j, i] != 0:
                m[j, i] = m[j, i] / m[i, i]
                m[j, i + 1:nmax + 1] -= m[j, i] * m[i, i + 1:nmax + 1]
    for i in range(n):
        nmin = max(0, i - hbw)
        v[i] -= m[i, nmin:i] @ v[nmin:i]
    for i in range(n - 1, -1, -1):
        nmax = min(n - 1, i + hbw)
        v[i] -= m[i, i + 1:nmax + 1] @ v[i + 1:nmax + 1]
        v[i] /= m[i, i]
    return v


def _trap2(a):
    """Volume average over (x, z) with half weights on boundary nodes.  [VBA: Functions.VolumeAverage]"""
    wx = np.ones(a.shape[0]); wx[[0, -1]] = 0.5
    wz = np.ones(a.shape[1]); wz[[0, -1]] = 0.5
    return float(wx @ a @ wz / ((a.shape[0] - 1) * (a.shape[1] - 1)))


def _surf_avg(a):
    """Surface average over (x, y) with half weights on edge nodes.  [VBA: Functions.SurfaceAverage]"""
    nx, ny = a.shape
    wx = np.ones(nx); wx[[0, -1]] = 0.5
    wy = np.ones(ny); wy[[0, -1]] = 0.5
    s = float(wx @ a @ wy)
    if nx - 1 > 1:
        s /= nx - 1
    if ny - 1 > 1:
        s /= ny - 1
    return s

"""PC3D's 3D electrical solver, transliterated from the v1.7 VBA and vectorised over surface nodes.

Routines (VBA): Calc3D.* (CalculateA3D/B3D/C3D, CalculateRealGamma3D, CalculateGradGammaPsi3D,
CalculateSurfaceGradGammaPsi3D), Adjust3D.* (AdjustSurfaces3D: coarse finite-difference Newton on 4 x 4 element
nodes per surface, 64 unknowns), Calculations.CalculateTransforms (3D branch), CalculateNodalConductances
(effective area W·L), CalculateNodalFluxErrors, CalculateLocalJacobian, CalculateSurfaceJacobian,
Solver.SolveSurfaces (8 loops in 3D), RefineLocal, RefineSurfaces and LUSolve (no pivoting, bandwidth 4·Ny+7).

Vectorising changes the order of floating-point sums only; the sequence of operations per iteration is PC3D's.
The 2D path stays in solver2d.py (Calc2D/Adjust2D), which PC3D uses whenever Requires3D is false.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import math

import numpy as np

from . import reverse as _rev
from . import fourier as fz
from . import materials as mat
from . import state as st
from .device import SurfaceNodes
from .solver2d import element_layout, FRONT, REAR, HOLES, ELECTRONS, GAMMA, PSI, N_ELEMENTS, N_ELEMENT_NODES, \
    N_MAX_ITERATIONS
from .units import PI, Q
from .contacts import (fold_minority_slopes, solver_has_minority, solver_minority,  # Gate F2
                       solver_minority_recombination)
from . import metal as _mtl                                                       # Gate F6
from . import skinrv as _srv                                                     # Gate F3

TR, TL, BL, BR = 0, 1, 2, 3


@dataclass
class Device3D:
    """Input of :class:`Solver3D` in solver units (cm, s, A); :class:`picaflor.simulate.Simulation` builds it."""
    width: float          #: W, cm
    length: float         #: L, cm
    height: float         #: H, cm
    doping: float         #: signed doping, cm⁻³ (≥ 0 p-type)
    ni: float             #: intrinsic density, cm⁻³
    vt: float             #: thermal voltage, V
    dn: float             #: electron diffusivity, cm²/s
    dp: float             #: hole diffusivity, cm²/s
    tau_n: float          #: SRH electron lifetime, s
    tau_p: float          #: SRH hole lifetime, s
    ca: float             #: Auger coefficient, cm⁶/s
    front: SurfaceNodes   #: mapped on (hx+1, hy+1)
    rear: SurfaceNodes
    hx: int = 20          #: harmonics along x
    hy: int = 20          #: harmonics along y
    hz: int = 20          #: harmonics along z
    defects: object = None   #: defects.DefectSpec, or None
    series_r: float = 0.0    #: ohm cm2, enters FELA only
    physics: object = None   #: physics.Physics (extension switches), None = PC3D v1.7
    contact_rho: object = None  #: (front, rear) contact ρc in Ω cm² for the MIS / ρ_v laws

    @property
    def eq(self):
        """Equilibrium state of the bulk."""
        return mat.equilibrium(self.doping, self.ni, self.vt)


@dataclass
class Result3D:
    """One converged (or abandoned) 3D solve; fields as :class:`picaflor.solver2d.Result2D` with a y axis."""
    voltage: float           #: contact voltage V of the solve, V
    open_circuit: bool       #: True for a Voc-mode solve
    converged: bool          #: True if the convergence test was met
    iterations: int          #: outer iterations used
    j_terminal: float        #: q·(G_tot − R_tot), A/cm²
    r_tot: float             #: total recombination per area, cm⁻² s⁻¹
    g_tot: float             #: total generation per area, cm⁻² s⁻¹
    voc_contacts: float      #: contact-averaged φp − φn, V
    gamma: np.ndarray        #: Γ(x, y, z), cm⁻³, shape (nx, ny, nz)
    surf_gamma: np.ndarray   #: Γ on the surfaces, cm⁻³, shape (2, nx, ny)
    surf_psi: np.ndarray     #: Ψ on the surfaces, V, shape (2, nx, ny)
    errors: list = field(default_factory=list)   #: convergence error after each outer iteration
    r_defect: float = 0.0    #: defect part of the bulk recombination, cm^-2 s^-1
    fela: dict = None        #: FreeEnergyAnalysis, None if not converged
    newton: dict = None      #: Numerics(outer="newton"): converged, steps, gmres, residual


def _xf(a, mx, my=None, mz=None):
    """Apply matrices along axes 0, 1, 2 of a 3D array (None = identity)."""
    if mx is not None:
        a = np.tensordot(mx, a, axes=(1, 0))
    if my is not None:
        a = np.moveaxis(np.tensordot(my, a, axes=(1, 1)), 0, 1)
    if mz is not None:
        a = np.moveaxis(np.tensordot(mz, a, axes=(1, 2)), 0, 2)
    return a


class Solver3D:
    """PC3D 3D solver (Calc3D/Adjust3D). Call ``solve(V, G(x, y, z), G_tot, open_circuit, convergence)``."""

    def __init__(self, dev: Device3D):
        self.dev = d = dev
        self.eq = e = dev.eq
        from .simodels import bulk_physics
        self.bulk = bulk_physics(d, d.physics)          # Phase E models (Gate 13); None = PC3D v1.7
        if self.bulk is not None:
            self.eq = e = self.bulk.eq
        self.p_type, self.n_type = e.p_type, not e.p_type
        self.nx, self.ny, self.nz = d.hx + 1, d.hy + 1, d.hz + 1
        self.dx = d.width / (self.nx - 1)
        self.dy = d.length / (self.ny - 1)
        F, R = d.front, d.rear
        self.jo1 = np.stack([F.jo1, R.jo1]); self.jo2 = np.stack([F.jo2, R.jo2]); self.gsh = np.stack([F.gsh, R.gsh])
        self.sigma = np.stack([F.sigma, R.sigma])
        self.contact = np.zeros((2, 2, self.nx, self.ny))
        self.contact[FRONT, HOLES], self.contact[FRONT, ELECTRONS] = F.gcp, F.gcn
        self.contact[REAR, HOLES], self.contact[REAR, ELECTRONS] = R.gcp, R.gcn
        from .contacts import ContactLaws                # Phase E Gate 16 (None = PC3D v1.7)
        self.claws = ContactLaws.from_physics(d.physics, (self.contact[FRONT, HOLES], self.contact[REAR, HOLES]),
                                              (self.contact[FRONT, ELECTRONS], self.contact[REAR, ELECTRONS]), self.eq.vt,
                                              d.contact_rho, self.eq.p_type)
        from .skins import SkinLaws                      # Phase E Gate 14 (None = PC3D v1.7)
        self.skins = SkinLaws.from_physics(d.physics)
        if self.skins is not None:
            self.skin_mask = np.stack([self.skins.mask((self.contact[s, HOLES] > 0) | (self.contact[s, ELECTRONS] > 0))
                                       for s in (FRONT, REAR)])
        self.skinrv = _srv.SkinRV.from_physics(d.physics, self.sigma, self.eq.vt)   # Phase F Gate F3 (None = PC3D)
        self.metal = _mtl.Metal.from_physics(d.physics, self.contact, self.dx, self.dy, True)   # Gate F6 (None = PC3D)
        self.elx = element_layout(d.width, self.nx)
        self.ely = element_layout(d.length, self.ny)
        nx, ny = self.nx, self.ny
        self.IL = np.array([1 if i == 0 else i - 1 for i in range(nx)])
        self.IR = np.array([nx - 2 if i == nx - 1 else i + 1 for i in range(nx)])
        self.JT = np.array([1 if j == 0 else j - 1 for j in range(ny)])
        self.JB = np.array([ny - 2 if j == ny - 1 else j + 1 for j in range(ny)])
        self._transforms()
        self.bulk_defects = None
        self.dgdr = None
        if d.defects is not None and d.defects.any:
            from .defects import BulkDefects, delta_gamma_delta_r
            self.dgdr = delta_gamma_delta_r(d.width, d.length, d.height, d.hx, d.hy, d.hz, self.inv_l2, self.eq,
                                            d.dn, d.dp)
            self.bulk_defects = BulkDefects(d.defects, d.width, d.length, d.height, self.nx, self.ny, self.nz,
                                            self.eq, self.dgdr)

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
            self.dgdr = delta_gamma_delta_r(d.width, d.length, d.height, d.hx, d.hy, d.hz, self.inv_l2, self.eq,
                                            d.dn, d.dp)
            self.bulk_defects = BulkDefects(d.defects, d.width, d.length, d.height, self.nx, self.ny, self.nz,
                                            self.eq, self.dgdr)

    # ------------------------------------------------------------------ CalculateTransforms (3D)
    def _transforms(self):
        d, e = self.dev, self.eq
        tau_ref = self.tau_reference
        if tau_ref is None:                              # PC3D: the device lifetime of the minority carrier
            inv_l2 = 1 / (d.dn * d.tau_n) if self.p_type else 1 / (d.dp * d.tau_p)
        else:                                            # use_reference_lifetime (a lifetime table, ER7)
            inv_l2 = 1 / (d.dn * tau_ref) if self.p_type else 1 / (d.dp * tau_ref)
        self.inv_l2 = max(inv_l2, 1.0)
        hx, hy, hz = d.hx, d.hy, d.hz
        self.f2rX, self.r2fX = fz.f2r(hx), fz.r2f(hx)
        self.f2rY, self.r2fY = fz.f2r(hy), fz.r2f(hy)
        self.f2rZ, self.r2fZ = fz.f2r(hz), fz.r2f(hz)
        f2r2X, f2r2Y = self.f2rX * self.r2fX, self.f2rY * self.r2fY
        km = np.arange(hx + 1) * PI / d.width
        kn = np.arange(hy + 1) * PI / d.length
        kmn2 = km[:, None] ** 2 + kn[None, :] ** 2
        kg = np.sqrt(kmn2 + self.inv_l2)
        kp = np.sqrt(kmn2)
        H = d.height
        fk = kg * fz.cosh_c(kg * H) / fz.sinh_c(kg * H)
        self.abs_dgrad_gamma = f2r2X @ fk @ f2r2Y.T
        fk = np.where(kp == 0, 1.0, kp * fz.cosh_c(kp * H) / np.where(kp == 0, 1.0, fz.sinh_c(kp * H)))
        self.abs_dgrad_psi = f2r2X @ fk @ f2r2Y.T
        z = fz.node_positions(hz, H)
        self.z = z
        shp = (hx + 1, hy + 1, self.nz)
        self.SgA, self.SgB, self.CgA, self.CgB = (np.zeros(shp) for _ in range(4))
        self.SpA, self.SpB, self.CpA, self.CpB = (np.zeros(shp) for _ in range(4))
        for m in range(hx + 1):
            for n in range(hy + 1):
                self.SgA[m, n], self.SgB[m, n], self.CgA[m, n], self.CgB[m, n] = fz.depth_terms(kg[m, n], H, z)
                self.SpA[m, n], self.SpB[m, n], self.CpA[m, n], self.CpB[m, n] = fz.depth_terms(kp[m, n], H, z)
        self.sinX = fz.sin_terms(hx, d.width)
        self.sinY = fz.sin_terms(hy, d.length)
        self.sinZ = fz.sin_terms(hz, H)
        p = np.arange(hz + 1)
        self.kmnp2 = kmn2[:, :, None] + (p[None, None, :] * PI / H) ** 2
        self.cos_pi_p = np.cos(PI * p)

    # ------------------------------------------------------------------ InitializeGammaPsi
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
        self.phi = np.zeros((2, 2, nx, ny))
        self.phi[:, HOLES] = php
        self.phi[:, ELECTRONS] = phn
        self.sGamma = np.full((2, nx, ny), g)
        self.sPsi = np.full((2, nx, ny), p)
        self.sW = None                                           # reverse bias (picaflor.reverse): ln(n_min/n_min,0) on the surfaces
        self.vGamma = np.full((nx, ny, nz), g)
        z3 = np.zeros((nx, ny, nz))
        self.vGGX, self.vGGY, self.vGGZ = z3.copy(), z3.copy(), z3.copy()
        self.vGPX, self.vGPY, self.vGPZ = z3.copy(), z3.copy(), z3.copy()
        self.vRecomb = z3.copy()
        self.sRecomb = np.zeros((2, nx, ny))
        self.sGradG = np.zeros((2, nx, ny)); self.sGradP = np.zeros((2, nx, ny))
        self.r_tot = 0.0
        self.r_defect = 0.0
        if self.bulk_defects is not None:
            self.bulk_defects.reset()

    def _contact_potentials(self):
        return (0.0, -self.voltage) if self.p_type else (self.voltage, 0.0)

    # ------------------------------------------------------------------ CalculateNodalConductances
    def _nodal_conductances(self, open_circuit):
        sig = self.sigma.copy()
        if open_circuit:
            area = self.dev.width * self.dev.length               # 3D: deviceWidth * deviceLength
            for s in (FRONT, REAR):
                pos = (sig[s] > 0) & (self.contact[s, HOLES] > 0)
                sig[s] = np.where(pos, sig[s] * (1 + self.contact[s, HOLES] * area), sig[s])
                neg = (sig[s] < 0) & (self.contact[s, ELECTRONS] > 0)
                sig[s] = np.where(neg, sig[s] * (1 + self.contact[s, ELECTRONS] * area), sig[s])
        IL, IR, JT, JB = self.IL, self.IR, self.JT, self.JB
        q = np.zeros((2, 2, self.nx, self.ny, 4))
        for s in (FRONT, REAR):
            a = sig[s]
            c = a
            quads = {TR: (c, a[IR, :], a[IR][:, JT], a[:, JT]),
                     TL: (c, a[:, JT], a[IL][:, JT], a[IL, :]),
                     BL: (c, a[IL, :], a[IL][:, JB], a[:, JB]),
                     BR: (c, a[:, JB], a[IR][:, JB], a[IR, :])}
            for k, v in quads.items():
                mn = np.minimum(np.minimum(v[0], v[1]), np.minimum(v[2], v[3]))
                mxv = np.maximum(np.maximum(v[0], v[1]), np.maximum(v[2], v[3]))
                avg = (v[0] + v[1] + v[2] + v[3]) / 4
                q[s, HOLES, :, :, k] = np.where(mn <= 0, 0.0, avg)
                q[s, ELECTRONS, :, :, k] = np.where(mxv >= 0, 0.0, avg)
        self.quad = q

    # ------------------------------------------------------------------ Calc3D
    def _r2f2(self, s):
        return self.r2fX @ s @ self.r2fY.T

    def _f2r2(self, f):
        return self.f2rX @ f @ self.f2rY.T

    def _calc_c(self, gen):
        e, d = self.eq, self.dev
        rg = self.vRecomb - gen
        psi_factor = e.vt * (d.dn - d.dp) / (d.dn * d.dp)
        gamma_factor = (e.p0 - e.n0) / (2 * e.vt)
        gg = self.vGGX * self.vGPX + self.vGGY * self.vGPY + self.vGGZ * self.vGPZ
        qpsi = (rg * psi_factor - 2 * gg) / (e.n0 + e.p0 + 2 * self.vGamma)
        qgam = rg / mat.d_amb(d.dn, d.dp) - gamma_factor * qpsi - self.vGamma * self.inv_l2
        if self.bulk is not None and self.bulk.variable_d:      # Phase E: D_n(Γ), D_p(Γ) in the source terms
            qgam, qpsi = self.bulk.q_terms(self.vGamma, rg, (self.vGGX, self.vGGY, self.vGGZ),
                                           (self.vGPX, self.vGPY, self.vGPZ), self.inv_l2)
        fqg = _xf(qgam, self.r2fX, self.r2fY, self.r2fZ)
        fqp = _xf(qpsi, self.r2fX, self.r2fY, self.r2fZ)
        self.psi_co = fqp[0, 0, 0]
        self.fGC = fqg / (self.kmnp2 + self.inv_l2)
        self.fPC = np.where(self.kmnp2 > 0, fqp / np.where(self.kmnp2 > 0, self.kmnp2, 1.0), 0.0)
        cp = self.cos_pi_p[None, None, :]
        self.csum = {"gF": self.fGC.sum(2), "gR": (self.fGC * cp).sum(2),
                     "pF": self.fPC.sum(2), "pR": (self.fPC * cp).sum(2)}

    def _calc_a(self):
        self.fGA = self._r2f2(self.sGamma[FRONT]) + self.csum["gF"]
        self.fPA = self._r2f2(self.sPsi[FRONT]) + self.csum["pF"]

    def _calc_b(self):
        self.fGB = self._r2f2(self.sGamma[REAR]) + self.csum["gR"]
        self.fPB = self._r2f2(self.sPsi[REAR]) + self.csum["pR"]

    def _calc_ab(self):
        self._calc_a(); self._calc_b()

    def _real_gamma(self):
        save = self.vGamma
        vc = _xf(self.fGC, self.f2rX, self.f2rY, self.f2rZ)
        ab = self.fGA[:, :, None] * self.SgA + self.fGB[:, :, None] * self.SgB
        new = _xf(ab, self.f2rX, self.f2rY) - vc
        if self.sW is not None:                                  # reverse bias (picaflor.reverse): the series as it comes
            self.vGamma = new
            return
        self.vGamma = np.where(new <= 0, save / 2, new)

    def _grad_gamma_psi(self):
        sx, sy, sz = self.sinX, self.sinY, self.sinZ
        fx, fy, fzm = self.f2rX, self.f2rY, self.f2rZ
        ab = -self.fGA[:, :, None] * self.SgA - self.fGB[:, :, None] * self.SgB
        self.vGGX = _xf(ab, sx, fy) + _xf(self.fGC, sx, fy, fzm)
        self.vGGY = _xf(ab, fx, sy) + _xf(self.fGC, fx, sy, fzm)
        ab = -self.fGA[:, :, None] * self.CgA + self.fGB[:, :, None] * self.CgB
        self.vGGZ = _xf(ab, fx, fy) + _xf(self.fGC, fx, fy, sz)
        ab = -self.fPA[:, :, None] * self.SpA - self.fPB[:, :, None] * self.SpB
        self.vGPX = _xf(ab, sx, fy) + _xf(self.fPC, sx, fy, fzm)
        self.vGPY = _xf(ab, fx, sy) + _xf(self.fPC, fx, sy, fzm)
        ab = -self.fPA[:, :, None] * self.CpA + self.fPB[:, :, None] * self.CpB
        self.vGPZ = (_xf(ab, fx, fy) + _xf(self.fPC, fx, fy, sz)
                     + self.psi_co * (self.z - 0.5 * self.dev.height)[None, None, :])

    def _surface_grad(self):
        h = self.dev.height
        self.sGradG[FRONT] = self._f2r2(-self.fGA * self.CgA[:, :, 0] + self.fGB * self.CgB[:, :, 0])
        self.sGradP[FRONT] = self._f2r2(-self.fPA * self.CpA[:, :, 0] + self.fPB * self.CpB[:, :, 0]) - 0.5 * self.psi_co * h
        self.sGradG[REAR] = self._f2r2(-self.fGA * self.CgA[:, :, -1] + self.fGB * self.CgB[:, :, -1])
        self.sGradP[REAR] = self._f2r2(-self.fPA * self.CpA[:, :, -1] + self.fPB * self.CpB[:, :, -1]) + 0.5 * self.psi_co * h

    # ------------------------------------------------------------------ recombination
    def _srec(self, s, g):
        e = self.eq
        v = e.vt * np.log(((e.p0 + g) * (e.n0 + g)) / self._ni2(g))
        r = (self.jo1[s] * (np.exp(v / e.vt) - 1) / Q + self.jo2[s] * (np.exp(v / (2 * e.vt)) - 1) / Q
             + self.gsh[s] * v / Q)
        x = self._skin_extra(s, g)
        return r if x is None else r + x[0]

    def _surface_recombination(self):
        gf, gr = self.sGamma[FRONT], self.sGamma[REAR]
        if self.sW is not None:                                  # reverse bias (picaflor.reverse)
            self.sRecomb = np.stack([self._srec_w(FRONT, gf), self._srec_w(REAR, gr)])
            return
        self.sRecomb = np.stack([self._srec(FRONT, gf), self._srec(REAR, gr)])

    def _srec_w(self, s, g):
        """_srec of face s with the junction voltage from the reverse-bias state."""
        e = self.eq
        v = _rev.junction(self, g, s)
        r = (self.jo1[s] * (np.exp(v / e.vt) - 1) / Q + self.jo2[s] * (np.exp(v / (2 * e.vt)) - 1) / Q
             + self.gsh[s] * v / Q)
        x = self._skin_extra(s, g)
        return r if x is None else r + x[0]

    def _recombination(self):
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
            self.r_defect = _vol_avg(rd) * d.height
        self._surface_recombination()
        self.r_tot = (_surf_avg(self.sRecomb[FRONT]) + _surf_avg(self.sRecomb[REAR])
                      + _vol_avg(self.vRecomb) * d.height)
        if solver_has_minority(self):                    # Gate F2: MS minority path = contact recombination
            self.r_tot = self.r_tot + sum(_surf_avg(solver_minority_recombination(self, s)[0]) for s in (FRONT, REAR))

    # ------------------------------------------------------------------ fluxes (all nodes at once)
    def _lateral_flow_in(self, s, c):
        dx, dy = self.dx, self.dy
        IL, IR, JT, JB = self.IL, self.IR, self.JT, self.JB
        ph = self.phi[s, c]
        q = self.quad[s, c]
        out = np.zeros_like(ph)
        for k, ix, jy in ((TR, IR, JT), (TL, IL, JT), (BL, IL, JB), (BR, IR, JB)):
            qk = q[:, :, k]
            p_i_jy = ph[:, jy]
            p_ix_j = ph[ix, :]
            p_ix_jy = ph[ix][:, jy]
            term = (qk * dx / dy * (3 * (p_i_jy - ph) + (p_ix_jy - p_ix_j)) / 8
                    + qk * dy / dx * (3 * (p_ix_j - ph) + (p_ix_jy - p_i_jy)) / 8)
            out = out + np.where(qk != 0, term, 0.0)
        return out / (Q * dx * dy)

    def _surface_flux(self, s, c):
        e = self.eq
        g, gg, gp = self.sGamma[s], self.sGradG[s], self.sGradP[s]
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

    # ------------------------------------------------------------------ Phase F Gate F3 hooks
    def _skinrv_ensure(self):
        """(Re)assemble the skin networks when the mode changed (or after a copy)."""
        self.skinrv.ensure(self)

    def _lateral_of(self, s, c, ph):
        save = self.phi[s, c].copy()
        try:
            self.phi[s, c] = ph
            return Solver3D._lateral_flow_in(self, s, c)
        finally:
            self.phi[s, c] = save

    def _surface_flux_face(self, s, c):
        return self._surface_flux(s, c)

    # ------------------------------------------------------------------ Phase E Gate 14 hook (None = PC3D)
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

    # ------------------------------------------------------------------ Phase E hooks (identity in PC3D mode)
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
        return self.bulk.diffusivities(g)

    def _nodal_flux_errors(self):
        vp, vn = self._contact_potentials()
        err = np.zeros((2, 2, self.nx, self.ny))
        for s in (FRONT, REAR):
            th, te = self._cterms(s, (slice(None), slice(None)), vp, vn)
            eh = self._surface_flux(s, HOLES) - self.sRecomb[s] + self._lateral_flow_in(s, HOLES)
            if not (self.n_type and self.open_circuit):
                eh = eh + th / Q
            ee = self._surface_flux(s, ELECTRONS) - self.sRecomb[s] + self._lateral_flow_in(s, ELECTRONS)
            if not (self.p_type and self.open_circuit):
                ee = ee - te / Q
            if solver_has_minority(self):                # Gate F2: kept in open circuit
                mh, me = solver_minority(self, s, (slice(None), slice(None)))[:2]
                eh = eh + mh / Q
                ee = ee - me / Q
            if self.skinrv is not None:                  # Gate F3: skin nodes take the vertical inflow
                self._skinrv_ensure()
                if self.skinrv.active(s, HOLES):
                    eh = _srv.flux_error_patch(self, s, HOLES, eh)
                if self.skinrv.active(s, ELECTRONS):
                    ee = _srv.flux_error_patch(self, s, ELECTRONS, ee)
            err[s, HOLES], err[s, ELECTRONS] = eh, ee
        return err

    def _update_phi(self, mask=None):
        e = self.eq
        if self.sW is not None:                                  # reverse bias (picaflor.reverse)
            lp, ln_, _, _ = _rev.logs(self, self.sGamma)
            php, phn = self.sPsi + e.vt * lp, self.sPsi - e.vt * ln_
        else:
            php = st.phi_p(self.sGamma, self.sPsi, e)
            phn = st.phi_n(self.sGamma, self.sPsi, e)
        if mask is None:
            self.phi[:, HOLES], self.phi[:, ELECTRONS] = php, phn
        else:
            self.phi[:, HOLES][:, mask] = php[:, mask]
            self.phi[:, ELECTRONS][:, mask] = phn[:, mask]

    # ------------------------------------------------------------------ Jacobian pieces
    def _diag_terms(self, s):
        e = self.eq
        g = self.sGamma[s]
        d = _DnDp(*self._dnp(g))
        if self.sW is not None:                                  # reverse bias (picaflor.reverse)
            _, _, p, n = _rev.logs(self, g, s)
            v = _rev.junction(self, g, s)
        else:
            p, n = e.p0 + g, e.n0 + g
            v = e.vt * np.log(p * n / self._ni2(g))
        gp = self.sGradP[s]
        a_g, a_p = self.abs_dgrad_gamma, self.abs_dgrad_psi
        if s == FRONT:
            dfp_dg = d.dp * (-a_g + gp / e.vt); dfn_dg = d.dn * (-a_g - gp / e.vt)
        else:
            dfp_dg = d.dp * (-a_g - gp / e.vt); dfn_dg = d.dn * (-a_g + gp / e.vt)
        dfp_dp = d.dp * p * -a_p / e.vt
        dfn_dp = d.dn * n * a_p / e.vt
        dr_dg = ((self.jo1[s] / (Q * e.vt) * np.exp(v / e.vt) + self.jo2[s] / (2 * Q * e.vt) * np.exp(v / (2 * e.vt))
                  + self.gsh[s] / Q) * e.vt * (p + n) / (p * n))
        x = self._skin_extra(s, g)
        if x is not None:
            dr_dg = dr_dg + x[1]
        dfp_dg, dfn_dg, dfp_dp, dfn_dp = fold_minority_slopes(self, s, (slice(None), slice(None)), p, n, dfp_dg,
                                                              dfn_dg, dfp_dp, dfn_dp, Q)
        if self.skinrv is not None:                      # Gate F3
            self._skinrv_ensure()
            cf = -1 / (8 * Q) * (3 / self.dx ** 2 + 3 / self.dy ** 2)
            dfp_dg, dfn_dg, dfp_dp, dfn_dp = _srv.fold_slopes(self, s, (slice(None), slice(None)), p, n, dfp_dg,
                                                              dfn_dg, dfp_dp, dfn_dp, cf)
        return p, n, dfp_dg, dfn_dg, dfp_dp, dfn_dp, dr_dg

    def _local_jacobian(self, s):
        e = self.eq
        cf = -1 / (8 * Q) * (3 / self.dx ** 2 + 3 / self.dy ** 2)
        p, n, dfp_dg, dfn_dg, dfp_dp, dfn_dp, dr_dg = self._diag_terms(s)
        gph, gpe = self._cslopes(s, (slice(None), slice(None)))
        dfl = cf * self.quad[s, HOLES].sum(-1)
        a = dfp_dg - dr_dg + dfl * e.vt / p
        b = dfp_dp + dfl
        if not (self.n_type and self.open_circuit):
            a = a - gph / Q * e.vt / p
            b = b - gph / Q
        dfl = cf * self.quad[s, ELECTRONS].sum(-1)
        c = dfn_dg - dr_dg - dfl * e.vt / n
        dd = dfn_dp + dfl
        if not (self.p_type and self.open_circuit):
            c = c - gpe / Q * e.vt / n
            dd = dd + gpe / Q
        return a, b, c, dd

    def _refine_local(self, update_psi):
        damping = 0.7
        err = self._nodal_flux_errors()
        for s in (FRONT, REAR):
            a, b, c, dd = self._local_jacobian(s)
            v1, v2 = err[s, HOLES], err[s, ELECTRONS]
            det = a * dd - b * c
            dg = (-dd * v1 + b * v2) / det
            dp = (c * v1 - a * v2) / det
            ng = self.sGamma[s] + damping * dg
            self.sGamma[s] = np.where(ng <= 0, self.sGamma[s] / 2, ng)
            if update_psi:
                self.sPsi[s] = self.sPsi[s] + damping * dp
        self._update_phi()

    # ------------------------------------------------------------------ RefineSurfaces
    def _surface_jacobian(self, s):
        n = 2 * self.nx * self.ny
        m = np.zeros((n, n))
        self._jacobian_entries(s, lambda r, c, v: m.__setitem__((r, c), v),
                               lambda r, c, v: np.add.at(m, (r, c), v))
        return m

    def _jacobian_entries(self, s, put, add):
        """[VBA: Calculations.CalculateSurfaceJacobian] the entries of face s's surface Newton matrix:
        ``put(rows, cols, values)`` for the diagonal 2×2 blocks, then ``add(rows, cols, values)`` for each of the
        eight neighbour terms in turn (the sparse surface solver collects them into a sparse matrix)."""
        e = self.eq
        nx, ny, dx, dy = self.nx, self.ny, self.dx, self.dy
        cf = -1 / (8 * Q) * (3 / dx ** 2 + 3 / dy ** 2)
        xe = 1 / (8 * Q) * (3 / dx ** 2 - 1 / dy ** 2)
        ye = 1 / (8 * Q) * (3 / dy ** 2 - 1 / dx ** 2)
        co = 1 / (8 * Q) * (1 / dx ** 2 + 1 / dy ** 2)
        G = self.sGamma[s]
        ii, jj = np.meshgrid(np.arange(nx), np.arange(ny), indexing="ij")
        base = 2 * (ii * ny + jj)
        IL, IR, JT, JB = self.IL[ii], self.IR[ii], self.JT[jj], self.JB[jj]
        p, nn, dfp_dg, dfn_dg, dfp_dp, dfn_dp, dr_dg = self._diag_terms(s)
        gph, gpe = self._cslopes(s, (slice(None), slice(None)))
        for c in (HOLES, ELECTRONS):
            qq = self.quad[s, c]
            row = base + c
            dfl = cf * qq.sum(-1)
            if c == HOLES:
                dgg = dfp_dg - dr_dg + dfl * e.vt / p
                dpp = dfp_dp + dfl
                if not (self.n_type and self.open_circuit):
                    dgg = dgg - gph / Q * e.vt / p
                    dpp = dpp - gph / Q
            else:
                dgg = dfn_dg - dr_dg - dfl * e.vt / nn
                dpp = dfn_dp + dfl
                if not (self.p_type and self.open_circuit):
                    dgg = dgg - gpe / Q * e.vt / nn
                    dpp = dpp + gpe / Q
            put(row.ravel(), (base + GAMMA).ravel(), dgg.ravel())
            put(row.ravel(), (base + PSI).ravel(), dpp.ravel())
            nbrs = ((xe * (qq[..., TL] + qq[..., BL]), IL, jj), (xe * (qq[..., TR] + qq[..., BR]), IR, jj),
                    (ye * (qq[..., TL] + qq[..., TR]), ii, JT), (ye * (qq[..., BL] + qq[..., BR]), ii, JB),
                    (co * qq[..., TR], IR, JT), (co * qq[..., TL], IL, JT), (co * qq[..., BL], IL, JB),
                    (co * qq[..., BR], IR, JB))
            if self.skinrv is not None and self.skinrv.active(s, c):     # Gate F3: the inflow's own couplings
                nm = self.skinrv.mask(s, c)
                nbrs = tuple((np.where(nm, 0.0, f), ni, nj) for f, ni, nj in nbrs)
            eq0 = e.p0 if c == HOLES else e.n0
            sgn = 1.0 if c == HOLES else -1.0
            dens = None if self.sW is None else (p if c == HOLES else nn)     # reverse bias (picaflor.reverse)
            for f, ni, nj in nbrs:
                col = 2 * (ni * ny + nj)
                den = (eq0 + G[ni, nj]) if dens is None else dens[ni, nj]
                add(row.ravel(), (col + GAMMA).ravel(), (sgn * f * e.vt / den).ravel())
                add(row.ravel(), (col + PSI).ravel(), f.ravel())
            if self.skinrv is not None and self.skinrv.active(s, c):
                ri, cj, f = _srv.neighbour_entries(self, s, c)
                den = (eq0 + G.ravel()[cj]) if dens is None else dens.ravel()[cj]     # Gate TR5 part D
                add(2 * ri + c, 2 * cj + GAMMA, sgn * f * e.vt / den)
                add(2 * ri + c, 2 * cj + PSI, f)
            if self.metal is not None:                   # Gate F6: the metal term's couplings
                _mtl.ensure(self)
                if self.metal.active(s, c):
                    ri, cj, f = _mtl.neighbour_entries(self, s, c)
                    den = (eq0 + G.ravel()[cj]) if dens is None else dens.ravel()[cj]     # Gate TR5 part E
                    add(2 * ri + c, 2 * cj + GAMMA, sgn * f * e.vt / den)
                    add(2 * ri + c, 2 * cj + PSI, f)

    def _surface_solve(self, s, v):
        """Solve face s's surface Newton system for the right-hand side v: PC3D's dense matrix and banded LU without
        pivoting; the same elimination on band storage (Numerics.surface_solver = "banded", bit-identical); or
        the same matrix sparse with SuperLU ("sparse", experimental: it can differ from PC3D's result by more than 1e-10 on
        ill-conditioned surfaces)."""
        num = getattr(self, "numerics", None)
        if num is not None and num.surface_solver == "banded":
            from .sparse_surface import band_surface_solve
            return band_surface_solve(self, s, v)
        if num is not None and num.surface_solver == "sparse":
            from .sparse_surface import sparse_surface_solve
            return sparse_surface_solve(self, s, v)
        n = 2 * self.nx * self.ny
        return lu_solve_banded(self._surface_jacobian(s), n, 4 * self.ny + 7, v)

    def _refine_surfaces(self):
        nx, ny = self.nx, self.ny
        n = 2 * nx * ny
        bw = 4 * ny + 7
        err = self._nodal_flux_errors()
        delta = np.zeros((2, 2, nx, ny))
        for s in (FRONT, REAR):
            v = np.zeros(n)
            v[0::2] = err[s, HOLES].ravel()
            v[1::2] = err[s, ELECTRONS].ravel()
            v = self._surface_solve(s, v)
            delta[s, GAMMA] = -v[0::2].reshape(nx, ny)
            delta[s, PSI] = -v[1::2].reshape(nx, ny)
        ng = self.sGamma + delta[:, GAMMA]
        self.sGamma = np.where(ng <= 0, self.sGamma / 2, ng)
        self.sPsi = self.sPsi + delta[:, PSI]
        self._update_phi()

    # ------------------------------------------------------------------ Adjust3D
    def _interpolate_deltas(self, s, var, ex, ey, ed, damping):
        """[VBA: Adjust3D.InterpolateDeltas3D] ex, ey 0-based elements; ed[surface, variable, node x, node y]"""
        bx, by = self.elx["boundaries"], self.ely["boundaries"]
        e = self.eq
        if ex == 0:
            x0, dX = bx[0] / 2, bx[0]
        else:
            x0, dX = (bx[ex - 1] + bx[ex]) / 2, bx[ex] - bx[ex - 1]
        if ey == 0:
            y0, dY = by[0] / 2, by[0]
        else:
            y0, dY = (by[ey - 1] + by[ey]) / 2, by[ey] - by[ey - 1]
        d = ed[s, var]
        rb, lb, rt, lt = d[ex + 1, ey + 1], d[ex, ey + 1], d[ex + 1, ey], d[ex, ey]
        c0 = (rb + lb + rt + lt) / 4
        c1 = (rb - lb + rt - lt) / (2 * dX)
        c2 = (rb + lb - rt - lt) / (2 * dY)
        c3 = (rb - lb - rt + lt) / (dX * dY)
        i0, i1 = self.elx["el_lo"][ex], self.elx["el_hi"][ex] + 1
        j0, j1 = self.ely["el_lo"][ey], self.ely["el_hi"][ey] + 1
        dxm = np.arange(i0, i1) * 10 * self.dev.width / (self.nx - 1) - x0
        dym = np.arange(j0, j1) * 10 * self.dev.length / (self.ny - 1) - y0
        local = c0 + c1 * dxm[:, None] + c2 * dym[None, :] + c3 * dxm[:, None] * dym[None, :]
        if var == GAMMA:
            old = self.sGamma[s, i0:i1, j0:j1]
            ng = old + local
            self.sGamma[s, i0:i1, j0:j1] = np.where(ng <= 0, old / 2, ng)
        else:
            if damping:
                local = local * e.vt / (e.vt + np.abs(local))
            self.sPsi[s, i0:i1, j0:j1] = self.sPsi[s, i0:i1, j0:j1] + local
        g, p = self.sGamma[:, i0:i1, j0:j1], self.sPsi[:, i0:i1, j0:j1]
        self.phi[:, HOLES, i0:i1, j0:j1] = st.phi_p(g, p, e)
        self.phi[:, ELECTRONS, i0:i1, j0:j1] = st.phi_n(g, p, e)

    def _update_element_recomb(self, s, ex, ey):
        i0, i1 = self.elx["el_lo"][ex], self.elx["el_hi"][ex] + 1
        j0, j1 = self.ely["el_lo"][ey], self.ely["el_hi"][ey] + 1
        self.sRecomb[s, i0:i1, j0:j1] = self._srec_block(s, i0, i1, j0, j1)

    def _srec_block(self, s, i0, i1, j0, j1):
        e = self.eq
        g = self.sGamma[s, i0:i1, j0:j1]
        v = e.vt * np.log(((e.p0 + g) * (e.n0 + g)) / self._ni2(g))
        r = (self.jo1[s, i0:i1, j0:j1] * (np.exp(v / e.vt) - 1) / Q
             + self.jo2[s, i0:i1, j0:j1] * (np.exp(v / (2 * e.vt)) - 1) / Q + self.gsh[s, i0:i1, j0:j1] * v / Q)
        x = self._skin_extra(s, g, (slice(i0, i1), slice(j0, j1)))
        return r if x is None else r + x[0]

    def _increment_variable(self, s, var, nx_, ny_, delta):
        ne = N_ELEMENT_NODES
        ed = np.zeros((2, 2, ne, ne))
        ed[s, var, nx_, ny_] = delta
        for ex, ey, ok in ((nx_ - 1, ny_ - 1, nx_ > 0 and ny_ > 0), (nx_, ny_ - 1, nx_ < ne - 1 and ny_ > 0),
                           (nx_ - 1, ny_, nx_ > 0 and ny_ < ne - 1), (nx_, ny_, nx_ < ne - 1 and ny_ < ne - 1)):
            if ok:
                self._interpolate_deltas(s, var, ex, ey, ed, False)
                if var == GAMMA:
                    self._update_element_recomb(s, ex, ey)

    def _element_flux_errors(self):
        err = self._nodal_flux_errors()
        ne = N_ELEMENT_NODES
        out = np.zeros(4 * ne * ne)
        ax, ay = self.elx["alloc"], self.ely["alloc"]
        area = ax.sum(0)[:, None] * ay.sum(0)[None, :]
        k = 0
        for s, c in ((FRONT, HOLES), (FRONT, ELECTRONS), (REAR, HOLES), (REAR, ELECTRONS)):
            reg = ax.T @ err[s, c] @ ay
            out[k:k + ne * ne] = np.where(area > 0, reg / np.where(area > 0, area, 1.0), 0.0).ravel()
            k += ne * ne
        return out

    def _adjust_surfaces(self):
        e = self.eq
        ne = N_ELEMENT_NODES
        nn = ne * ne
        jac = np.zeros((4 * nn, 4 * nn))
        self._surface_grad()
        f0 = self._element_flux_errors()
        d_gamma = 0.01 * st.function_gamma(self.voltage, 0.0, e) + e.n_min_eq
        d_psi = 0.01 * e.vt
        for s, var, delta in ((FRONT, GAMMA, d_gamma), (FRONT, PSI, d_psi), (REAR, GAMMA, d_gamma), (REAR, PSI, d_psi)):
            for ix in range(ne):
                for iy in range(ne):
                    save = (self.phi.copy(), self.sGamma[s].copy(), self.sPsi[s].copy(), self.sRecomb[s].copy())
                    self._increment_variable(s, var, ix, iy, delta)
                    self._calc_a() if s == FRONT else self._calc_b()
                    self._surface_grad()
                    f = self._element_flux_errors()
                    jac[:, (2 * s + var) * nn + ix * ne + iy] = (f - f0) / delta
                    self.phi, self.sGamma[s], self.sPsi[s], self.sRecomb[s] = save
            self._calc_a() if s == FRONT else self._calc_b()
        neg = np.linalg.inv(jac) @ f0
        ed = np.zeros((2, 2, ne, ne))
        ed[FRONT, GAMMA] = -neg[0:nn].reshape(ne, ne)
        ed[FRONT, PSI] = -neg[nn:2 * nn].reshape(ne, ne)
        ed[REAR, GAMMA] = -neg[2 * nn:3 * nn].reshape(ne, ne)
        ed[REAR, PSI] = -neg[3 * nn:4 * nn].reshape(ne, ne)
        for s in (FRONT, REAR):
            for var in (GAMMA, PSI):
                for ex in range(N_ELEMENTS):
                    for ey in range(N_ELEMENTS):
                        self._interpolate_deltas(s, var, ex, ey, ed, True)

    # ------------------------------------------------------------------ SolveSurfaces
    def solve(self, voltage, gen, g_tot, open_circuit=False, convergence=1e-3, max_iterations=N_MAX_ITERATIONS):
        """Initialise (InitializeGammaPsi) and run SolveSurfaces. gen: (nx, ny, nz) photogeneration, cm⁻³ s⁻¹;
        g_tot: total generation per area as PC3D reports it (cm⁻² s⁻¹). Returns a :class:`Result3D`."""
        gen = np.asarray(gen, dtype=float)
        self.open_circuit = open_circuit
        self._initialize(voltage)
        n_loops = 8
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
        voc = self._contact_average(HOLES) - self._contact_average(ELECTRONS)
        if open_circuit and solver_has_minority(self):  # Gate F2: the kept contacts carry current
            vp, vn = self._contact_potentials()
            voc = vp - self._contact_average(ELECTRONS) if self.p_type else self._contact_average(HOLES) - vn
        j_term = Q * (g_tot - self.r_tot)
        fela = self.free_energy(gen, None if open_circuit else j_term) if converged else None
        return Result3D(voltage=voltage, open_circuit=open_circuit, converged=converged, iterations=it,
                        j_terminal=j_term, r_tot=self.r_tot, g_tot=g_tot, voc_contacts=voc,
                        gamma=self.vGamma.copy(), surf_gamma=self.sGamma.copy(), surf_psi=self.sPsi.copy(),
                        errors=errors, r_defect=self.r_defect, fela=fela,
                        newton=newton)

    def free_energy(self, gen, j_terminal):
        """[VBA: Calculations.FreeEnergyAnalysis] on the current solution."""
        from .defects import free_energy
        d = self.dev
        self._grad_gamma_psi()
        grads = (self.vGGX, self.vGGY, self.vGGZ, self.vGPX, self.vGPY, self.vGPZ)
        return free_energy(eq=self.eq, dn=d.dn, dp=d.dp, height=d.height, dx=self.dx, dy=self.dy, b3d=True,
                           gamma=self.vGamma, gen=gen, recomb=self.vRecomb, grads=grads, sigma=self.sigma,
                           quad=self.quad, phi=self.phi, s_gamma=self.sGamma, s_psi=self.sPsi, s_recomb=self.sRecomb,
                           contact=self.contact, open_circuit=self.open_circuit, voltage=self.voltage,
                           rs=d.series_r, j_terminal=j_terminal, contact_law=self._fela_contact_law(),
                           minority_power=(None if not solver_has_minority(self)
                                           else (lambda s: solver_minority_recombination(self, s)[1])),
                           skin=_srv.fela_skin(self), metal=_mtl.fela_metal(self))

    def _contact_average(self, c):
        wx = np.ones(self.nx); wx[[0, -1]] = 0.5
        wy = np.ones(self.ny); wy[[0, -1]] = 0.5
        w = wx[:, None] * wy[None, :]
        vs = ws = 0.0
        for s in (FRONT, REAR):
            mask = self.contact[s, c] > 0
            ph = self.phi[s, c] if self.skinrv is None else _srv.phi_for_contacts(self, s, c)   # Gate F3: φ_s
            vs += float((w * ph)[mask].sum()); ws += float(w[mask].sum())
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
    __slots__ = ("dn", "dp")

    def __init__(self, dn, dp):
        self.dn, self.dp = dn, dp


def lu_solve_banded(m, n, bw, v):
    """Banded LU without pivoting (Doolittle, in place), then forward and back substitution. [VBA: Solver.LUSolve]"""
    m = m.copy(); v = v.copy()
    hbw = (bw - 1) // 2
    for i in range(n):
        nmax = min(n - 1, i + hbw)
        if nmax > i:
            col = m[i + 1:nmax + 1, i]
            nzm = col != 0
            if nzm.any():
                col = np.where(nzm, col / m[i, i], 0.0)
                m[i + 1:nmax + 1, i] = np.where(nzm, col, m[i + 1:nmax + 1, i])
                m[i + 1:nmax + 1, i + 1:nmax + 1] -= np.outer(col, m[i, i + 1:nmax + 1])
    for i in range(n):
        nmin = max(0, i - hbw)
        v[i] -= m[i, nmin:i] @ v[nmin:i]
    for i in range(n - 1, -1, -1):
        nmax = min(n - 1, i + hbw)
        v[i] -= m[i, i + 1:nmax + 1] @ v[i + 1:nmax + 1]
        v[i] /= m[i, i]
    return v


def _vol_avg(a):
    nx, ny, nz = a.shape
    wx = np.ones(nx); wx[[0, -1]] = 0.5
    wy = np.ones(ny); wy[[0, -1]] = 0.5
    wz = np.ones(nz); wz[[0, -1]] = 0.5
    s = float(np.einsum("i,j,k,ijk->", wx, wy, wz, a))
    return s / ((nx - 1) * (ny - 1) * (nz - 1))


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

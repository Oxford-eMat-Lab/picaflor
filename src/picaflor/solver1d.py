"""Laterally uniform (1D) PC3D solver: the single m = n = 0 lateral mode of PC3D's Fourier solution.

Bulk (spec §3, §7; P20 Eqs. 7–32)::

    Γ(z) = A·sinh(k(H−z))/sinh(kH) + B·sinh(kz)/sinh(kH) − Σp C̃Γp·cos(kp z),  k² = L⁻²
    Ψ(z) = AΨ·(H−z)/H + BΨ·z/H − Σp C̃Ψp·cos(kp z) − ½·CΨo·z(H−z)

with Q evaluated on the Nz = Mz+1 nodes as coded in CalculateC2D/3D.
Surfaces (spec §5.2–5.6): each surface node balances bulk flux − skin recombination + contact inflow
for holes and electrons. Lateral flow is zero in 1D.

Iteration: Picard on Q (as PC3D) with a full Newton solve of the 4 surface unknowns
(Γf, Ψf, Γr, Ψr) at each Picard step, iterated to tight tolerance. PC3D's own surface-iteration
schedule (coarse element Newton + local refinement, stop at 1e-3) needs lateral structure and is
ported with the 2D solver; here the converged solution of the same equations is returned.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from . import fourier as fz
from . import materials as mat
from . import state as st
from .units import PI, Q

#: With contact laws active, the surface Newton limits each Ψ step to this
#: many Vt, so a saturating MIS element cannot throw Ψ into its flat branch. Unused in PC3D mode.
PSI_STEP_CAP = 10.0


@dataclass
class Device1D:
    """Laterally uniform device in PC3D's internal units (cm, s, A, S)."""
    height: float                 #: H, cm
    doping: float                 #: signed, cm^-3 (>= 0 p-type)
    ni: float                     #: cm^-3
    vt: float                     #: V
    dn: float                     #: cm^2/s
    dp: float                     #: cm^2/s
    tau_n: float                  #: s
    tau_p: float                  #: s
    ca: float                     #: cm^6/s
    j01: tuple = (0.0, 0.0)       #: (front, rear) A/cm^2
    j02: tuple = (0.0, 0.0)       #: (front, rear) A/cm^2
    gsh: tuple = (0.0, 0.0)       #: (front, rear) S/cm^2
    gc_p: tuple = (0.0, 0.0)      #: hole contact conductance (front, rear), S/cm^2
    gc_n: tuple = (0.0, 0.0)      #: electron contact conductance (front, rear), S/cm^2
    mz: int = 20                  #: z harmonics (PC3D Auto default for thin wafers)
    physics: object = None        #: physics.Physics (extension switches), None = PC3D v1.7

    @property
    def eq(self) -> mat.Equilibrium:
        """Equilibrium state of the bulk."""
        return mat.equilibrium(self.doping, self.ni, self.vt)


@dataclass
class Solution1D:
    """One solve of the 1D (laterally uniform) solver."""
    voltage: float                #: contact voltage, V
    open_circuit: bool            #: True for a Voc-mode solve
    z: np.ndarray                 #: node depths, cm
    gamma: np.ndarray             #: excess carrier density Γ(z), cm⁻³
    psi_surf: tuple               #: Ψ at (front, rear), V
    gamma_surf: tuple             #: Γ at (front, rear), cm⁻³
    dgamma: np.ndarray            #: dΓ/dz, cm⁻⁴
    dpsi: np.ndarray              #: dΨ/dz, V/cm
    r_bulk: np.ndarray            #: bulk recombination rate, cm⁻³ s⁻¹
    r_surf: tuple                 #: surface recombination (front, rear), cm⁻² s⁻¹
    g_tot: float                  #: total generation, cm^-2 s^-1 (as supplied)
    r_tot: float                  #: total recombination, cm^-2 s^-1 (PC3D: trapezoid in z)
    j_terminal: float             #: q(G_tot − R_tot), A/cm^2 (PC3D's reported current)
    j_contact_n: float            #: electron current leaving through electron contacts, A/cm^2
    j_contact_p: float            #: hole current leaving through hole contacts, A/cm^2
    phi_p: tuple                  #: (front, rear)
    phi_n: tuple
    iterations: int               #: Picard iterations used
    info: dict = field(default_factory=dict)   #: diagnostics (includes "voc_contacts")

    @property
    def voc_contacts(self) -> float:
        """φp averaged over hole-contact surfaces − φn over electron-contact surfaces.
        [VBA: Functions.ContactAverage; Solver.Solve]"""
        return self.info["voc_contacts"]

    @property
    def converged(self) -> bool:
        """True if the outer iteration met its tolerance before max_picard."""
        return self.info["converged"]


class Solver1D:
    """Laterally uniform PC3D solver (a simple development solver; :class:`picaflor.simulate.Simulation` uses the 2D
    and 3D solvers). Solves the quasi-neutral equations in z with a Newton step on the four surface unknowns."""

    #: reverse bias: a contact-mode solve below 0 V uses the surface unknowns w = ln(n_min/n_min,0) (False: as before)
    reverse_bias = True
    _w = None                     #: (w_front, w_rear) during a reverse-bias surface evaluation (Gate TR6), else None

    def __init__(self, dev: Device1D):
        self.dev = dev
        self.eq = dev.eq
        from .simodels import bulk_physics
        self.bulk = bulk_physics(dev, dev.physics)      # Phase E models (Gate 13); None = PC3D v1.7
        from .skins import SkinLaws                      # Phase E Gate 14 (None = PC3D v1.7)
        self.skins = SkinLaws.from_physics(dev.physics)
        from .contacts import ContactLaws                # Phase E Gate 16 (None = PC3D v1.7)
        ph = dev.physics
        if ph is not None and (ph.skin_rv_front > 0 or ph.skin_rv_rear > 0):
            # Phase F Gate F3: no lateral current in 1D, so the skin's vertical resistance acts only under a contact,
            # in series with it: the same as contact_rv (gate log entry (7) of Phase F)
            import dataclasses as _dc
            rv_f, rv_r = ph.skin_rv_front, ph.skin_rv_rear
            ph = _dc.replace(ph, contact_rv_front=ph.contact_rv_front + rv_f, contact_rv_rear=ph.contact_rv_rear + rv_r,
                             skin_rv_front=0.0, skin_rv_rear=0.0)
        if ph is not None and (ph.metal_front > 0 or ph.metal_rear > 0):     # Gate F6
            raise ValueError("Physics.metal_* needs a 2D or 3D device: a 1D cell has no lateral extent for the metal")
        self.claws = ContactLaws.from_physics(ph, dev.gc_p, dev.gc_n, self.eq.vt, p_type=self.eq.p_type)
        if self.skins is not None:
            self.skin_mask = [bool(self.skins.mask(dev.gc_p[s] > 0 or dev.gc_n[s] > 0)) for s in (0, 1)]
        if self.bulk is not None:
            self.eq = self.bulk.eq
        e, d = self.eq, dev
        self.p_type = e.p_type
        # numerical splitting constant L^-2  [VBA: Calculations.CalculateTransforms]
        inv_l2 = 1 / (d.dn * d.tau_n) if self.p_type else 1 / (d.dp * d.tau_p)
        self.inv_l2 = max(inv_l2, 1.0)
        self.d_amb = mat.d_amb(d.dn, d.dp)
        m = d.mz
        self.z = fz.node_positions(m, d.height)
        self.f2r = fz.f2r(m)
        self.r2f = fz.r2f(m)
        self.sinz = fz.sin_terms(m, d.height)
        self.kp2 = (np.arange(m + 1) * PI / d.height) ** 2
        self.cos_pi_p = np.cos(PI * np.arange(m + 1))
        self.g_terms = fz.depth_terms(np.sqrt(self.inv_l2), d.height, self.z)
        self.p_terms = fz.depth_terms(0.0, d.height, self.z)

    # ---------------------------------------------------------------- bulk
    def _q_arrays(self, gamma, dgamma, dpsi, gen):
        """QΓ, QΨ on nodes.  [VBA: Calc2D.CalculateC2D; Calc3D.CalculateC3D]"""
        e, d = self.eq, self.dev
        if self._rev_bulk:                               # Gate TR6, reverse bias: the bulk laws at every Γ
            r = self._bulk_rate_below(gamma)
            if self.bulk is not None and self.bulk.variable_d:
                q_gamma, q_psi = self.bulk.q_terms(gamma, r - gen, (dgamma,), (dpsi,), self.inv_l2)
                return q_gamma, q_psi, r
        elif self.bulk is not None:
            r = self.bulk.recombination(gamma)
            if self.bulk.variable_d:
                q_gamma, q_psi = self.bulk.q_terms(gamma, r - gen, (dgamma,), (dpsi,), self.inv_l2)
                return q_gamma, q_psi, r
        else:
            r = mat.bulk_recombination(gamma, e, d.tau_n, d.tau_p, d.ca)
        rg = r - gen
        psi_factor = e.vt * (d.dn - d.dp) / (d.dn * d.dp)
        gamma_factor = (e.p0 - e.n0) / (2 * e.vt)
        q_psi = (rg * psi_factor - 2 * dgamma * dpsi) / (e.n0 + e.p0 + 2 * gamma)
        q_gamma = rg / self.d_amb - gamma_factor * q_psi - gamma * self.inv_l2
        return q_gamma, q_psi, r

    def _c_coeffs(self, q_gamma, q_psi):
        """C̃ coefficients and their front/rear sums.  [VBA: Calc2D.CalculateC2D; P20 Eqs. 19–21, 26–29]"""
        qg = self.r2f @ q_gamma
        qp = self.r2f @ q_psi
        cg = qg / (self.kp2 + self.inv_l2)
        cp = np.zeros_like(qp)
        cp[1:] = qp[1:] / self.kp2[1:]
        psi_co = qp[0]
        sums = (cg.sum(), (cg * self.cos_pi_p).sum(), cp.sum(), (cp * self.cos_pi_p).sum())
        return cg, cp, psi_co, sums

    def _surface_gradients(self, surf, sums, psi_co):
        """∂zΓ and ∂zΨ at front and rear from the A, B (cosh) terms only.
        [VBA: Calc2D.CalculateSurfaceGradGammaPsi2D]"""
        gf, pf, gr, pr = surf
        a_g, b_g = gf + sums[0], gr + sums[1]
        a_p, b_p = pf + sums[2], pr + sums[3]
        sa, sb, ca, cb = self.g_terms
        _, _, cap, cbp = self.p_terms
        h = self.dev.height
        dg_f = -a_g * ca[0] + b_g * cb[0]
        dg_r = -a_g * ca[-1] + b_g * cb[-1]
        dp_f = -a_p * cap[0] + b_p * cbp[0] - 0.5 * psi_co * h
        dp_r = -a_p * cap[-1] + b_p * cbp[-1] + 0.5 * psi_co * h
        return dg_f, dp_f, dg_r, dp_r

    def _bulk(self, surf, cg, cp, sums, psi_co):
        """Γ, ∂zΓ, ∂zΨ on all nodes.  [VBA: Calc2D.CalculateRealGamma2D; Calc2D.CalculateGradGammaPsi2D]"""
        gf, pf, gr, pr = surf
        a_g, b_g = gf + sums[0], gr + sums[1]
        a_p, b_p = pf + sums[2], pr + sums[3]
        sa, sb, ca, cb = self.g_terms
        _, _, cap, cbp = self.p_terms
        gamma = a_g * sa + b_g * sb - self.f2r @ cg
        dgamma = -a_g * ca + b_g * cb + self.sinz @ cg
        dpsi = -a_p * cap + b_p * cbp + self.sinz @ cp + psi_co * (self.z - 0.5 * self.dev.height)
        return gamma, dgamma, dpsi

    # ---------------------------------------------------------------- surfaces
    def _contact_potentials(self, v):
        """(V_p, V_n): p-type base (0, −V); n-type base (V, 0).  [VBA: Calculations.CalculateNodalFluxErrors]"""
        return (0.0, -v) if self.p_type else (v, 0.0)

    def _floating(self, open_circuit):
        """(Holes' contacts float, electrons' contacts float) for TLS blocked paths in open circuit."""
        if not open_circuit or self.claws is None or not any(f["tls"] is not None for f in self.claws.face):
            return False, False
        return (not self.p_type), self.p_type

    def _skin_extra(self, gamma, side):
        """Skin laws: (ΔR, ΔdR/dΓ) to add to PC3D's skin law, or None."""
        if self.skins is None:
            return None
        e = self.eq
        g = np.asarray(gamma, float)
        dr, ddr = self.skins.rate_and_derivative(side, g, e.p0 + g, e.n0 + g, e.vt, self._ni2(gamma),
                                                 self.dev.j01[side], self.skin_mask[side])
        return float(dr), float(ddr)

    def _skin_extra_w(self, gamma, side, p, n):
        """:meth:`_skin_extra` with the densities given (Gate TR6, reverse bias)."""
        if self.skins is None:
            return None
        e = self.eq
        dr, ddr = self.skins.rate_and_derivative(side, np.asarray(gamma, float), p, n, e.vt, self._ni2(gamma),
                                                 self.dev.j01[side], self.skin_mask[side])
        return float(dr), float(ddr)

    def _r_surf(self, gamma, side):
        x = self._skin_extra(gamma, side)
        r = self._r_surf_pc3d(gamma, side)
        return r if x is None else r + x[0]

    def _r_surf_pc3d(self, gamma, side):
        e, d = self.eq, self.dev
        if self.bulk is not None and (self.bulk.bgn_on or self.bulk.skin_ref2 is not None):
            v = e.vt * np.log((e.p0 + gamma) * (e.n0 + gamma) / self._ni2(gamma))   # local or fixed n_i,eff
            return (d.j01[side] * (np.exp(v / e.vt) - 1) / Q + d.j02[side] * (np.exp(v / (2 * e.vt)) - 1) / Q
                    + d.gsh[side] * v / Q)
        return (mat.surface_recombination_j01(gamma, d.j01[side], e)
                + mat.surface_recombination_j02_gsh(gamma, d.j02[side], d.gsh[side], e))

    def _dnp(self, g):
        if self.bulk is None or not self.bulk.variable_d:
            return self.dev.dn, self.dev.dp
        dn, dp = self.bulk.diffusivities(g)
        return float(dn), float(dp)

    def _ni2(self, g):
        if self.bulk is not None and self.bulk.skin_ref2 is not None:
            return self.bulk.skin_ref2
        if self.bulk is None or not self.bulk.bgn_on:
            return self.eq.ni ** 2
        return float(self.bulk.nie2(g))

    # ---------------------------------------------------------------- reverse bias (Gate TR6)
    _rev_bulk = False             #: the bulk laws at every Γ (set during a reverse-bias solve)

    def _m0(self):
        e = self.eq
        return e.n0 if e.p_type else e.p0

    def _dens(self, g, side):
        """(p, n, ln p, ln n) of a surface node; in a reverse-bias evaluation the minority density and its logarithm come
        from w (``self._w``), without forming n_min,0 + Γ (Gate TR6)."""
        e = self.eq
        if self._w is None:
            p, n = e.p0 + g, e.n0 + g
            return p, n, np.log(p), np.log(n)
        w = float(self._w[side])
        ew = np.exp(max(w, -700.0))
        if e.p_type:
            return e.p0 + g, e.n0 * ew, np.log1p(g / e.p0) + np.log(e.p0), w + np.log(e.n0)
        return e.p0 * ew, e.n0 + g, w + np.log(e.p0), np.log1p(g / e.n0) + np.log(e.n0)

    def _phis(self, g, psi, side):
        """(φ_p, φ_n) of a surface node: PC3D's (Γ <= 0 floored) or, in reverse bias, from the densities of w."""
        if self._w is None:
            return st.phi_p(g, psi, self.eq), st.phi_n(g, psi, self.eq)
        e = self.eq
        p, n, lp, ln = self._dens(g, side)
        return psi + e.vt * (lp - np.log(e.p0)), psi - e.vt * (ln - np.log(e.n0))

    def _r_surf_w(self, g, side):
        """Skin recombination in reverse bias: PC3D's J01, J02, G_sh terms at the junction voltage of the densities of w,
        plus the skin laws with those densities."""
        e, d = self.eq, self.dev
        p, n, lp, ln = self._dens(g, side)
        ni2 = self._ni2(g)
        v = e.vt * (lp + ln - np.log(ni2))
        r = (d.j01[side] * (np.exp(v / e.vt) - 1) / Q + d.j02[side] * (np.exp(v / (2 * e.vt)) - 1) / Q
             + d.gsh[side] * v / Q)
        if self.skins is not None:
            r = r + float(self.skins.rate_and_derivative(side, np.asarray(g, float), p, n, e.vt, ni2, d.j01[side],
                                                         self.skin_mask[side])[0])
        return float(r)

    def _bulk_rate_below(self, gamma):
        """The bulk rate at every Γ (below equilibrium a generation): the newer models with ``below=True``, PC3D's law
        with the densities kept above 1e-30 of their equilibrium values."""
        if self.bulk is not None:
            return self.bulk.recombination(gamma, below=True)
        e, d = self.eq, self.dev
        p = np.maximum(e.p0 + gamma, 1e-30 * e.p0)
        n = np.maximum(e.n0 + gamma, 1e-30 * e.n0)
        r = (p * n - e.ni ** 2) / ((p + e.ni) * d.tau_n + (n + e.ni) * d.tau_p)
        return r + d.ca * ((p ** 2 * n + n ** 2 * p) - (e.p0 ** 2 * e.n0 + e.n0 ** 2 * e.p0))

    def _flux_errors(self, surf, sums, psi_co, v, open_circuit):
        """Nodal flux errors (E_p, E_n) at front and rear, cm^-2 s^-1.
        [VBA: Calculations.CalculateNodalFluxErrors; Functions.SurfaceFlux]"""
        e, d = self.eq, self.dev
        dg_f, dp_f, dg_r, dp_r = self._surface_gradients(surf, sums, psi_co)
        vp, vn = self._contact_potentials(v)
        out = []
        for side, (g, p, dg, dpsi, sign) in enumerate(((surf[0], surf[1], dg_f, dp_f, 1.0),
                                                       (surf[2], surf[3], dg_r, dp_r, -1.0))):
            dn_, dp_ = self._dnp(g)
            if self._w is None:
                fp = sign * dp_ * (dg + (e.p0 + g) * dpsi / e.vt)
                fn = sign * dn_ * (dg - (e.n0 + g) * dpsi / e.vt)
                rs = self._r_surf(g, side)
                php, phn = st.phi_p(g, p, e), st.phi_n(g, p, e)
            else:                                        # Gate TR6, reverse bias: densities and potentials from w
                pd_, nd_ = self._dens(g, side)[:2]
                fp = sign * dp_ * (dg + pd_ * dpsi / e.vt)
                fn = sign * dn_ * (dg - nd_ * dpsi / e.vt)
                rs = self._r_surf_w(g, side)
                php, phn = self._phis(g, p, side)
            ep = fp - rs
            en = fn - rs
            th, te = d.gc_p[side] * (vp - php), d.gc_n[side] * (vn - phn)
            if self.claws is not None and self.claws.active(side):      # Gate 16 contact laws
                th = float(self.claws.term(side, 0, vp - php, d.gc_p[side])[0])
                te = float(self.claws.term(side, 1, vn - phn, d.gc_n[side])[0])
            if not (open_circuit and not self.p_type):      # hole contacts dropped only for n-type in Voc mode
                ep += th / Q
            if not (open_circuit and self.p_type):          # electron contacts dropped for p-type in Voc mode
                en -= te / Q
            if self.claws is not None and self.claws.minority_active(side):   # Gate F2, kept in open circuit
                mh, me = self.claws.minority(side, php, phn, vp, vn,
                                             d.gc_p[side], d.gc_n[side], *self._floating(open_circuit))[:2]
                ep += float(mh) / Q
                en -= float(me) / Q
            out += [ep, en]
        return np.array(out)

    def _jacobian(self, surf, sums, psi_co, open_circuit):
        """Analytic ∂(E_pf, E_nf, E_pr, E_nr)/∂(Γf, Ψf, Γr, Ψr) with Q frozen. Same terms as
        Calculations.CalculateLocalJacobian (bulk flux, ∂R_s/∂Γ, contacts), plus the front–rear coupling
        through the A, B coefficients that a 1D problem has."""
        e, d = self.eq, self.dev
        _, _, ca, cb = self.g_terms
        _, _, cap, cbp = self.p_terms
        dg_f, dp_f, dg_r, dp_r = self._surface_gradients(surf, sums, psi_co)
        gf, _, gr, _ = surf
        vt = e.vt
        # derivatives of the surface gradients
        dgf = np.array([-ca[0], 0.0, cb[0], 0.0])
        dgr = np.array([-ca[-1], 0.0, cb[-1], 0.0])
        dpf = np.array([0.0, -cap[0], 0.0, cbp[0]])
        dpr = np.array([0.0, -cap[-1], 0.0, cbp[-1]])
        unit_gf = np.array([1.0, 0, 0, 0])
        unit_gr = np.array([0, 0, 1.0, 0])
        jac = np.zeros((4, 4))
        for side, (g, dg_vec, dp_vec, dpsi, sign, unit_g) in enumerate(
                ((gf, dgf, dpf, dp_f, 1.0, unit_gf), (gr, dgr, dpr, dp_r, -1.0, unit_gr))):
            if self._w is None:
                p, n = e.p0 + g, e.n0 + g
            else:                                        # Gate TR6, reverse bias
                p, n, lp_, ln_ = self._dens(g, side)
            dn_, dp_ = self._dnp(g)
            # F_p = sign·Dp·(∂zΓ + p ∂zΨ/Vt) ; F_n = sign·Dn·(∂zΓ − n ∂zΨ/Vt)
            dfp = sign * dp_ * (dg_vec + (p * dp_vec + dpsi * unit_g) / vt)
            dfn = sign * dn_ * (dg_vec - (n * dp_vec + dpsi * unit_g) / vt)
            v = local_v = (vt * np.log(p * n / self._ni2(g)) if self._w is None
                           else vt * (lp_ + ln_ - np.log(self._ni2(g))))
            drs = ((d.j01[side] / (Q * vt) * np.exp(v / vt) + d.j02[side] / (2 * Q * vt) * np.exp(v / (2 * vt))
                    + d.gsh[side] / Q) * vt * (p + n) / (p * n)) * unit_g
            xs = self._skin_extra(g, side) if self._w is None else self._skin_extra_w(g, side, p, n)
            if xs is not None:
                drs = drs + xs[1] * unit_g
            row_p, row_n = dfp - drs, dfn - drs
            ig, ip = (0, 1) if side == 0 else (2, 3)
            gph, gpe = d.gc_p[side], d.gc_n[side]
            if self.claws is not None and self.claws.active(side):      # Gate 16 contact laws: slopes
                vp_, vn_ = self._contact_potentials(self._v_now)
                psi_s = surf[ip]
                php_, phn_ = self._phis(g, psi_s, side)
                gph = float(self.claws.jacobian_slope(side, 0, vp_ - php_, d.gc_p[side]))
                gpe = float(self.claws.jacobian_slope(side, 1, vn_ - phn_, d.gc_n[side]))
            if not (open_circuit and not self.p_type):
                row_p = row_p.copy()
                row_p[ig] -= gph / Q * vt / p
                row_p[ip] -= gph / Q
            if not (open_circuit and self.p_type):
                row_n = row_n.copy()
                row_n[ig] -= gpe / Q * vt / n
                row_n[ip] += gpe / Q
            if self.claws is not None and self.claws.minority_active(side):   # Gate F2 minority path
                vp_, vn_ = self._contact_potentials(self._v_now)
                psi_s = surf[ip]
                php_, phn_ = self._phis(g, psi_s, side)
                _, _, gmh, gme = self.claws.minority(side, php_, phn_, vp_, vn_,
                                                     d.gc_p[side], d.gc_n[side], *self._floating(open_circuit))
                row_p, row_n = row_p.copy(), row_n.copy()
                row_p[ig] -= float(gmh) / Q * vt / p
                row_p[ip] -= float(gmh) / Q
                row_n[ig] -= float(gme) / Q * vt / n
                row_n[ip] += float(gme) / Q
            jac[2 * side] = row_p
            jac[2 * side + 1] = row_n
        return jac

    def _newton_surfaces(self, surf, sums, psi_co, v, open_circuit, gamma_scale, tol=1e-14, max_iter=60):
        self._v_now = v                                  # the contact voltage, for the Gate 16 Jacobian slopes
        x = np.array(surf, dtype=float)
        for _ in range(max_iter):
            f0 = self._flux_errors(x, sums, psi_co, v, open_circuit)
            dx = np.linalg.solve(self._jacobian(x, sums, psi_co, open_circuit), -f0)
            if self.claws is not None:                   # Gate 16 only: limit Ψ steps (gate log entry (29))
                cap = PSI_STEP_CAP * self.eq.vt
                dx[[1, 3]] = np.clip(dx[[1, 3]], -cap, cap)
            x_new = x + dx
            for j in (0, 2):                                 # Γ must stay positive (VBA halves it)
                if x_new[j] <= 0:
                    x_new[j] = x[j] / 2
            step = max(abs(x_new[0] - x[0]), abs(x_new[2] - x[2])) / gamma_scale
            step = max(step, abs(x_new[1] - x[1]) / self.eq.vt, abs(x_new[3] - x[3]) / self.eq.vt)
            x = x_new
            if step <= tol:
                break
        return x

    def _newton_surfaces_w(self, surf, wv, sums, psi_co, v, open_circuit, tol=1e-14, max_iter=60):
        """Gate TR6: the surface Newton step below 0 V in (w_f, Ψ_f, w_r, Ψ_r), w = ln(n_min/n_min,0); the Jacobian's Γ
        columns times dΓ/dw = n_min; w steps at most max(5, |V|/(8 V_t)). Returns (surf with Γ, w)."""
        self._v_now = v
        m0, vt = self._m0(), self.eq.vt
        x = np.array(surf, dtype=float)
        w = np.array(wv, dtype=float)
        lim = max(5.0, abs(v) / vt / 8.0)
        for _ in range(max_iter):
            x[0], x[2] = m0 * np.expm1(w[0]), m0 * np.expm1(w[1])
            self._w = w
            try:
                f0 = self._flux_errors(x, sums, psi_co, v, open_circuit)
                jac = self._jacobian(x, sums, psi_co, open_circuit)
            finally:
                self._w = None
            nmin = m0 * np.exp(np.maximum(w, -700.0))
            jac[:, 0] *= nmin[0]
            jac[:, 2] *= nmin[1]
            dx = np.linalg.solve(jac, -f0)
            if self.claws is not None:
                cap = PSI_STEP_CAP * vt
                dx[[1, 3]] = np.clip(dx[[1, 3]], -cap, cap)
            dw = np.clip(dx[[0, 2]], -lim, lim)
            w = w + dw
            x[1] += dx[1]
            x[3] += dx[3]
            step = max(np.max(np.abs(dw)), abs(dx[1]) / vt, abs(dx[3]) / vt)
            if step <= tol:
                break
        x[0], x[2] = m0 * np.expm1(w[0]), m0 * np.expm1(w[1])
        return x, w

    # ---------------------------------------------------------------- driver
    def solve(self, voltage: float, generation, g_total: float | None = None,
              open_circuit: bool = False, tol: float = 1e-13, max_picard: int = 500) -> Solution1D:
        """Solve at contact voltage V (forward bias) with photogeneration on the Nz nodes (cm^-3 s^-1).
        g_total: total generation per area (cm^-2 s^-1); PC3D takes it from the optics.
        Default = H·trapezoid average of the nodal generation.
        In open-circuit mode the dissimilar contact is dropped (spec §5.6)."""
        e, d = self.eq, self.dev
        gen = np.broadcast_to(np.asarray(generation, dtype=float), self.z.shape).copy()
        if g_total is None:
            g_total = d.height * _trap_avg(gen)
        if voltage < 0.0 and not open_circuit and self.reverse_bias:     # Gate TR6
            return self._solve_reverse(voltage, gen, g_total, tol, max_picard)
        vp, vn = self._contact_potentials(voltage)
        # initial state: uniform splitting = V  [VBA: Solver.InitializeGammaPsi]
        g0 = max(st.function_gamma(vp, vn, e), e.n_min_eq)
        p0 = st.function_psi(vp, vn, e)
        surf = np.array([g0, p0, g0, p0])
        gamma = np.full_like(self.z, g0)
        dgamma = np.zeros_like(self.z)
        dpsi = np.zeros_like(self.z)
        it = 0
        for it in range(1, max_picard + 1):
            q_g, q_p, r = self._q_arrays(gamma, dgamma, dpsi, gen)
            cg, cp, psi_co, sums = self._c_coeffs(q_g, q_p)
            gamma_scale = max(np.max(np.abs(gamma)), surf[0], surf[2], e.n_min_eq)
            surf_new = self._newton_surfaces(surf, sums, psi_co, voltage, open_circuit, gamma_scale)
            gamma_new, dgamma, dpsi = self._bulk(surf_new, cg, cp, sums, psi_co)
            gamma_new = np.where(gamma_new <= 0, gamma / 2, gamma_new)
            scale = max(np.max(np.abs(gamma_new)), e.n_min_eq)
            change = max(np.max(np.abs(gamma_new - gamma)) / scale,
                         abs(surf_new[0] - surf[0]) / scale, abs(surf_new[2] - surf[2]) / scale,
                         np.max(np.abs(surf_new[[1, 3]] - surf[[1, 3]])) / e.vt)
            gamma, surf = gamma_new, surf_new
            if change < tol:
                break
        # final consistent recombination and terminal quantities
        r_bulk = (mat.bulk_recombination(gamma, e, d.tau_n, d.tau_p, d.ca) if self.bulk is None
                  else self.bulk.recombination(gamma))
        r_s = (self._r_surf(surf[0], 0), self._r_surf(surf[2], 1))
        r_tot = r_s[0] + r_s[1] + d.height * _trap_avg(r_bulk)     # [VBA: Calculations.CalculateRecombination]
        phi_p = (st.phi_p(surf[0], surf[1], e), st.phi_p(surf[2], surf[3], e))
        phi_n = (st.phi_n(surf[0], surf[1], e), st.phi_n(surf[2], surf[3], e))
        minority = self.claws is not None and self.claws.any_minority
        if minority:                                     # Gate F2: MS minority path = contact recombination
            vpm, vnm = self._contact_potentials(voltage)
            r_tot = r_tot + sum(float(self.claws.minority_recombination(s, phi_p[s], phi_n[s], vpm, vnm, d.gc_p[s],
                                                                        d.gc_n[s], *self._floating(open_circuit))[0])
                                for s in (0, 1))
        # Current through the contacts, from the converged surface balance: carrier flux arriving from the
        # bulk minus skin recombination at each contacted surface (equals the contact outflow; using
        # Gc·(V − φ) directly is numerically meaningless for near-ideal contacts).
        dg_f, dp_f, dg_r, dp_r = self._surface_gradients(surf, sums, psi_co)
        (dnf, dpf), (dnr, dpr) = self._dnp(surf[0]), self._dnp(surf[2])
        flux_p = (dpf * (dg_f + (e.p0 + surf[0]) * dp_f / e.vt), -dpr * (dg_r + (e.p0 + surf[2]) * dp_r / e.vt))
        flux_n = (dnf * (dg_f - (e.n0 + surf[0]) * dp_f / e.vt), -dnr * (dg_r - (e.n0 + surf[2]) * dp_r / e.vt))
        j_n = Q * sum(flux_n[s] - r_s[s] for s in (0, 1) if d.gc_n[s] > 0 and not (open_circuit and self.p_type))
        j_p = Q * sum(flux_p[s] - r_s[s] for s in (0, 1) if d.gc_p[s] > 0 and not (open_circuit and not self.p_type))
        hole_sides = [s for s in (0, 1) if d.gc_p[s] > 0]
        el_sides = [s for s in (0, 1) if d.gc_n[s] > 0]
        voc = (np.mean([phi_p[s] for s in hole_sides]) - np.mean([phi_n[s] for s in el_sides])
               if hole_sides and el_sides else np.nan)
        if open_circuit and minority and hole_sides and el_sides:   # Gate F2: the kept contacts carry current
            voc = vpm - np.mean([phi_n[s] for s in el_sides]) if self.p_type else \
                np.mean([phi_p[s] for s in hole_sides]) - vnm
        return Solution1D(voltage=voltage, open_circuit=open_circuit, z=self.z.copy(), gamma=gamma,
                          psi_surf=(surf[1], surf[3]), gamma_surf=(surf[0], surf[2]),
                          dgamma=dgamma, dpsi=dpsi, r_bulk=r_bulk, r_surf=r_s, g_tot=g_total, r_tot=r_tot,
                          j_terminal=Q * (g_total - r_tot), j_contact_n=j_n, j_contact_p=j_p,
                          phi_p=phi_p, phi_n=phi_n, iterations=it,
                          info={"voc_contacts": voc, "inv_l2": self.inv_l2, "final_change": change,
                                "converged": bool(change < tol)})


def _solve_reverse(self, voltage, gen, g_total, tol, max_picard):
    """Gate TR6: :meth:`Solver1D.solve` below 0 V in contact mode. PC3D's fixed point over the bulk, with the surface
    unknowns w = ln(n_min/n_min,0) (:meth:`Solver1D._newton_surfaces_w`), the bulk Γ not clipped at 0 and the bulk laws
    at every Γ; the quasi-Fermi potentials and the surface laws from the densities of w."""
    e, d = self.eq, self.dev
    vp, vn = self._contact_potentials(voltage)
    surf = np.array([0.0, st.function_psi(vp, vn, e), 0.0, st.function_psi(vp, vn, e)])
    wv = np.zeros(2)
    gamma = np.zeros_like(self.z)
    dgamma = np.zeros_like(self.z)
    dpsi = np.zeros_like(self.z)
    self._rev_bulk = True
    change, it = np.inf, 0
    try:
        for it in range(1, max_picard + 1):
            q_g, q_p, r = self._q_arrays(gamma, dgamma, dpsi, gen)
            cg, cp, psi_co, sums = self._c_coeffs(q_g, q_p)
            surf_new, wv_new = self._newton_surfaces_w(surf, wv, sums, psi_co, voltage, False)
            gamma_new, dgamma, dpsi = self._bulk(surf_new, cg, cp, sums, psi_co)
            scale = max(np.max(np.abs(gamma_new)), e.n_min_eq)
            change = max(np.max(np.abs(gamma_new - gamma)) / scale,
                         abs(surf_new[0] - surf[0]) / scale, abs(surf_new[2] - surf[2]) / scale,
                         np.max(np.abs(surf_new[[1, 3]] - surf[[1, 3]])) / e.vt)
            gamma, surf, wv = gamma_new, surf_new, wv_new
            if change < tol:
                break
        r_bulk = self._bulk_rate_below(gamma)
    finally:
        self._rev_bulk = False
    self._w = wv
    try:
        r_s = (self._r_surf_w(surf[0], 0), self._r_surf_w(surf[2], 1))
        phis = (self._phis(surf[0], surf[1], 0), self._phis(surf[2], surf[3], 1))
        dens = (self._dens(surf[0], 0), self._dens(surf[2], 1))
    finally:
        self._w = None
    r_tot = r_s[0] + r_s[1] + d.height * _trap_avg(r_bulk)
    phi_p, phi_n = (phis[0][0], phis[1][0]), (phis[0][1], phis[1][1])
    if self.claws is not None and self.claws.any_minority:
        r_tot = r_tot + sum(float(self.claws.minority_recombination(s, phi_p[s], phi_n[s], vp, vn, d.gc_p[s], d.gc_n[s],
                                                                    False, False)[0]) for s in (0, 1))
    dg_f, dp_f, dg_r, dp_r = self._surface_gradients(surf, sums, psi_co)
    (dnf, dpf), (dnr, dpr) = self._dnp(surf[0]), self._dnp(surf[2])
    flux_p = (dpf * (dg_f + dens[0][0] * dp_f / e.vt), -dpr * (dg_r + dens[1][0] * dp_r / e.vt))
    flux_n = (dnf * (dg_f - dens[0][1] * dp_f / e.vt), -dnr * (dg_r - dens[1][1] * dp_r / e.vt))
    j_n = Q * sum(flux_n[s] - r_s[s] for s in (0, 1) if d.gc_n[s] > 0)
    j_p = Q * sum(flux_p[s] - r_s[s] for s in (0, 1) if d.gc_p[s] > 0)
    return Solution1D(voltage=voltage, open_circuit=False, z=self.z.copy(), gamma=gamma,
                      psi_surf=(surf[1], surf[3]), gamma_surf=(surf[0], surf[2]),
                      dgamma=dgamma, dpsi=dpsi, r_bulk=r_bulk, r_surf=r_s, g_tot=g_total, r_tot=r_tot,
                      j_terminal=Q * (g_total - r_tot), j_contact_n=j_n, j_contact_p=j_p,
                      phi_p=phi_p, phi_n=phi_n, iterations=it,
                      info={"voc_contacts": np.nan, "inv_l2": self.inv_l2, "final_change": change,
                            "converged": bool(change < tol), "w_surf": tuple(wv), "reverse_bias": True})


Solver1D._solve_reverse = _solve_reverse


def _trap_avg(y: np.ndarray) -> float:
    """Node average with half weights on the end nodes.  [VBA: Functions.VolumeAverage]"""
    w = np.ones_like(y)
    w[0] = w[-1] = 0.5
    return float((w * y).sum() / (len(y) - 1))

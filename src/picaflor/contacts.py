"""MIS contacts and vertical skin resistance under contacts (opt-in).

`ContactLaws.from_physics(physics, gc_p, gc_n, vt)` is None unless a contact-law switch is set, and the solvers then run
PC3D's linear contact law gc·(V − φ) unchanged. Otherwise, at a contacted node of a face with an MIS element:

    M(x) = J_s·(exp(x/Vt) − 1) + x/ρ_par,      J_s = A*·T²·P_t·exp(−φ_B/Vt)
    u = (ρc + ρ_v)·M(x) + x,                   outflow G(u) = f·M(x)

u is the quasi-Fermi-level difference in the extraction direction: φ_p − V_p for holes, V_n − φ_n for electrons.
ρc is the face's contact resistivity (from the device, via Simulation; 1D: 1/gc), and f = gc_node·ρc is the node's
contact coverage.
Without an MIS element but with ρ_v > 0: G = f·u/(ρc + ρ_v).

The solver terms: PC3D adds gc·Δ (Δ = V − φ) to the hole balance and subtracts gc·Δ from the electron balance; here
the hole term becomes −G(−Δ) and the electron term G(Δ), and their slopes in Δ replace gc in the Jacobian.

Jacobian slope floor: in deep reverse the element saturates at −J_s and, with ρ_par = 0, its
slope underflows to exactly 0. In a Voc solve the kept contact is then the only anchor of the absolute potential,
so the solver's Jacobian becomes singular. The solvers therefore take their slopes from `jacobian_slope`, which is
the exact slope floored at JAC_SLOPE_FLOOR times the element's own slope at u = 0, f·M′(0)/(1 + r·M′(0)) with
M′(0) = J_s/Vt + 1/ρ_par. The floor is reached only beyond about 14 Vt into saturation, and it can never exceed the
series-limited forward slope f/r. It changes the Newton direction only, never the residual, so converged solutions
are unchanged.

Metal–semiconductor contacts, `Physics.ms_front/ms_rear` =
(φ_B, A*_maj, A*_min). The majority path is the element above with P_t = 1 and no parallel path; with image-force
lowering (`Physics.ms_image_*` = (N, ψ_bi[, ε_r]), Sze and Ng 2007 §3.2.3–3.2.4) its saturation current depends on
the element voltage x:

    J_s(x) = A*·T²·exp(−(φ_B − Δφ(x))/Vt),   Δφ = √(q·E_m/(4π·ε_s)),   E_m = √(2q·N·max(ψ_bi − x − Vt, 0)/ε_s)

The minority path (A*_min > 0), at contacts of the wafer's majority-carrier polarity only: the minority carriers
cross the barrier E_g − φ_B into the same metal,

    J_min = f·A*_min·T²·exp(−(E_g − φ_B)/Vt)·(exp(u_min/Vt) − 1),   u_min = V_p − φ_n (electrons at a hole contact),
                                                                    φ_p − V_n (holes at an electron contact)

a term in the minority-carrier balance (`minority`), kept in open-circuit mode and counted as contact recombination.
"""
from __future__ import annotations

import numpy as np

K_B_EV = 8.617333262e-5
Q_C = 1.602176634e-19        #: C
EPS0_F_CM = 8.8541878128e-14  #: F/cm
EPS_R_SI = 11.9              #: relative permittivity of silicon (Sze and Ng 2007, Appendix; PC3S's value)
HOLES, ELECTRONS = 0, 1
JAC_SLOPE_FLOOR = 1e-6


def mis_js(phi_b, p_t, a_star, t_k):
    """Saturation current density of the MIS element, A/cm²."""
    return a_star * t_k ** 2 * p_t * np.exp(-phi_b / (K_B_EV * t_k))


def image_force_field(x, n_dop, psi_bi, vt, eps_r=EPS_R_SI):
    """E_m (V/cm) at the metal–semiconductor interface at forward barrier voltage x (Sze and Ng 2007, §3.2.3)."""
    y = np.maximum(psi_bi - np.asarray(x, float) - vt, 0.0)
    return np.sqrt(2 * Q_C * n_dop * y / (eps_r * EPS0_F_CM))


def image_force_lowering(x, n_dop, psi_bi, vt, eps_r=EPS_R_SI):
    """Δφ (V), the image-force lowering of the barrier at forward voltage x (Sze and Ng 2007, §3.2.4)."""
    return np.sqrt(Q_C * image_force_field(x, n_dop, psi_bi, vt, eps_r) / (4 * np.pi * eps_r * EPS0_F_CM))


def ms_minority_j0(phi_b, a_star_min, eg, t_k):
    """J0 of the minority path, A/cm²: A*_min·T²·exp(−(E_g − φ_B)/kT)."""
    return a_star_min * t_k ** 2 * np.exp(-(eg - phi_b) / (K_B_EV * t_k))


class ImageForce:
    """x-dependent saturation current J_s(x) = js0·exp(Δφ(x)/Vt) of an MS element with image-force lowering."""

    def __init__(self, js0, n_dop, psi_bi, vt, eps_r=EPS_R_SI):
        self.js0, self.n, self.psi, self.vt, self.eps_r = float(js0), float(n_dop), float(psi_bi), vt, float(eps_r)

    def js_and_slope(self, x):
        """(J_s(x), dJ_s/dx)."""
        x = np.asarray(x, float)
        y = self.psi - x - self.vt
        dphi = image_force_lowering(x, self.n, self.psi, self.vt, self.eps_r)
        js = self.js0 * np.exp(dphi / self.vt)
        with np.errstate(divide="ignore", invalid="ignore"):
            ddphi = np.where(y > 0, -dphi / (4 * np.where(y > 0, y, 1.0)), 0.0)     # dΔφ/dx = −Δφ/(4y)
        return js, js * ddphi / self.vt


def solve_element_image(u, r_series, img, vt, tol=1e-15, max_iter=200):
    """As :func:`solve_element` (no parallel path) with J_s(x) from an :class:`ImageForce`."""
    u = np.asarray(u, float)
    lo, hi = np.minimum(u, 0.0), np.maximum(u, 0.0)
    js_0 = float(img.js_and_slope(0.0)[0])
    a = u / (r_series * js_0) if r_series > 0 else np.zeros_like(u)
    with np.errstate(invalid="ignore", divide="ignore"):
        x = np.where(a > -1 + 1e-12, vt * np.log1p(np.maximum(a, -1 + 1e-12)), u + r_series * js_0)
    x = np.clip(np.nan_to_num(x), lo, hi)

    def m_and_dm(x):
        xx = np.minimum(x / vt, 700.0)
        js, djs = img.js_and_slope(x)
        em1 = np.expm1(xx)
        return js * em1, js * np.exp(xx) / vt + djs * em1

    for _ in range(max_iter):
        m, dm = m_and_dm(x)
        f = r_series * m + x - u
        lo = np.where(f < 0, x, lo)
        hi = np.where(f > 0, x, hi)
        den = r_series * dm + 1.0
        step = f / np.where(den > 0, den, 1.0)
        xn = x - step
        bad = (xn <= lo) | (xn >= hi) | (den <= 0)
        xn = np.where(bad, 0.5 * (lo + hi), xn)
        done = np.abs(xn - x) <= tol * (vt + np.abs(x))
        x = xn
        if np.all(done | (hi - lo <= tol * (vt + np.abs(x)))):
            break
    m, dm = m_and_dm(x)
    return x, m, dm


def solve_element(u, r_series, js, g_par, vt, tol=1e-15, max_iter=200):
    """x with u = r_series·M(x) + x; returns (x, M(x), M'(x)). Vectorised, bracketed Newton (monotone in x)."""
    u = np.asarray(u, float)
    lo, hi = np.minimum(u, 0.0), np.maximum(u, 0.0)
    # starting point from the asymptotic solution with the series term dominant: r·J_s·(exp(x/Vt) − 1) ≈ u
    a = u / (r_series * js) if r_series > 0 else np.zeros_like(u)
    with np.errstate(invalid="ignore", divide="ignore"):
        x = np.where(a > -1 + 1e-12, vt * np.log1p(np.maximum(a, -1 + 1e-12)), u + r_series * js)
    x = np.clip(np.nan_to_num(x), lo, hi)

    def m_and_dm(x):
        xx = np.minimum(x / vt, 700.0)
        return js * np.expm1(xx) + g_par * x, js * np.exp(xx) / vt + g_par      # expm1: no cancellation for small x

    for _ in range(max_iter):
        m, dm = m_and_dm(x)
        f = r_series * m + x - u
        lo = np.where(f < 0, x, lo)
        hi = np.where(f > 0, x, hi)
        step = f / (r_series * dm + 1.0)
        xn = x - step
        bad = (xn <= lo) | (xn >= hi)
        xn = np.where(bad, 0.5 * (lo + hi), xn)
        done = np.abs(xn - x) <= tol * (vt + np.abs(x))
        x = xn
        if np.all(done | (hi - lo <= tol * (vt + np.abs(x)))):
            break
    m, dm = m_and_dm(x)
    return x, m, dm


class ContactLaws:
    def __init__(self, physics, gc_p, gc_n, vt, rho_c=None, p_type=None):
        """gc_p, gc_n: per face (index 0 front, 1 rear) arrays (or scalars) of the mapped contact conductance.
        rho_c: (front, rear) contact resistivity (Ω cm²) of the face's contacts; None: 1/max(gc) (a node fully
        covered, as in 1D). p_type: the wafer's type (needed by the MS minority path)."""
        self.vt = vt
        self.t = vt / K_B_EV
        self.face = []
        ms_faces = (getattr(physics, "ms_front", ()), getattr(physics, "ms_rear", ()))
        img_faces = (getattr(physics, "ms_image_front", ()), getattr(physics, "ms_image_rear", ()))
        for s, (mis, rv) in enumerate(((physics.mis_front, physics.contact_rv_front),
                                       (physics.mis_rear, physics.contact_rv_rear))):
            ms, img = ms_faces[s], img_faces[s]
            tls = (getattr(physics, "tls_front", ()), getattr(physics, "tls_rear", ()))[s]
            tls_n = (getattr(physics, "tls_n_front", ()), getattr(physics, "tls_n_rear", ()))[s]
            entry = {"active": bool(mis) or bool(ms) or bool(tls) or rv > 0, "rv": float(rv), "image": None,
                     "j0_min": None, "tls": None, "tls_blk": None}
            if tls:                                        # Gate F9: TLS, the MS law with offsets at every contact
                from .simodels import eg_passler
                eg = float(eg_passler(self.t))
                j0 = tls_j0(tls, eg, self.t)
                # tls[c]: J0 of the element collecting carrier c (at contacts of polarity c); tls_blk[c]: J0 of carrier
                # c crossing into the metal of the other polarity's contacts (blocked path)
                entry.update(js=None, g_par=0.0, tls=j0, tls_blk=j0)
                if tls_n:                                  # Gate F15: the electron contacts have their own stack
                    j0n = tls_j0(tls_n, eg, self.t)
                    entry.update(tls=(j0[HOLES], j0n[ELECTRONS]), tls_blk=(j0n[HOLES], j0[ELECTRONS]))
            elif mis:
                phi_b, p_t, a_star, rho_par = (float(v) for v in mis)
                entry.update(js=float(mis_js(phi_b, p_t, a_star, self.t)), g_par=1.0 / rho_par if rho_par > 0 else 0.0)
            elif ms:                                       # Gate F2: the MIS element with P_t = 1, no parallel path
                phi_b, a_star, a_min = (float(v) for v in ms)
                entry.update(js=float(mis_js(phi_b, 1.0, a_star, self.t)), g_par=0.0)
                if img and float(img[0]) > 0:
                    eps_r = float(img[2]) if len(img) == 3 else EPS_R_SI
                    entry["image"] = ImageForce(entry["js"], float(img[0]), float(img[1]), vt, eps_r)
                if a_min > 0:
                    if p_type is None:
                        raise ValueError("the MS minority path needs the wafer type")
                    from .simodels import eg_passler
                    entry["j0_min"] = float(ms_minority_j0(phi_b, a_min, float(eg_passler(self.t)), self.t))
                    entry["maj"] = HOLES if p_type else ELECTRONS
            else:
                entry.update(js=None, g_par=0.0)
            if rho_c is not None and rho_c[s]:
                entry["gc_full"] = [1.0 / float(rho_c[s])] * 2
            else:
                entry["gc_full"] = [float(np.max(np.asarray(g[s], float))) for g in (gc_p, gc_n)]
            self.face.append(entry)

    @classmethod
    def from_physics(cls, physics, gc_p, gc_n, vt, rho_c=None, p_type=None):
        if physics is None or not getattr(physics, "has_contact_laws", False):
            return None
        return cls(physics, gc_p, gc_n, vt, rho_c, p_type)

    def active(self, s):
        return self.face[s]["active"]

    def outflow(self, s, c, u, gc_node):
        """(G, dG/du) at extraction difference u for nodes with conductance gc_node (0 = no contact)."""
        f = self.face[s]
        u = np.asarray(u, float)
        gcn = np.asarray(gc_node, float)
        gfull = f["gc_full"][c]
        if gfull <= 0:
            return np.zeros_like(u), np.zeros_like(u)
        cover = gcn / gfull
        r = 1.0 / gfull + f["rv"]
        if f["tls"] is not None:                # Gate F9: the collected carrier's thermionic element
            x, m, dm = solve_element(u, r, f["tls"][c], 0.0, self.vt)
            return cover * m, cover * dm / (1.0 + r * dm)
        if f["js"] is None:                     # vertical resistance only
            return cover * u / r, cover / r + 0 * u
        if f["image"] is not None:              # Gate F2: image-force lowering
            x, m, dm = solve_element_image(u, r, f["image"], self.vt)
        else:
            x, m, dm = solve_element(u, r, f["js"], f["g_par"], self.vt)
        return cover * m, cover * dm / (1.0 + r * dm)

    def term(self, s, c, delta, gc_node):
        """Replacement of PC3D's gc·Δ (Δ = V − φ): holes −G(−Δ), electrons G(Δ); and its slope d/dΔ."""
        if c == HOLES:
            g, dg = self.outflow(s, c, -np.asarray(delta, float), gc_node)
            return -g, dg
        return self.outflow(s, c, delta, gc_node)

    def jacobian_slope(self, s, c, delta, gc_node):
        """Slope of `term` for the solvers' Jacobians, floored in deep MIS saturation (see the module note)."""
        dg = self.term(s, c, delta, gc_node)[1]
        f = self.face[s]
        gfull = f["gc_full"][c]
        if (f["js"] is None and f["tls"] is None) or gfull <= 0:
            return dg
        r = 1.0 / gfull + f["rv"]
        if f["tls"] is not None:
            js0 = f["tls"][c]
        else:
            js0 = f["js"] if f["image"] is None else float(f["image"].js_and_slope(0.0)[0])
        m0 = js0 / self.vt + f["g_par"]                    # element slope at u = 0, with the series path below
        return np.maximum(dg, JAC_SLOPE_FLOOR * (np.asarray(gc_node, float) / gfull) * m0 / (1.0 + r * m0))

    # ------------------------------------------------------------------ Gate F9: TLS blocked paths
    def _tls_pair(self, s, phi_p, phi_n, vp, vn, gc_p_node, gc_n_node, float_p, float_n):
        """Per node: (J_e into hole-contact metal, J_h into electron-contact metal, slopes) with A/cm² ≥ 0 meaning
        recombination. At a floating contact (open circuit, the disconnected polarity) the node's metal takes the
        potential V_f at which the collected and the blocked currents into it are equal (no net current): both
        carriers recombine there at J(V_f); slopes ab/(a + b) (a, b the two currents' slopes at V_f)."""
        f = self.face[s]
        j0h, j0e = f["tls_blk"]                 # holes blocked at electron contacts, electrons at hole contacts
        vt = self.vt
        gfp, gfn = f["gc_full"]
        phi_p = np.atleast_1d(np.asarray(phi_p, float)).astype(float)
        phi_n = np.atleast_1d(np.asarray(phi_n, float)).astype(float)
        shape = np.broadcast(phi_p, phi_n).shape
        phi_p, phi_n = np.broadcast_to(phi_p, shape), np.broadcast_to(phi_n, shape)
        cp = np.broadcast_to(np.asarray(gc_p_node, float) / gfp if gfp > 0 else np.zeros(1), shape)
        cn = np.broadcast_to(np.asarray(gc_n_node, float) / gfn if gfn > 0 else np.zeros(1), shape)
        with np.errstate(over="ignore", invalid="ignore"):
            dp_ = np.minimum((vp - phi_n) / vt, 700.0)     # electrons into hole-contact metal (V_p − φ_n)
            dn_ = np.minimum((phi_p - vn) / vt, 700.0)     # holes into electron-contact metal (φ_p − V_n)
            je = np.where(cp > 0, cp * j0e * np.expm1(dp_), 0.0)
            dje = np.where(cp > 0, cp * j0e * np.exp(dp_) / vt, 0.0)
            jh = np.where(cn > 0, cn * j0h * np.expm1(dn_), 0.0)
            djh = np.where(cn > 0, cn * j0h * np.exp(dn_) / vt, 0.0)
        if float_p:
            for k in zip(*np.nonzero(cp > 0)):
                je[k], dje[k] = self._float_node(s, HOLES, phi_p[k], phi_n[k], cp[k] * gfp, cp[k] * j0e)
        if float_n:
            for k in zip(*np.nonzero(cn > 0)):
                jh[k], djh[k] = self._float_node(s, ELECTRONS, phi_p[k], phi_n[k], cn[k] * gfn, cn[k] * j0h)
        return je, dje, jh, djh

    def _float_node(self, s, c_coll, phi_p, phi_n, gc_node, j0_blk):
        """A floating contact node: the recombination current J at V_f and the series slope ab/(a + b)."""
        from scipy.optimize import brentq
        vt = self.vt
        if c_coll == HOLES:                     # holes collected (u = φ_p − V), electrons blocked (x = V − φ_n)
            coll = lambda v: self.outflow(s, HOLES, phi_p - v, gc_node)
            blk = lambda v: (j0_blk * np.expm1((v - phi_n) / vt), j0_blk * np.exp((v - phi_n) / vt) / vt)
        else:                                   # electrons collected (u = V − φ_n), holes blocked (x = φ_p − V)
            coll = lambda v: self.outflow(s, ELECTRONS, v - phi_n, gc_node)
            blk = lambda v: (j0_blk * np.expm1((phi_p - v) / vt), j0_blk * np.exp((phi_p - v) / vt) / vt)
        h = lambda v: float(coll(v)[0]) - float(blk(v)[0])
        lo, hi = min(phi_p, phi_n), max(phi_p, phi_n)
        if lo == hi or h(lo) * h(hi) > 0:
            return 0.0, 0.0
        v = brentq(h, lo, hi, xtol=1e-15, rtol=4 * np.finfo(float).eps, maxiter=200)
        j, b = blk(v)
        a = float(coll(v)[1])
        return float(j), float(a * b / (a + b)) if a + b > 0 else 0.0

    def _tls_minority(self, s, phi_p, phi_n, vp, vn, gc_p_node, gc_n_node, float_p, float_n, zero):
        je, dje, jh, djh = self._tls_pair(s, phi_p, phi_n, vp, vn, gc_p_node, gc_n_node, float_p, float_n)
        shape = np.shape(zero)
        r = lambda a: a.reshape(shape) if a.size == max(1, int(np.prod(shape))) else a
        # hole balance + mh/q, electron balance − me/q; slopes on the diagonal (dmh/dΔ_h, dme/dΔ_e)
        mh, me = -jh, je.copy()
        gmh, gme = djh.copy(), dje.copy()
        if float_p:                             # a floating hole contact also takes holes: mh −= J (both carriers)
            mh = mh - je
            gmh = gmh + dje
        if float_n:
            me = me + jh
            gme = gme + djh
        return r(mh) + zero, r(me) + zero, r(gmh) + zero, r(gme) + zero

    def _tls_recombination(self, s, phi_p, phi_n, vp, vn, gc_p_node, gc_n_node, float_p, float_n):
        je, _, jh, _ = self._tls_pair(s, phi_p, phi_n, vp, vn, gc_p_node, gc_n_node, float_p, float_n)
        pp, pn = np.asarray(phi_p, float), np.asarray(phi_n, float)
        shape = np.broadcast(pp, pn).shape
        je, jh = je.reshape(shape), jh.reshape(shape)
        loss = je * (vp - pn) + jh * (pp - vn)
        if float_p:
            loss = np.where(je != 0, je * (pp - pn), loss - je * (vp - pn))
        if float_n:
            loss = np.where(jh != 0, jh * (pp - pn), loss - jh * (pp - vn))
        return je + jh, loss

    # ------------------------------------------------------------------ Gate F2: the MS minority path
    def minority_active(self, s):
        return self.face[s]["j0_min"] is not None or self.face[s]["tls"] is not None

    @property
    def any_minority(self):
        return any(f["j0_min"] is not None or f["tls"] is not None for f in self.face)

    def minority(self, s, phi_p, phi_n, vp, vn, gc_p_node, gc_n_node, float_p=False, float_n=False):
        """The minority terms (mh, me) of face s in the solvers' sign convention (hole balance + mh/q, electron
        balance − me/q, as PC3D's contact terms) and their slopes (dmh/dΔ_h, dme/dΔ_e) in Δ = V − φ of the minority
        carrier, V the metal potential of the majority contact; zeros where there is no majority contact."""
        f = self.face[s]
        phi_p, phi_n = np.asarray(phi_p, float), np.asarray(phi_n, float)
        zero = np.zeros(np.broadcast(phi_p, phi_n).shape)
        if f["tls"] is not None:                # Gate F9: the blocked carrier at every contact
            return self._tls_minority(s, phi_p, phi_n, vp, vn, gc_p_node, gc_n_node, float_p, float_n, zero)
        if f["j0_min"] is None:
            return zero, zero, zero, zero
        j0, vt = f["j0_min"], self.vt
        if f["maj"] == HOLES:                   # electrons into the metal of a hole contact, u = V_p − φ_n
            gfull = f["gc_full"][HOLES]
            cover = np.asarray(gc_p_node, float) / gfull if gfull > 0 else zero
            d = vp - phi_n
            return zero, cover * j0 * np.expm1(d / vt), zero, cover * j0 * np.exp(d / vt) / vt
        gfull = f["gc_full"][ELECTRONS]         # holes into the metal of an electron contact, u = φ_p − V_n
        cover = np.asarray(gc_n_node, float) / gfull if gfull > 0 else zero
        d = vn - phi_p
        return -cover * j0 * np.expm1(-d / vt), zero, cover * j0 * np.exp(-d / vt) / vt, zero

    def minority_recombination(self, s, phi_p, phi_n, vp, vn, gc_p_node, gc_n_node, float_p=False, float_n=False):
        """Contact recombination of the minority path (cm⁻² s⁻¹ per node) and its free-energy loss (W/cm²)."""
        from .units import Q as _Q
        if self.face[s]["tls"] is not None:     # Gate F9: the blocked paths (recombination J at each contact node;
            rec, loss = self._tls_recombination(s, phi_p, phi_n, vp, vn, gc_p_node, gc_n_node, float_p, float_n)
            return rec / _Q, loss
        mh, me, _, _ = self.minority(s, phi_p, phi_n, vp, vn, gc_p_node, gc_n_node)
        if self.face[s]["j0_min"] is None:
            return mh, mh
        if self.face[s]["maj"] == HOLES:
            return me / _Q, me * (vp - np.asarray(phi_n, float))
        return -mh / _Q, -mh * (np.asarray(phi_p, float) - vn)


def tls_j0(tls, eg, t_k):
    """(J0 of holes, J0 of electrons), A/cm², A*_c·T²·exp(−Φ_c/kT) with Φ_el = φ_B,el + Δ_el and
    Φ_hol = E_g − φ_B,el + Δ_hol (Quokka3's MS boundary with buffer-layer offsets)."""
    phi_el, a_el, a_hol, d_el, d_hol = (float(v) for v in tls)
    # the arithmetic of mis_js and ms_minority_j0, so that offsets 0 reproduce an MS contact bit for bit
    return (a_hol * t_k ** 2 * np.exp(-(eg - phi_el + d_hol) / (K_B_EV * t_k)),
            a_el * t_k ** 2 * 1.0 * np.exp(-(phi_el + d_el) / (K_B_EV * t_k)))


def floating_flags(sv):
    """(Holes' contacts float, electrons' contacts float): in open circuit the polarity PC3D disconnects."""
    if not getattr(sv, "open_circuit", False) or sv.claws is None or not any(f["tls"] is not None for f in sv.claws.face):
        return False, False
    return bool(sv.n_type), bool(sv.p_type)


# ---------------------------------------------------------------------- Gate F2 solver hooks (2D and 3D solvers)
def solver_has_minority(sv):
    return sv.claws is not None and sv.claws.any_minority


def solver_minority(sv, s, sl):
    """(mh, me, dmh, dme) of face s at index sl of a 2D/3D solver's surface arrays (see ContactLaws.minority)."""
    vp, vn = sv._contact_potentials()
    return sv.claws.minority(s, sv.phi[s, HOLES][sl], sv.phi[s, ELECTRONS][sl], vp, vn,
                             sv.contact[s, HOLES][sl], sv.contact[s, ELECTRONS][sl], *floating_flags(sv))


def fold_minority_slopes(sv, s, sl, p, n, dfp_dg, dfn_dg, dfp_dp, dfn_dp, q):
    """The minority terms' slopes added to the diagonal flux derivatives (never dropped in open circuit)."""
    if not solver_has_minority(sv) or not sv.claws.minority_active(s):
        return dfp_dg, dfn_dg, dfp_dp, dfn_dp
    vt = sv.eq.vt
    _, _, gmh, gme = solver_minority(sv, s, sl)
    return (dfp_dg - gmh / q * vt / p, dfn_dg - gme / q * vt / n, dfp_dp - gmh / q, dfn_dp + gme / q)


def solver_minority_recombination(sv, s):
    """(contact recombination per node, cm⁻² s⁻¹; free-energy loss per node, W/cm²) of face s (full arrays)."""
    from . import state as st
    vp, vn = sv._contact_potentials()
    if getattr(sv, "sW", None) is not None:          # Gate TR5, reverse bias: the potentials of the state (picaflor.reverse)
        php, phn = sv.phi[s, HOLES], sv.phi[s, ELECTRONS]
    else:
        g, psi = sv.sGamma[s], sv.sPsi[s]
        php, phn = st.phi_p(g, psi, sv.eq), st.phi_n(g, psi, sv.eq)
    return sv.claws.minority_recombination(s, php, phn, vp, vn,
                                           sv.contact[s, HOLES], sv.contact[s, ELECTRONS], *floating_flags(sv))

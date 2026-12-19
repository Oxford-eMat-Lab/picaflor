"""PC3D's bulk defects (point, line, plane) and the free-energy loss analysis (FELA).

Defects ([VBA: Functions.PointDefectRecombination / LineDefectRecombination / PlaneDefectRecombination,
Functions.DeltaGammaDeltaR, Calculations.CalculateRecombination, Calculations.CalculateTransforms]):
a defect is an n-ideality diode, J = Io·(exp(V/(n·Vt)) − 1), lumped onto the nodes nearest to its position and
spread over the node's share of the volume. Its rate is relaxed between calls with a damping factor
damping / (1 − c·ΔΓ/ΔR·dR/dΓ) (c = 1, 2, 4 for point, line, plane), where ΔΓ/ΔR is the response of Γ at a central
node to a unit recombination there with the surfaces held (DeltaGammaDeltaR). The damped rate is part of the
solver state and is reset by InitializeGammaPsi.

The VBA's small asymmetries are kept: the point rate uses the undoubled Io and the plane "Face" and "Top" rates
too, while the Jacobian estimate always uses the edge-doubled Io.

FELA [VBA: Calculations.FreeEnergyAnalysis]: free-energy rates (W/cm2) of generation, recombination, transport
and resistance, computed from the converged solution at the end of every successful SolveSurfaces.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from . import fourier as fz
from . import materials as mat
from .units import PI, Q

POINT, LINE, PLANE = 0, 1, 2
FRONT, REAR = 0, 1
HOLES, ELECTRONS = 0, 1
TR, TL, BL, BR = 0, 1, 2, 3


def vba_round(x, digits=0):
    """VBA ``Round``: round half to even (banker's rounding)."""
    return round(float(x), digits)


@dataclass(frozen=True)
class DefectSpec:
    """Bulk-defect settings (PC3D Recombination!D15:N17 and E16:E17), in the form the solvers use."""
    enabled: tuple                 #: (point, line, plane) booleans
    position: tuple                #: [type][x, y, z], % of W, L (from y = L) and H
    io: tuple                      #: saturation currents: point A, line A/cm, plane A/cm²
    n: tuple                       #: ideality factors (point, line, plane)
    damping: tuple                 #: under-relaxation factors (point, line, plane)
    line_direction: str = "Face"   #: "Side", "Face" or "Top"
    plane_direction: str = "Side"  #: "Side", "Face" or "Top"

    @property
    def any(self):
        """True if at least one defect type is enabled."""
        return any(self.enabled)

    @classmethod
    def from_device(cls, dev):
        """Collect the defect settings of a :class:`picaflor.device.PC3DDevice`."""
        return cls(enabled=dev.defects_enabled, position=dev.defect_position, io=dev.defect_io, n=dev.defect_n,
                   damping=dev.defect_damping, line_direction=dev.line_defect_direction,
                   plane_direction=dev.plane_defect_direction)


def delta_gamma_delta_r(width, length, height, hx, hy, hz, inv_l2, eq, dn, dp):
    """[VBA: Functions.DeltaGammaDeltaR] at the node (Ceiling((nx−1)/2), Ceiling((ny−1)/2), Ceiling((nz−1)/2)),
    on the full 3D transform set (hy = 1 in a 2D layout, as PC3D's arrays are dimensioned)."""
    nx, ny, nz = hx + 1, hy + 1, hz + 1
    i, j, k = (math.ceil((m - 1) / 2) - 1 for m in (nx, ny, nz))
    d_amb = mat.d_amb(dn, dp)
    psi_factor = eq.vt * (dn - dp) / (dn * dp)
    gamma_factor = (eq.n0 - eq.p0) / (2 * eq.vt)
    dq_psi = (1.0 * psi_factor) / (eq.n0 + eq.p0)
    dq = np.zeros((nx, ny, nz))
    dq[i, j, k] = 1.0 / d_amb + gamma_factor * dq_psi
    r2f = [fz.r2f(hx), fz.r2f(hy), fz.r2f(hz)]
    f2r = [fz.f2r(hx), fz.f2r(hy), fz.f2r(hz)]
    fq = np.einsum("am,bn,cp,mnp->abc", r2f[0], r2f[1], r2f[2], dq)
    km = np.arange(hx + 1) * PI / width
    kn = np.arange(hy + 1) * PI / length
    kp = np.arange(hz + 1) * PI / height
    kmnp2 = km[:, None, None] ** 2 + kn[None, :, None] ** 2 + kp[None, None, :] ** 2
    fc = fq / (kmnp2 + inv_l2)
    fa = fc.sum(2)
    fb = (fc * np.cos(PI * np.arange(hz + 1))[None, None, :]).sum(2)
    vc = np.einsum("am,bn,cp,mnp->abc", f2r[0], f2r[1], f2r[2], fc)
    z = fz.node_positions(hz, height)
    kg = np.sqrt(km[:, None] ** 2 + kn[None, :] ** 2 + inv_l2)
    sa = np.zeros((hx + 1, hy + 1, nz)); sb = np.zeros_like(sa)
    for m in range(hx + 1):
        for n in range(hy + 1):
            sa[m, n], sb[m, n], _, _ = fz.depth_terms(kg[m, n], height, z)
    fab = fa[:, :, None] * sa + fb[:, :, None] * sb
    vg = np.einsum("am,bn,mnk->abk", f2r[0], f2r[1], fab)
    return float(vg[i, j, k] - vc[i, j, k])


class BulkDefects:
    """Damped defect recombination on a node grid (nx, ny, nz); in a 2D layout ny = 2 and the solver passes the
    j = 1 row only (`row2d=True`)."""

    def __init__(self, spec: DefectSpec, width, length, height, nx, ny, nz, eq, dgdr, row2d=False):
        self.spec, self.eq, self.dgdr, self.row2d = spec, eq, dgdr, row2d
        W, L, H = width, length, height
        X, Y, Z = nx - 1, ny - 1, nz - 1
        ii, jj, kk = np.meshgrid(np.arange(nx), np.arange(ny), np.arange(nz), indexing="ij")
        ex = (ii == 0) | (ii == nx - 1)
        ey = (jj == 0) | (jj == ny - 1)
        ez = (kk == 0) | (kk == nz - 1)
        self.items = []
        pos = spec.position
        if spec.enabled[POINT]:
            px, py, pz = pos[POINT]
            m = (ii == vba_round(px * X / 100)) & (jj == Y - vba_round(py * Y / 100)) & (kk == vba_round(pz * Z / 100))
            io = spec.io[POINT]
            io_d = io * np.where(ex, 2, 1) * np.where(ey, 2, 1) * np.where(ez, 2, 1)
            self._add(m, np.full(m.shape, io), io_d, X * Y * Z / (Q * W * L * H), 1, POINT)
        if spec.enabled[LINE]:
            px, py, pz = pos[LINE]
            io = spec.io[LINE]
            d = spec.line_direction
            if d == "Side":
                m = (jj == Y - vba_round(py * Y / 100)) & (kk == vba_round(pz * Z / 100)) & (ii <= px / 100 * X)
                io_d = io * np.where(ey, 2, 1) * np.where(ez, 2, 1)
                geo = Y * Z / (Q * L * H)
            elif d == "Face":
                m = (ii == vba_round(px * X / 100)) & (kk == vba_round(pz * Z / 100)) & (ny - 1 - jj <= py / 100 * Y)
                io_d = io * np.where(ex, 2, 1) * np.where(ez, 2, 1)
                geo = X * Z / (Q * W * H)
            else:
                m = (ii == vba_round(px * X / 100)) & (jj == Y - vba_round(py * Y / 100)) & (kk <= pz / 100 * Z)
                io_d = io * np.where(ex, 2, 1) * np.where(ey, 2, 1)
                geo = X * Y / (Q * W * L)
            self._add(m, io_d, io_d, geo, 2, LINE)
        if spec.enabled[PLANE]:
            px, py, pz = pos[PLANE]
            io = spec.io[PLANE]
            d = spec.plane_direction
            if d == "Side":
                m = (ii == vba_round(px * X / 100)) & (ny - 1 - jj <= py / 100 * Y) & (kk <= pz / 100 * Z)
                io_d = io * np.where(ex, 2, 1)
                io_r, geo = io_d, X / (Q * W)
            elif d == "Face":
                m = (jj == Y - vba_round(py * Y / 100)) & (ii <= px / 100 * X) & (kk <= pz / 100 * Z)
                io_d = io * np.where(ey, 2, 1)
                io_r, geo = np.full(m.shape, io), Y / (Q * L)
            else:
                m = (kk == vba_round(pz * Z / 100)) & (ii <= px / 100 * X) & (ny - 1 - jj <= py / 100 * Y)
                io_d = io * np.where(ez, 2, 1)
                io_r, geo = np.full(m.shape, io), Z / (Q * H)
            self._add(m, io_r, io_d, geo, 4, PLANE)
        self.reset()

    def _add(self, mask, io_r, io_d, geo, c, kind):
        sl = (slice(None), 0, slice(None)) if self.row2d else (slice(None),) * 3
        self.items.append(dict(mask=mask[sl], io_r=np.asarray(io_r, float)[sl], io_d=np.asarray(io_d, float)[sl],
                               geo=geo, c=c, n=self.spec.n[kind], damping=self.spec.damping[kind]))

    def reset(self):
        """InitializeGammaPsi: ReDim vPoint/Line/PlaneRecombination."""
        for it in self.items:
            it["state"] = np.zeros(it["mask"].shape)

    def rates(self, gamma):
        """Calculations.CalculateRecombination, defect part: updates the damped states and returns the summed
        defect rate field (cm^-3 s^-1), in the call order point, line, plane."""
        e = self.eq
        total = np.zeros(gamma.shape)
        for it in self.items:
            m = it["mask"]
            upd = m & (gamma > 0)
            if upd.any():
                g = gamma[upd]
                p, n = e.p0 + g, e.n0 + g
                v = e.vt * np.log(p * n / e.ni ** 2)
                nd = it["n"]
                r = it["io_r"][upd] * (np.exp(v / (nd * e.vt)) - 1) * it["geo"]
                drdg = (it["io_d"][upd] / nd * it["geo"] / e.ni ** 2 * (p + n) * np.exp(v / (nd * e.vt))
                        / np.exp(v / e.vt))
                damp = it["damping"] / (1 - it["c"] * self.dgdr * drdg)
                s = it["state"]
                s[upd] = s[upd] + damp * (r - s[upd])
            total = total + np.where(m, it["state"], 0.0)
        return total


# ====================================================================== FELA
def _lateral_currents(phi, quad, dx, dy, b3d):
    """[VBA: Functions.LateralNodeCurrentX / LateralNodeCurrentY] for one surface, all nodes: (Kx, Ky) in A/cm.
    phi[carrier, i, j]; quad[carrier, i, j, quadrant]."""
    _, nx, ny = phi.shape
    IL = np.array([1 if i == 0 else i - 1 for i in range(nx)])
    IR = np.array([nx - 2 if i == nx - 1 else i + 1 for i in range(nx)])
    JT = np.array([1 if j == 0 else j - 1 for j in range(ny)])
    JB = np.array([ny - 2 if j == ny - 1 else j + 1 for j in range(ny)])
    kx = np.zeros((nx, ny)); ky = np.zeros((nx, ny))
    for c in (HOLES, ELECTRONS):
        ph = phi[c]
        q = np.abs(quad[c])
        d_ir = 3 * (ph[IR, :] - ph)
        d_il = 3 * (ph[IL, :] - ph)
        kx = kx - np.where(quad[c][..., TR] != 0, 0.5 * q[..., TR] / dx * (d_ir + (ph[IR][:, JT] - ph[:, JT])) / 8, 0.0)
        kx = kx + np.where(quad[c][..., TL] != 0, 0.5 * q[..., TL] / dx * (d_il + (ph[IL][:, JT] - ph[:, JT])) / 8, 0.0)
        kx = kx + np.where(quad[c][..., BL] != 0, 0.5 * q[..., BL] / dx * (d_il + (ph[IL][:, JB] - ph[:, JB])) / 8, 0.0)
        kx = kx - np.where(quad[c][..., BR] != 0, 0.5 * q[..., BR] / dx * (d_ir + (ph[IR][:, JB] - ph[:, JB])) / 8, 0.0)
        if b3d:
            d_jt = 3 * (ph[:, JT] - ph)
            d_jb = 3 * (ph[:, JB] - ph)
            ky = ky + np.where(quad[c][..., TR] != 0, 0.5 * q[..., TR] / dy * (d_jt + (ph[IR][:, JT] - ph[IR, :])) / 8, 0.0)
            ky = ky + np.where(quad[c][..., TL] != 0, 0.5 * q[..., TL] / dy * (d_jt + (ph[IL][:, JT] - ph[IL, :])) / 8, 0.0)
            ky = ky - np.where(quad[c][..., BL] != 0, 0.5 * q[..., BL] / dy * (d_jb + (ph[IL][:, JB] - ph[IL, :])) / 8, 0.0)
            ky = ky - np.where(quad[c][..., BR] != 0, 0.5 * q[..., BR] / dy * (d_jb + (ph[IR][:, JB] - ph[IR, :])) / 8, 0.0)
    return kx, ky


def _w(n):
    w = np.ones(n); w[[0, -1]] = 0.5
    return w


def _positive(density):
    """A carrier density for the loss analysis: unchanged when every value is positive (every solve at 0 V and above);
    below 0 V the minority density of the bulk series can be zero or negative within its ripple under a junction in
    reverse, and those values are replaced by the smallest positive one."""
    ok = density > 0
    if ok.all():
        return density
    return np.where(ok, density, density[ok].min() if ok.any() else 1e-300)


def free_energy(*, eq, dn, dp, height, dx, dy, b3d, gamma, gen, recomb, grads, sigma, quad, phi, s_gamma, s_psi,
                s_recomb, contact, open_circuit, voltage, rs, j_terminal, contact_law=None, minority_power=None,
                skin=None, metal=None):
    """[VBA: Calculations.FreeEnergyAnalysis]. Volume arrays (nx, ny, nz); grads = (gGx, gGy, gGz, gPx, gPy, gPz);
    surface arrays [surface, ...]. Returns the Models!C24:N28 values (W/cm2) and their fractions.

    contact_law (None = PC3D): callable (s, c, delta, gc) -> the contact current term
    at Δ = V_contact − φ (A/cm², the term the solver puts in the flux balance), or None for a face without a law. The
    power dissipated in a contact is then term·Δ, the current times the quasi-Fermi-level drop across the contact;
    for PC3D's ohmic law (term = Gc·Δ) this is PC3D's Gc·Δ².

    minority_power (None = none): callable s -> the free-energy loss (W/cm², per node) of the MS
    minority path on face s, J_min·u_min, counted as recombination at that face (also in open circuit).

    skin (None = none): callable s -> (φ_p, φ_n with the skin potential on skin nodes, vertical loss
    per node in W/cm²). The lateral transport and the contact losses of that face then use the skin potentials, and
    the vertical loss g_v·(φ − φ_s)² is counted as resistance of the face.

    metal (None = none): callable s -> ({c: (free mask, g, δ = φ_m − φ)}, link loss W/cm² per cell
    area). In contact mode the contact loss at the free metal nodes of carrier c is g·δ² in place of PC3D's
    g·(V − φ)², and the metal's own ohmic loss is added; both are resistance of the face."""
    from .state import phi_p, phi_n
    e = eq
    vt = e.vt
    nx, ny, nz = gamma.shape
    gGx, gGy, gGz, gPx, gPy, gPz = grads
    p_series = float(rs * (j_terminal or 0.0) ** 2)
    f3 = _w(nx)[:, None, None] * _w(ny)[None, :, None] * _w(nz)[None, None, :]
    lp, ln = _positive(e.p0 + gamma), _positive(e.n0 + gamma)
    tb = np.zeros(gamma.shape)
    for gg, gp in ((gGx, gPx), (gGy, gPy), (gGz, gPz)):
        tb = tb - f3 * (-Q * dp * lp * gp / vt - Q * dp * gg) * (gp + vt * gg / lp)
    for gg, gp in ((gGx, gPx), (gGy, gPy), (gGz, gPz)):
        tb = tb - f3 * (-Q * dn * ln * gp / vt + Q * dn * gg) * (gp - vt * gg / ln)
    split = vt * np.log(lp * ln / e.ni ** 2)
    vol = height / ((nx - 1) * (ny - 1) * (nz - 1))
    p_tb = float(tb.sum()) * vol
    p_gen = float((f3 * Q * gen * split).sum()) * vol
    p_rb = float((f3 * Q * recomb * split).sum()) * vol
    f2 = _w(nx)[:, None] * _w(ny)[None, :]
    area = (nx - 1) * (ny - 1)
    out_t, out_c, out_r = [], [], []
    for s, k in ((FRONT, 0), (REAR, nz - 1)):
        sk = skin(s) if skin is not None else None
        kx, ky = _lateral_currents(phi[s] if sk is None else np.stack([sk[0], sk[1]]), quad[s], dx, dy, b3d)
        g = gamma[:, :, k]
        lp2, ln2 = _positive(e.p0 + g), _positive(e.n0 + g)
        holes = sigma[s] > 0
        gx = np.where(holes, gPx[:, :, k] + vt * gGx[:, :, k] / lp2, gPx[:, :, k] - vt * gGx[:, :, k] / ln2)
        gy = np.where(holes, gPy[:, :, k] + vt * gGy[:, :, k] / lp2, gPy[:, :, k] - vt * gGy[:, :, k] / ln2)
        if sk is not None:                               # Gate F3: the skin's own gradient (central differences)
            phs = np.where(holes, sk[0], sk[1])
            IL = np.array([1 if i == 0 else i - 1 for i in range(nx)])
            IR = np.array([nx - 2 if i == nx - 1 else i + 1 for i in range(nx)])
            gx = np.where(sigma[s] != 0, (phs[IR, :] - phs[IL, :]) / (2 * dx), gx)
            if b3d:
                JT = np.array([1 if j == 0 else j - 1 for j in range(ny)])
                JB = np.array([ny - 2 if j == ny - 1 else j + 1 for j in range(ny)])
                gy = np.where(sigma[s] != 0, (phs[:, JB] - phs[:, JT]) / (2 * dy), gy)
        out_t.append(float((-f2 * kx * gx - f2 * ky * gy).sum()) / area)
        if open_circuit:
            out_c.append(0.0)
        else:
            pp = phi_p(s_gamma[s], s_psi[s], e) if sk is None else sk[0]
            pn = phi_n(s_gamma[s], s_psi[s], e) if sk is None else sk[1]
            law_h = contact_law(s, HOLES) if contact_law is not None else None
            if law_h is None:
                if e.p_type:
                    pc = f2 * contact[s, HOLES] * pp ** 2 + f2 * contact[s, ELECTRONS] * (pn + voltage) ** 2
                else:
                    pc = f2 * contact[s, HOLES] * (pp - voltage) ** 2 + f2 * contact[s, ELECTRONS] * pn ** 2
            else:
                vp, vn = (0.0, -voltage) if e.p_type else (voltage, 0.0)
                dh, de = vp - pp, vn - pn                               # Δ = V_contact − φ for holes, electrons
                th = law_h(dh, contact[s, HOLES])
                te = contact_law(s, ELECTRONS)(de, contact[s, ELECTRONS])
                pc = f2 * (th * dh + te * de)
            mt = metal(s) if metal is not None else None
            if mt is not None:                           # Gate F6: contact loss on the metal's own potential
                vp, vn = (0.0, -voltage) if e.p_type else (voltage, 0.0)
                for c, (free, gm, dm) in mt[0].items():
                    ph_c, v_c = (pp, vp) if c == HOLES else (pn, vn)
                    pc = pc - f2 * np.where(free, contact[s, c] * (v_c - ph_c) ** 2 if law_h is None else 0.0, 0.0)
                    if law_h is not None:
                        law = contact_law(s, c)
                        dd = v_c - ph_c
                        pc = pc - f2 * np.where(free, law(dd, contact[s, c]) * dd, 0.0)
                    pc = pc + f2 * np.where(free, gm * dm ** 2, 0.0)
            out_c.append(float(pc.sum()) / area + (mt[1] if mt is not None else 0.0))
        if sk is not None:                               # Gate F3: the vertical loss, in either mode
            out_c[-1] += float((f2 * sk[2]).sum()) / area
        out_r.append(float((f2 * Q * s_recomb[s] * (phi[s, HOLES] - phi[s, ELECTRONS])).sum()) / area)
        if minority_power is not None:
            out_r[-1] += float((f2 * minority_power(s)).sum()) / area
    r = dict(generation=p_gen, recombination=out_r[0] + out_r[1] + p_rb, transport=out_t[0] + out_t[1] + p_tb,
             resistance=out_c[0] + out_c[1] + p_series,
             recombination_front=out_r[0], recombination_rear=out_r[1], recombination_bulk=p_rb,
             transport_front=out_t[0], transport_rear=out_t[1], transport_bulk=p_tb,
             resistance_front=out_c[0], resistance_rear=out_c[1], resistance_series=p_series,
             total_front=out_r[0] + out_t[0] + out_c[0], total_rear=out_r[1] + out_t[1] + out_c[1],
             total_bulk=p_rb + p_tb + p_series)
    r["total"] = r["recombination"] + r["transport"] + r["resistance"]
    base = r["generation"] if r["generation"] > 0 else (r["total"] if r["total"] > 0 else None)
    r["fractions"] = {k: v / base for k, v in r.items() if k != "generation"} if base else {}
    return r

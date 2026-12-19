"""The PC3S solution: grid and texture, averages, surface S and Q, recombination, the relaxation (Update /
RefineLocal / SolveNodes) and the lateral current.
[VBA: GlobalVariables.InitializeAll/ResetAll; Calculations; Solver; Functions.VolumeFraction / VolumeAverage /
SurfaceAverage / CurrentDensity / LateralCurrent / Requires2D/3D / Contact]

Arrays are [i, j, k] (x, y, z), 0-based; ks holds the 0-based first solid k at each (i, j).
The relaxation is Jacobi (all updates from old values), so it is vectorised over nodes with the VBA's operation
order inside each update; only sums over the whole volume change their order.
"""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np

from .constants import (BIPOLAR, ELECTRONS, FLATBAND, FLOATING, GROOVES, HOLES, INVERTED, LATERAL, MODES, N_LOOPS,
                        N_MAX_RES, N_PSI_LOOPS, OPEN, PI, PLANAR, PSI, PTYPE, PYRAMIDS, Q, EPS0, NTYPE, T_OFFSET)
from .device import PC3SDevice, SolveResult
from .doping import DopingMixin
from .macros import MacrosMixin
from .materials import exp_power, excel_round, vba_round
from .optics import OpticsMixin


#: the state a solve leaves behind (reuse_solves)
_STATE = ("psi", "phip", "phin", "sigp", "sign", "R", "sR", "sS", "sQ", "_cmask", "mode", "voltage",
          "flat_band_loops")


def _copy(v):
    if isinstance(v, np.ndarray):
        return v.copy()
    if isinstance(v, dict):
        return {k: _copy(x) for k, x in v.items()}
    return v


class PC3S(DopingMixin, OpticsMixin, MacrosMixin):
    """A PC3S simulation of ``dev``: builds the grid, texture and doping on creation (as PC3S's Reset), then runs
    solves and macros. Holds the grid, the doping and the solution as arrays [i, j, k]."""

    def __init__(self, dev: PC3SDevice, numerics=None):
        from .numerics import Numerics
        self.numerics = (Numerics() if numerics is None else numerics).check()   #: numerical options
        self.newton_fallbacks = []      #: (mode, voltage) of each Newton solve repeated by the relaxation
        self.dev = dev
        self.generation = None
        self.reset()

    # ------------------------------------------------------------ ResetAll / InitializeAll
    def reset(self):
        """Rebuild the grid, texture, doping and transforms from ``self.dev`` (PC3S's ResetAll / InitializeAll)."""
        d = self.dev
        self._resets = getattr(self, "_resets", 0) + 1          # numerics Gate N4: identifies the grid of a solve
        self.mode = MODES[d.contact_mode]
        self.tex, self.angle, self.depth = d.texture
        self.cos = 1.0 if self.tex == PLANAR else math.cos(self.angle)
        self.vt, self.ni = d.vt, d.ni
        self.q_eps = Q / (EPS0 * d.permittivity)
        self.fermi_dirac = d.statistics == "Fermi-Dirac"                 # Phase F Gate F10 (off: PC3S)
        self.incomplete = d.ionization in ("incomplete", "altermatt2006")
        self.altermatt = d.ionization == "altermatt2006"                 # Gate TP8b: the dopant-band model
        self.auger_model = d.auger_model                                 # Gate TP8b ("constant": PC3S's two coefficients)
        self.schenk = d.bgn == "Schenk"                                  # Phase F Gate F18 (off: PC3S's narrowing)
        d.check_bgn()
        self.klaassen = d.mobility == "Klaassen"                         # Gate K1 (off: PC1D's mobility, fixed per node)
        d.check_mobility()
        self.t_kelvin = d.temperature_c + T_OFFSET
        if self.fermi_dirac or self.incomplete:
            d.check_statistics()
            self.nc, self.nv = d.nc, d.nv
            self.ln_ni_nc, self.ln_ni_nv = math.log(self.ni / d.nc), math.log(self.ni / d.nv)
            self.ed_kt, self.ea_kt = d.ed / self.vt, d.ea / self.vt
        self.bg_type = d.background_type
        psi_b = self.vt * math.log(abs(d.doping) / (2 * self.ni) + math.sqrt((d.doping / (2 * self.ni)) ** 2 + 1))
        if self.bg_type == PTYPE:
            psi_b = -psi_b
        self.bg_n = self.ni * exp_power(psi_b / self.vt)
        self.bg_p = self.ni * exp_power(-psi_b / self.vt)
        self.surface_type = d.surface_type
        defects = [e == "Enable" for e in d.defect_enable]
        self.b_point, self.b_line, self.b_plane = defects
        # dimensionality  [Requires2D / Requires3D]
        ndim = 1
        if self._requires_2d():
            ndim = 2
        if self._requires_3d():
            ndim = 3
        self.ndim = ndim
        hz = N_MAX_RES[ndim] if d.resolution == "Max" else int(d.resolution)
        self.hz = hz
        self.nz = hz + 1
        self._texture()
        self._transforms()
        self._doping()
        self.generation = np.zeros((self.nx, self.ny, self.nz))
        self.total_generation = 0.0
        self.fca_passes = 0                                              # generation passes of the last solve()
        self._fca_means = self._fca_doping_means() if d.fca_model != "none" else (0.0, 0.0)

    # ------------------------------------------------------------ free-carrier absorption (dev.fca_model)
    def _mean_active(self, v):
        """Mean of a node array over the silicon of the box (the weights of :meth:`volume_average`)."""
        return float((self.wvol * v).sum() / self.wvol.sum())

    def _fca_doping_means(self):
        """(n̄, p̄), cm⁻³: mean carrier densities of the region taken from the doping (majority = net doping)."""
        net = self.ND - self.NA
        return self._mean_active(np.where(net > 0, net, 0.0)), self._mean_active(np.where(net < 0, -net, 0.0))

    def _carrier_fields(self):
        """(n, p) on every node of the box in the current state (0 outside the silicon); needs a solve first."""
        if not hasattr(self, "phip"):
            raise RuntimeError("picaflor-s: the carrier densities need a solve first (solve() or solve_nodes())")
        a = self.A
        xp, xn, _, _ = self._exponents(a)
        p, n = self._carriers(xp, xn)
        # surface nodes: PC3S's Debye-length adjustment, as in its recombination (a surface layer thinner than the node
        # spacing would otherwise count with half a cell)
        pa, na_ = self._debye_adjust(p, n, *self._dopants(self.ND[a], self.NA[a], xp, xn))
        p, n = np.where(self.surfA, pa, p), np.where(self.surfA, na_, n)
        nf = np.zeros((self.nx, self.ny, self.nz))
        pf = np.zeros((self.nx, self.ny, self.nz))
        nf[a], pf[a] = np.real(n), np.real(p)
        return nf, pf

    def fca_mean_densities(self):
        """(n̄, p̄), cm⁻³: the mean electron and hole densities of the region with which the free-carrier absorption
        of the photogeneration is computed (from the doping after a reset, from the solved densities after
        :meth:`solve` with ``fca_model`` set)."""
        return self._fca_means

    def _fca_alpha(self, lam):
        """Free-carrier absorption coefficient of the region at the wavelength (nm), cm⁻¹; 0 without ``fca_model``."""
        d = self.dev
        if d.fca_model == "none":
            return 0.0
        from .temperature import fca_cross_sections
        sn, sp = fca_cross_sections(lam, self.t_kelvin, d.fca_model, d.fca_t_law)
        return float(sn * self._fca_means[0] + sp * self._fca_means[1])

    def free_carriers(self):
        """The free carriers of the solved region for the free-carrier absorption of a wafer model: dict(sheet =
        (N_e, N_h): electrons and holes above the background of the wafer, per projected area, cm⁻² (not below 0);
        profile: for a planar region, rows (z in µm from the surface, n, p in cm⁻³ above the background), else None;
        mean = (n̄, p̄) of all carriers of the region, cm⁻³). ``sheet`` and ``profile`` have the form that
        ``picaflor.Physics.fca_front`` and ``fca_rear`` take. Needs a solve first (a dark solve gives the densities
        without injection)."""
        nf, pf = self._carrier_fields()
        act = self.wvol > 0
        en = np.where(act, nf - self.bg_n, 0.0)
        ep = np.where(act, pf - self.bg_p, 0.0)
        sheet = (max(self.volume_average(en) * self.H, 0.0), max(self.volume_average(ep) * self.H, 0.0))
        profile = None
        if self.tex == PLANAR:
            z_um = np.arange(self.nz) * self.dz * 1e4
            profile = tuple((float(z), max(float(a), 0.0), max(float(b), 0.0))
                            for z, a, b in zip(z_um, en[0, 0, :], ep[0, 0, :]))
        return dict(sheet=sheet, profile=profile, mean=(self._mean_active(nf), self._mean_active(pf)))

    def _requires_2d(self):
        d = self.dev
        if self.tex > PLANAR or self.mode == LATERAL:
            return True
        pos = d.defect_position
        if self.b_point or self.b_line or (self.b_plane and ((d.plane_defect_direction in ("Face", "Side"))
                                                             or pos[2][1] < 100 or pos[2][0] < 100)):
            return True
        return False

    def _requires_3d(self):
        d = self.dev
        if self.tex > GROOVES:
            return True
        pos = d.defect_position
        if self.b_point or (self.b_line and (d.line_defect_direction != "Face" or pos[1][1] < 100)) or \
                (self.b_plane and (d.plane_defect_direction == "Face" or pos[2][1] < 100)):
            return True
        return False

    # ------------------------------------------------------------ CalculateTexture
    def _texture(self):
        d = self.dev
        base = d.base_height_um * 1e-4
        hz = self.hz
        if self.tex == PLANAR:
            hx = hy = int(excel_round(hz / 2))
            self.W = self.L = self.H = base
        else:
            hx = hy = int(excel_round(hz * self.depth / (self.depth + base)))
            self.W = self.L = self.depth / math.tan(self.angle)
            self.H = hz / hx * self.depth
        if self.ndim < 3:
            hy = 1
        if self.ndim < 2:
            hx = 1
        self.hx, self.hy = hx, hy
        self.nx, self.ny = hx + 1, hy + 1
        self.dx = self.W / (self.nx - 1)
        self.dy = self.L / (self.ny - 1)
        self.dz = self.H / (self.nz - 1)
        self.k2x, self.k2y, self.k2z = 1 / self.dx ** 2, 1 / self.dy ** 2, 1 / self.dz ** 2
        if self.ndim < 3:
            self.k2y = 0.0
        if self.ndim < 2:
            self.k2x = 0.0
        self.k2xyz = self.k2x + self.k2y + self.k2z
        nx, ny = self.nx, self.ny
        ks = np.zeros((nx, ny), dtype=int)
        t = math.tan(self.angle)
        for i in range(1, nx + 1):
            for j in range(1, ny + 1):
                if self.tex == PLANAR:
                    ks[i - 1, j - 1] = 1
                    continue
                if self.tex == GROOVES:
                    z = t * (i - 1) * self.dx
                elif self.tex == PYRAMIDS:
                    z = t * (i - 1) * self.dx if j > ny - i + 1 else t * (ny - j) * self.dy
                else:
                    z = t * (i - 1) * self.dx if j > i else t * (j - 1) * self.dy
                if z > self.H:
                    z = self.H
                ks[i - 1, j - 1] = int(vba_round(vba_round(z / self.dz, 1) + 1))
        self.ks = ks - 1                                  # 0-based first solid node
        kk = np.arange(self.nz)[None, None, :]
        self.active = kk >= self.ks[:, :, None]
        self.surf = kk == self.ks[:, :, None]
        self._neighbours()

    def _volume_fraction(self, i, j, nb):
        """[VBA: Functions.VolumeFraction] 1-based i, j; nb = [left, right, rear, front] (1-based), modified."""
        nx, ny = self.nx, self.ny
        vf = 0.5
        if self.tex == GROOVES:
            nb[1] = i
            if i == 1:
                nb[0] = i
                vf = 0.25
            if i == nx:
                nb[1] = nb[0]
                vf = 0.75
        elif self.tex == PYRAMIDS:
            if j >= ny - i + 1:
                nb[1] = i
            if j <= ny - i + 1:
                nb[2] = j
            if j == ny - i + 1:
                vf = 1 / 3
            if i == nx:
                vf = 3 / 4
            if j == 1:
                vf = 3 / 4
            if i == nx and j == 1:
                vf = 2 / 3
            if i == 1 and j == ny:
                nb[0] = i
                nb[3] = j
                vf = 1 / 6
        elif self.tex == INVERTED:
            if j >= i:
                nb[1] = i
            if j <= i:
                nb[3] = j
            if j == i:
                vf = 2 / 3
            if i == 1:
                nb[0] = i
                vf = 1 / 4
            if j == 1:
                nb[2] = j
                vf = 1 / 4
            if i == 1 and j == 1:
                vf = 1 / 3
            if i == nx and j == ny:
                vf = 5 / 6
        return vf

    def _neighbours(self):
        """Neighbour indices of Update / Qgamma / DopantIncrease (symmetry planes, surface repositioning)."""
        nx, ny, nz = self.nx, self.ny, self.nz
        shp = (nx, ny, nz)
        self.NL, self.NR = np.zeros(shp, int), np.zeros(shp, int)
        self.NRe, self.NF = np.zeros(shp, int), np.zeros(shp, int)
        self.NT, self.NB = np.zeros(shp, int), np.zeros(shp, int)
        self.VF = np.ones(shp)
        self.vfs = np.ones((nx, ny))
        for i in range(1, nx + 1):
            for j in range(1, ny + 1):
                nl = i + 1 if i == 1 else i - 1
                nr = i - 1 if i == nx else i + 1
                nre = j + 1 if j == 1 else j - 1
                nf = j - 1 if j == ny else j + 1
                k0 = self.ks[i - 1, j - 1] + 1
                for k in range(k0, nz + 1):
                    nb_ = [nl, nr, nre, nf]
                    nbot = k - 1 if k == nz else k + 1
                    if k == k0:
                        ntop = k
                        vf = self._volume_fraction(i, j, nb_)
                        self.vfs[i - 1, j - 1] = vf
                    else:
                        ntop = k - 1
                        vf = 1.0
                    idx = (i - 1, j - 1, k - 1)
                    self.NL[idx], self.NR[idx], self.NRe[idx], self.NF[idx] = (v - 1 for v in nb_)
                    self.NT[idx], self.NB[idx] = ntop - 1, nbot - 1
                    self.VF[idx] = vf
        # flat gather indices over active nodes, in VBA loop order (i, j, k)
        ii, jj, kk = np.nonzero(self.active)
        self.A = (ii, jj, kk)
        a = self.A
        self.gL = (self.NL[a], jj, kk); self.gR = (self.NR[a], jj, kk)
        self.gRe = (ii, self.NRe[a], kk); self.gF = (ii, self.NF[a], kk)
        self.gT = (ii, jj, self.NT[a]); self.gB = (ii, jj, self.NB[a])
        self.vfA = self.VF[a]
        self.surfA = self.surf[a]
        # VolumeAverage weights
        w = np.zeros((nx, ny, nz))
        w[self.active] = 1.0
        w[self.surf] = np.broadcast_to(self.vfs[:, :, None], (nx, ny, nz))[self.surf]
        w[[0, -1], :, :] /= 2
        w[:, [0, -1], :] /= 2
        w[:, :, -1] /= 2
        self.wvol = w

    def coordinates(self):
        """Node positions (x, y, z) in µm: three 1D arrays of length nx, ny, nz; z = 0 is the top of the box (the
        texture peaks), z = H its bottom."""
        return (np.arange(self.nx) * self.dx * 1e4, np.arange(self.ny) * self.dy * 1e4,
                np.arange(self.nz) * self.dz * 1e4)

    def densities(self):
        """Hole and electron densities (p, n), cm⁻³, of the current state: the Boltzmann expressions of the solver
        without the surface-node Debye adjustment; zero in the void above the texture. Needs a solve first."""
        xp, xn, _, _ = self._exponents((slice(None),) * 3)
        p, n = self._carriers(xp, xn)
        p = np.where(self.active, p, 0.0)
        n = np.where(self.active, n, 0.0)
        return p, n

    def volume_average(self, v):
        """Trapezoid-weighted average of a volume array over the solution box (inactive nodes count as 0)."""
        return float((self.wvol * v).sum()) / (self.nx - 1) / (self.ny - 1) / (self.nz - 1)

    @staticmethod
    def surface_average(s):
        """Trapezoid-weighted average of an (nx, ny) array."""
        wx = np.ones(s.shape[0]); wx[[0, -1]] = 0.5
        wy = np.ones(s.shape[1]); wy[[0, -1]] = 0.5
        return float(wx @ s @ wy) / (s.shape[0] - 1) / (s.shape[1] - 1)

    # ------------------------------------------------------------ CalculateTransforms (Gamma correction only)
    def _transforms(self):
        hx, hy, hz = self.hx, self.hy, self.hz
        m, n, p = np.arange(hx + 1), np.arange(hy + 1), np.arange(hz + 1)
        self.kmnp2 = ((m[:, None, None] * PI / self.W) ** 2 + (n[None, :, None] * PI / self.L) ** 2
                      + (p[None, None, :] * PI / self.H) ** 2)
        f2r = lambda h: np.cos(PI * np.outer(np.arange(h + 1), np.arange(h + 1)) / h)
        sinc = lambda x: np.where(x == 0, 1.0, np.sin(x) / np.where(x == 0, 1.0, x))
        def f2g(h, length):
            ii, mm = np.meshgrid(np.arange(h + 1), np.arange(h + 1), indexing="ij")
            return -mm * PI / length * np.sin(PI * mm * ii / h) * sinc(PI * mm / h)
        self.f2rX, self.f2rY, self.f2rZ = f2r(hx), f2r(hy), f2r(hz)
        self.r2fX, self.r2fY, self.r2fZ = (np.linalg.inv(a) for a in (self.f2rX, self.f2rY, self.f2rZ))
        self.f2gX, self.f2gY, self.f2gZ = f2g(hx, self.W), f2g(hy, self.L), f2g(hz, self.H)


    # ------------------------------------------------------------ surface S and Q
    def _surface_profile(self, shape, peak, valley, log_charge=False):
        nx, ny = self.nx, self.ny
        out = np.zeros((nx, ny))
        for i in range(1, nx + 1):
            for j in range(1, ny + 1):
                if self.tex == PLANAR or shape == "Uniform":
                    out[i - 1, j - 1] = peak
                    continue
                if self.tex == GROOVES:
                    f = (i - 1) / (nx - 1)
                elif self.tex == PYRAMIDS:
                    f = max((i - 1) / (nx - 1), (ny - j) / (ny - 1))
                else:
                    f = max((i - 1) / (nx - 1), (j - 1) / (ny - 1))
                if shape == "Linear":
                    out[i - 1, j - 1] = peak + (valley - peak) * f
                elif log_charge:
                    out[i - 1, j - 1] = math.copysign(1, peak) * float(exp_power(
                        math.log(abs(peak)) + (math.log(abs(valley)) - math.log(abs(peak))) * f)) if peak != 0 else 0.0
                else:
                    out[i - 1, j - 1] = float(exp_power(math.log(peak) + (math.log(valley) - math.log(peak)) * f))
        return out

    def _surface_velocity(self):
        d = self.dev
        sp, sv = d.s_peak, d.s_valley
        if d.s_shape == "Log":
            sp = 1.0 if sp <= 0 else sp
            sv = 1.0 if sv <= 0 else sv
        return self._surface_profile(d.s_shape, sp, sv)

    def _surface_charge(self):
        d = self.dev
        qp, qv = d.charge_peak, d.charge_valley
        if d.charge_shape == "Log":
            qp = 1.0 if qp == 0 else qp
            qv = 1.0 if qv == 0 else qv
        return self._surface_profile(d.charge_shape, qp, qv, log_charge=True)

    # ------------------------------------------------------------ carrier densities and recombination
    def _pn(self):
        xp, xn, _, _ = self._exponents((slice(None),) * 3)
        return self._carriers(xp, xn)

    # ------------------------------------------------------------ Phase F Gate F18: band-gap narrowing of the state
    def _schenk_u(self, php, ps, phn, nd, na, half):
        """The Schenk half-narrowing u (V) of nodes with potentials (φp, ψ, φn) and dopant densities (N_D, N_A):
        u = ΔE_g(n(u), p(u), N_D⁺(u), N_A⁻(u))/2, both bands narrowed by u + half (``half``: the defect half), solved by
        the fixed-point iteration u₀ = 0, u_{k+1} = G(u_k). Every operation is analytic,
        so complex-step perturbations of (φp, ψ, φn) carry through to u."""
        from .schenk import narrowing
        vt = self.vt
        u = np.zeros(np.shape(php), dtype=np.result_type(php, ps, phn, float))
        for _ in range(400):
            xp = (php - ps + (u + half)) / vt
            xn = (ps - phn + (u + half)) / vt
            p, n = self._carriers(xp, xn)
            ndi, nai = self._dopants(nd, na, xp, xn)
            new = 0.5 * narrowing(n, p, ndi, nai, vt)
            du = new - u
            u = new
            if float(np.max(np.real(u))) > 1.0:                 # ΔE_g > 2 V: the iteration is running away
                break
            ok = bool(np.all(np.abs(np.real(du)) <= 1e-16))
            if ok and np.iscomplexobj(du):
                ok = bool(np.all(np.abs(np.imag(du)) <= 1e-12 * np.abs(np.imag(u)) + 1e-290))
            if ok:
                return u
        raise FloatingPointError("the self-consistent Schenk band-gap narrowing has no solution at this state (it did not "
                                 "converge in 400 iterations or grew beyond 2 V; Boltzmann statistics at very high "
                                 "carrier densities has none)")

    def _exponents(self, a, need_p=True, need_n=True):
        """(x_p, x_n, V_p, V_n) at the nodes ``a`` (an index into the node arrays): x_p = (φp − ψ + V_p)/Vt and
        x_n = (ψ − φn + V_n)/Vt, the arguments of the carrier densities; V_p, V_n the narrowings of the two bands: PC3S's
        static ``Vp``, ``Vn`` (the default) or, with ``bgn = "Schenk"``, the state's Schenk narrowing plus the defect half."""
        php, ps, phn = self.phip[a], self.psi[a], self.phin[a]
        if self.schenk:
            half = self.Vp[a]
            vp = vn = self._schenk_u(php, ps, phn, self.ND[a], self.NA[a], half) + half
        else:
            vp, vn = self.Vp[a], self.Vn[a]
        return ((php - ps + vp) / self.vt if need_p else None, (ps - phn + vn) / self.vt if need_n else None, vp, vn)

    def band_narrowing(self):
        """(V_p, V_n): the band-gap narrowing of each band (V) at every node of the box in the current state; with
        ``bgn = "PC3S"`` the static arrays, with ``"Schenk"`` the state's Schenk narrowing (self-consistent with the
        carrier densities) plus the defect half. ΔE_g = V_p + V_n. Needs a solve first."""
        _, _, vp, vn = self._exponents((slice(None),) * 3)
        return vp, vn

    # ------------------------------------------------------------ Phase F Gate F10: statistics and ionisation
    def _carriers(self, xp, xn):
        """(p, n) from the Boltzmann exponents x_p = (φp − ψ + Vp)/Vt, x_n = (ψ − φn + Vn)/Vt (either may be None):
        PC3S's n_i·exp(x) (Boltzmann, the default), or N·F_1/2(x + ln(n_i/N)) with Fermi–Dirac statistics."""
        if not self.fermi_dirac:
            return (None if xp is None else self.ni * exp_power(xp), None if xn is None else self.ni * exp_power(xn))
        from .statistics import fd_half
        return (None if xp is None else self.nv * fd_half(xp + self.ln_ni_nv),
                None if xn is None else self.nc * fd_half(xn + self.ln_ni_nc))

    def _gamma2(self, p, n, xp, xn):
        """γ_p·γ_n = (p/p_Boltzmann)(n/n_Boltzmann): 1 with Boltzmann statistics (then the product is not formed)."""
        if not self.fermi_dirac:
            return 1.0
        return (p / (self.ni * exp_power(xp))) * (n / (self.ni * exp_power(xn)))

    def _dopants(self, nd, na, xp, xn):
        """(N_D⁺, N_A⁻): the dopant densities (full ionisation, the default) or their ionised parts."""
        if not self.incomplete:
            return nd, na
        if self.altermatt:
            from .temperature import ionised_fraction_altermatt as frac
            return (nd * frac(nd, xn + self.ln_ni_nc, self.t_kelvin, self.dev.donor),
                    na * frac(na, xp + self.ln_ni_nv, self.t_kelvin, self.dev.acceptor))
        from .statistics import ionized_acceptors, ionized_donors
        return (ionized_donors(nd, xn + self.ln_ni_nc, self.ed_kt, self.dev.gd),
                ionized_acceptors(na, xp + self.ln_ni_nv, self.ea_kt, self.dev.ga))

    def _debye_adjust(self, p, n, nd, na):
        """Debye-length adjustment of surface-node densities (Update psi and CalculateRecombination)."""
        L = self.dz * self.cos
        thr = 2 * self.vt / self.q_eps / L ** 2
        n_maj = n > p
        rd_n = np.sqrt(2 * self.vt / (n * self.q_eps))
        n2 = np.where(rd_n < L, nd + (n - nd) * rd_n / L, n)
        n2 = np.where((nd > thr) & (n2 > nd), n2 * np.sqrt(n2 / np.where(nd > 0, nd, 1.0)), n2)
        rd_p = np.sqrt(2 * self.vt / (p * self.q_eps))
        p2 = np.where(rd_p < L, na + (p - na) * rd_p / L, p)
        p2 = np.where((na > thr) & (p2 > na), p2 * np.sqrt(p2 / np.where(na > 0, na, 1.0)), p2)
        return np.where(n_maj, p, p2), np.where(n_maj, n2, n)

    def _recombination(self):
        """[VBA: Calculations.CalculateRecombination]"""
        d = self.dev
        a = self.A
        xp, xn, vp, vn = self._exponents(a)
        nie = self.ni * exp_power((vp + vn) / (2 * self.vt))
        p, n = self._carriers(xp, xn)
        s = self.surfA
        pa, na_ = self._debye_adjust(p, n, *self._dopants(self.ND[a], self.NA[a], xp, xn))   # Gate F10: ionised parts
        p = np.where(s, pa, p)
        n = np.where(s, na_, n)
        exc = p * n - nie ** 2 * self._gamma2(p, n, xp, xn)
        if self.auger_model == "constant":
            r = exc / ((p + nie) * d.tau_n + (n + nie) * d.tau_p) + (d.auger_p * p + d.auger_n * n) * exc
        else:                                   # Gate TP8b: an Auger law with its own enhancement factors
            from .temperature import auger_coefficients
            cn, cp = auger_coefficients(self.auger_model, n, p, self.t_kelvin)
            r = exc / ((p + nie) * d.tau_n + (n + nie) * d.tau_p) + (cp * p + cn * n) * exc
        if self.defect.any():
            dm = self.defect[a]
            r = r + np.where(dm, exc / ((p + nie) * d.defect_tau_n_ns * 1e-9 + (n + nie) * d.defect_tau_p_ns * 1e-9), 0.0)
        R = np.zeros((self.nx, self.ny, self.nz), dtype=np.result_type(r))   # complex in N8a's complex-step Jacobian
        R[a] = r
        self.R = R
        i_s, j_s = np.meshgrid(np.arange(self.nx), np.arange(self.ny), indexing="ij")
        k = self.ks
        xp, xn, vp, vn = self._exponents((i_s, j_s, k))
        nie = self.ni * exp_power((vp + vn) / (2 * self.vt))
        p, n = self._carriers(xp, xn)
        exc = p * n - nie ** 2 * self._gamma2(p, n, xp, xn)
        self.sR = self.sS * exc / (p + n + 2 * nie)

    def _mobilities(self, a):
        """(μ_n, μ_p) of Klaassen's model at the nodes ``a`` in the current state (ionised dopants, carrier densities)."""
        from .klaassen import mobility
        xp, xn, _, _ = self._exponents(a)
        p, n = self._carriers(xp, xn)
        nd, na = self._dopants(self.ND[a], self.NA[a], xp, xn)
        return mobility(na, nd, n, p, self.t_kelvin)

    def mobilities(self):
        """(μ_n, μ_p), cm²/(V s), at every node of the box in the current state: Klaassen's model with
        ``mobility = "Klaassen"``, PC1D's otherwise (V_t⁻¹ times the diffusivities ``Dn``, ``Dp``). Needs a solve first;
        nodes outside the silicon hold zero."""
        mu_n, mu_p = np.zeros(self.ND.shape), np.zeros(self.ND.shape)
        a = self.A
        if self.klaassen:
            mu_n[a], mu_p[a] = (np.real(x) for x in self._mobilities(a))
        else:
            mu_n[a], mu_p[a] = self.Dn[a] / self.vt, self.Dp[a] / self.vt
        return mu_n, mu_p

    def _sigma(self, carrier):
        a = self.A
        if self.klaassen:               # Gate K1: σ² = q·carrier density·μ, with μ from the node's own state
            mu_n, mu_p = self._mobilities(a)
            xp, xn, _, _ = self._exponents(a)
            p, n = self._carriers(xp, xn)
            if carrier == HOLES:
                self.sigp[a] = np.sqrt(Q * p * mu_p)
            else:
                self.sign[a] = np.sqrt(Q * n * mu_n)
            return
        if carrier == HOLES:
            p = self._carriers(self._exponents(a, need_n=False)[0], None)[0]
            self.sigp[a] = np.sqrt(Q * p * self.Dp[a] / self.vt)
        else:
            n = self._carriers(None, self._exponents(a, need_p=False)[1])[1]
            self.sign[a] = np.sqrt(Q * n * self.Dn[a] / self.vt)

    # ------------------------------------------------------------ contacts
    def _contact_mask(self, carrier):
        nx, ny, nz = self.nx, self.ny, self.nz
        kk = np.arange(nz)[None, None, :]
        ii = np.arange(nx)[:, None, None]
        m = np.zeros((nx, ny, nz), bool)
        bot = np.broadcast_to(kk == nz - 1, m.shape)
        top = self.surf
        if self.mode == BIPOLAR:
            own = PTYPE if carrier == HOLES else NTYPE
            if self.bg_type == own:
                m = m | bot
            else:
                m = m | top
        elif self.mode == FLOATING:
            m = m | bot
        elif self.mode == LATERAL:
            m = m | np.broadcast_to((ii == 0) | (ii == nx - 1), m.shape)
        return m & self.active

    # ------------------------------------------------------------ Update and RefineLocal
    def _update(self, var):
        a = self.A
        k2x, k2y, k2z = self.k2x, self.k2y, self.k2z
        vf = self.vfA
        s = self.surfA
        L = self.dz * self.cos
        surf_term = np.where(s, self.sR[a[0], a[1]] / L, 0.0)
        if var in (HOLES, ELECTRONS):
            S = self.sigp if var == HOLES else self.sign
            P = self.phip if var == HOLES else self.phin
            gr = (self.generation[a] - self.R[a]) * vf - surf_term
            src = Q * gr / S[a]
            if var == ELECTRONS:
                src = -src
            num = (k2x * S[self.gL] * P[self.gL] + k2x * S[self.gR] * P[self.gR]
                   + k2y * S[self.gRe] * P[self.gRe] + k2y * S[self.gF] * P[self.gF]
                   + k2z * S[self.gT] * P[self.gT] + k2z * S[self.gB] * P[self.gB] + src)
            den = (k2x * S[self.gL] + k2x * S[self.gR] + k2y * S[self.gRe] + k2y * S[self.gF]
                   + k2z * S[self.gT] + k2z * S[self.gB])
            return num / den - P[a]
        xp, xn, _, _ = self._exponents(a)
        p, n = self._carriers(xp, xn)
        q_s = self.sQ[a[0], a[1]]
        adj = s & (np.abs(q_s) > self.vt / (self.q_eps * L))
        nd_i, na_i = self._dopants(self.ND[a], self.NA[a], xp, xn)
        pa, na_ = self._debye_adjust(p, n, nd_i, na_i)          # Gate F10: the ionised parts (= N_D, N_A by default)
        p = np.where(adj, pa, p)
        n = np.where(adj, na_, n)
        charge = np.where(s, q_s / L, 0.0) + (p - n + nd_i - na_i) * vf
        ps = self.psi
        return (((k2x * ps[self.gL] + k2x * ps[self.gR] + k2y * ps[self.gRe] + k2y * ps[self.gF]
                  + k2z * ps[self.gB] + k2z * ps[self.gT] + self.q_eps * charge) / (2 * self.k2xyz) - ps[a])
                / (1 + self.q_eps * (p + n) * vf / (2 * self.vt * self.k2xyz)))

    def _refine_local(self, var):
        a = self.A
        upd = self._update(var)
        if var == PSI:
            sel = np.ones(len(upd), bool)
        else:
            sel = ~self._cmask[var][a]
        absu = np.where(sel, np.abs(upd), -1.0)
        idx = int(np.argmax(absu))
        max_delta = float(absu[idx]) if absu[idx] > 0 else 0.0
        sign = float(np.sign(upd[idx])) if max_delta > 0 else 0.0
        lim = upd * self.vt / (np.abs(upd) + self.vt)
        if var == PSI:
            self.psi[a] = self.psi[a] + lim
        else:
            damp = self.dev.damping * self.vt / (abs(self.voltage) + self.vt) if self.voltage < 0 else self.dev.damping
            arr = self.phip if var == HOLES else self.phin
            arr[a] = np.where(sel, arr[a] + damp * lim, arr[a])
        return sign * max_delta

    # ------------------------------------------------------------ initial values
    def _init_phi(self):
        d = self.dev
        shp = (self.nx, self.ny, self.nz)
        self.phip, self.phin = np.zeros(shp), np.zeros(shp)
        a = self.A
        if self.mode in (BIPOLAR, FLOATING, FLATBAND):
            self.phip[a] = self.voltage / 2
            self.phin[a] = -self.voltage / 2
        elif self.mode == OPEN:
            g = self.total_generation
            if g * d.doping * d.tau_n * self.ni == 0:
                voc = 0.0
            else:
                voc = self.vt * math.log(g * abs(d.doping) * d.tau_n / self.ni ** 2)
            self.phip[a] = voc / 2
            self.phin[a] = -voc / 2
        elif self.mode == LATERAL:
            ramp = self.voltage * (0.5 - a[0] / (self.nx - 1))
            if self.surface_type == PTYPE:
                self.phip[a] = ramp
            else:
                self.phin[a] = ramp

    def _neutral_shifts(self, a):
        """The Schenk narrowing (V_p, V_n) of the neutral, fully ionised state at the nodes ``a`` plus the defect
        half: the starting value of ψ only."""
        from .schenk import narrowing
        nd, na = self.ND[a], self.NA[a]
        net = nd - na
        root = np.sqrt((net / 2) ** 2 + self.ni ** 2)
        with np.errstate(divide="ignore", invalid="ignore"):          # both branches are evaluated; one is used
            n0 = np.where(net >= 0, net / 2 + root, self.ni ** 2 / (-net / 2 + root))
        p0 = self.ni ** 2 / n0
        u = 0.5 * narrowing(n0, p0, nd, na, self.vt)
        return u + self.Vp[a], u + self.Vn[a]

    def _init_psi(self):
        a = self.A
        dop = self.NA[a] - self.ND[a]
        vp, vn = self._neutral_shifts(a) if self.schenk else (self.Vp[a], self.Vn[a])
        v = self.phip[a] + vp - self.phin[a] + vn
        e = exp_power(v / self.vt)
        root = np.sqrt((dop / (2 * self.ni)) ** 2 + e)
        with np.errstate(divide="ignore", invalid="ignore"):       # both branches are evaluated; one is used
            pos = self.phip[a] + vp - self.vt * np.log(dop / (2 * self.ni) + root)
            neg = self.phin[a] - vn + self.vt * np.log(-dop / (2 * self.ni) + root)
        self.psi = np.zeros((self.nx, self.ny, self.nz))
        self.psi[a] = np.where(dop > 0, pos, neg)

    # ------------------------------------------------------------ Solve (the button)
    def solve(self):
        """The Solve button for the device's contact mode, voltage and light setting: the generation if Light (never in
        Lateral mode), then :meth:`solve_nodes`; returns a :class:`SolveResult`.  [VBA: Solver.Solve] In Open mode without generation PC3S posts
        "null" and does not solve; the result is then ``converged=False, note="null"``."""
        d = self.dev
        mode = MODES[d.contact_mode]
        if mode == LATERAL and d.illumination != "Dark":
            self.dev = d = replace(d, illumination="Dark")
        self.generation = np.zeros((self.nx, self.ny, self.nz))
        self.total_generation = 0.0
        self.fca_passes = 0
        if d.fca_model != "none":
            self._fca_means = self._fca_doping_means()       # every solve() starts from the doping
        if d.illumination == "Light":
            self.solve_generation()
        if mode == OPEN and self.total_generation == 0:
            return SolveResult(mode, 0.0, False, 0, 0, 0.0, 0.0, 0.0, 0.0, 0.0, (), "null")
        if d.fca_model == "none" or d.illumination != "Light":
            return self.solve_nodes(mode)
        # free-carrier absorption: the generation once more from the solved densities, until it stays (three passes)
        self.fca_passes = 1
        res = self.solve_nodes(mode)
        for _ in range(2):
            g0 = self.total_generation
            nf, pf = self._carrier_fields()
            self._fca_means = (self._mean_active(nf), self._mean_active(pf))
            self.solve_generation()
            if abs(self.total_generation - g0) <= 1e-9 * abs(g0):
                break
            self.fca_passes += 1
            res = self.solve_nodes(mode)
        return res

    # ------------------------------------------------------------ SolveNodes
    def solve_nodes(self, mode=None, voltage=None):
        """Solve for ψ, φp, φn with the current generation, in contact mode ``mode`` (1–5) at ``voltage`` (V; mV in
        Lateral mode; the device's values if None); returns a :class:`SolveResult`.  [VBA: Solver.SolveNodes]
        With ``Numerics(reuse_solves=True)`` a solve whose inputs equal an earlier one's on this object returns that
        solve's state and result."""
        if not self.numerics.reuse_solves:
            return self._solve_nodes(mode, voltage)
        key = self._solve_key(mode, voltage)
        cache = self.__dict__.setdefault("_solve_cache", {})
        if key in cache:
            state, result = cache[key]
            for k, v in state.items():
                setattr(self, k, _copy(v))
            self.solves_reused = getattr(self, "solves_reused", 0) + 1
            return result
        result = self._solve_nodes(mode, voltage)
        cache[key] = ({k: _copy(getattr(self, k)) for k in _STATE}, result)
        return result

    def _solve_key(self, mode, voltage):
        """Everything a solve depends on: the grid (reset count), mode, voltage, generation and the
        device apart from the three fields solve_nodes overrides."""
        import hashlib
        import pickle
        m = self.mode if mode is None else mode
        v = self.dev.voltage if voltage is None else voltage
        dev = replace(self.dev, voltage=0.0, contact_mode="Bipolar", illumination="Dark")
        h = lambda b: hashlib.sha256(b).hexdigest()
        return (self._resets, int(m), float(v), h(np.ascontiguousarray(self.generation).tobytes()),
                float(self.total_generation), h(pickle.dumps(dev, protocol=4)))

    def _solve_nodes(self, mode=None, voltage=None):
        if self.numerics.solver == "newton":               # numerics Gate N8a: the same equations by Newton's method
            from .newton import solve_nodes_newton
            try:
                result = solve_nodes_newton(self, mode, voltage)
                why = None if result.converged else "did not converge"
            except Exception as exc:                       # Gate ND: any failure falls back to the relaxation
                why = f"failed ({type(exc).__name__}: {exc})"
            if why is None:
                return result
            import warnings
            from .numerics import NewtonFallbackWarning
            m = self.mode if mode is None else mode
            v = self.dev.voltage if voltage is None else voltage
            self.newton_fallbacks.append((int(m), float(v)))
            from .limits import with_reference
            warnings.warn(NewtonFallbackWarning(with_reference(
                f"picaflor-s: the Newton solve (mode {int(m)}, {float(v)} V) {why}; solved again by PC3S's relaxation "
                "(Numerics.legacy())", NewtonFallbackWarning.limit)), stacklevel=3)
        d = self.dev
        self.mode = self.mode if mode is None else mode
        v = d.voltage if voltage is None else voltage
        self.voltage = v * 0.001 if self.mode == LATERAL else (0.0 if self.mode == OPEN else v)
        shp = (self.nx, self.ny, self.nz)
        self.sigp, self.sign, self.R = np.zeros(shp), np.zeros(shp), np.zeros(shp)
        self.sR = np.zeros((self.nx, self.ny))
        self._cmask = {HOLES: self._contact_mask(HOLES), ELECTRONS: self._contact_mask(ELECTRONS)}
        self._init_phi()
        self._init_psi()
        self.sS = self._surface_velocity()
        self.sQ = self._surface_charge()
        conv, n_max = d.convergence, d.max_iterations
        fb = 0
        for fb in range(1, n_max + 1):
            for _ in range(N_PSI_LOOPS):
                mdp = self._refine_local(PSI)
            if mdp < conv:
                break
        self.flat_band_loops = fb
        rb = rs = rt = 0.0
        lat = 0.0
        if self.mode != LATERAL:
            self._recombination()
            rb = self.volume_average(self.R) * self.H
            rs = self.surface_average(self.sR) / self.cos
            rt = rb + rs
        g = self.total_generation
        if (g == 0 and self.voltage == 0) or self.mode == FLATBAND:
            return SolveResult(self.mode, self.voltage, True, 0, fb, rt, rb, rs, 0.0, g,
                               residuals=self.residuals(psi_only=True))
        prev = 1.0
        hist = []
        r_prev = None
        counter = 1                                    # For iterationCounter = 1 To nMaxIterations
        while counter <= n_max:
            save_r, save_lat = rt, lat
            if self.mode == OPEN and g > 0 and rt > 0:
                dv = self.vt * math.log(g / rt)
                a = self.A
                self.phip[a] = self.phip[a] + dv / 2
                self.phin[a] = self.phin[a] - dv / 2
            for _ in range(N_LOOPS):
                d_psi = self._refine_local(PSI)
                d_p = d_n = 0.0
                if self.mode == LATERAL:
                    c = HOLES if self.surface_type == PTYPE else ELECTRONS
                    self._sigma(c)
                    if c == HOLES:
                        d_p = self._refine_local(c)
                    else:
                        d_n = self._refine_local(c)
                else:
                    self._sigma(HOLES)
                    self._sigma(ELECTRONS)
                    d_p = self._refine_local(HOLES)
                    d_n = self._refine_local(ELECTRONS)
                    self._recombination()
            rb = self.volume_average(self.R) * self.H
            rs = self.surface_average(self.sR) / self.cos
            rt = rb + rs
            if self.mode == LATERAL:
                lat = self.lateral_current((self.nx - 1) // 2)
            if self.mode == OPEN:
                err = abs((g - rt) / g)
            elif self.mode in (BIPOLAR, FLOATING):
                err = abs((rt - save_r) / max(g, abs(save_r)))
            else:
                err = abs((lat - save_lat) / max(save_lat, lat))
            hist.append((err, d_psi, d_p, d_n))
            if self.numerics.stop == "residual":       # numerics Gate N4: PC3S's test and the estimated φ error
                rr = self.residuals()
                r_k = max(x["max_update"] for k, x in rr.items() if k != "psi" and x is not None) / self.vt
                est = float("inf")
                if r_prev is not None and r_prev > 0:
                    est = r_k / (1 - min(r_k / r_prev, 0.999))
                r_prev = r_k
                if err < conv and prev < 2 * conv and est < conv:
                    break
            elif err < conv and prev < 2 * conv:
                break                                  # Exit For: counter stays <= nMaxIterations
            if abs(Q * rt) > 1000.0:
                counter = n_max
            prev = err
            counter += 1                               # Next iterationCounter
        converged = counter <= n_max
        it = min(counter, n_max)
        return SolveResult(self.mode, self.voltage, converged, it, fb, rt, rb, rs, lat, g, tuple(hist),
                           residuals=self.residuals())

    # ------------------------------------------------------------ residuals (numerics Gate N4)
    def residuals(self, psi_only=False):
        """Residuals of the present state (no state is changed): for ψ, φp and φn, the largest absolute update one more
        relaxation sweep would make (V; φ at non-contact nodes, as RefineLocal) with σp, σn recomputed from the state,
        and the relative residual ‖F‖₂/‖Σ|terms|‖₂ of the discrete equation. An equation that the solve does not relax
        (φ in a flat-band solve; the other carrier in Lateral mode) is None."""
        a = self.A
        saved = self.sigp.copy(), self.sign.copy()
        try:
            self._sigma(HOLES)
            self._sigma(ELECTRONS)
            out = {}
            relaxed = {PSI: True, HOLES: not psi_only, ELECTRONS: not psi_only}
            if self.mode == LATERAL:
                c = HOLES if self.surface_type == PTYPE else ELECTRONS
                relaxed[HOLES if c == ELECTRONS else ELECTRONS] = False
            for var, name in ((PSI, "psi"), (HOLES, "phip"), (ELECTRONS, "phin")):
                if not relaxed[var]:
                    out[name] = None
                    continue
                upd = self._update(var)
                sel = np.ones(len(upd), bool) if var == PSI else ~self._cmask[var][a]
                f, scale = self._equation_terms(var)
                den = float(np.linalg.norm(scale[sel]))
                out[name] = dict(max_update=float(np.max(np.abs(upd[sel]))) if sel.any() else 0.0,
                                 relative=float(np.linalg.norm(f[sel])) / den if den > 0 else 0.0)
            return out
        finally:
            self.sigp, self.sign = saved

    def _equation_terms(self, var):
        """F (the residual of the relaxed equation at each active node) and Σ|terms| (its neighbour and source terms
        in absolute value), from the expressions of _update."""
        a = self.A
        k2x, k2y, k2z = self.k2x, self.k2y, self.k2z
        vf = self.vfA
        s = self.surfA
        L = self.dz * self.cos
        nbs = ((k2x, self.gL), (k2x, self.gR), (k2y, self.gRe), (k2y, self.gF), (k2z, self.gT), (k2z, self.gB))
        if var in (HOLES, ELECTRONS):
            S = self.sigp if var == HOLES else self.sign
            P = self.phip if var == HOLES else self.phin
            surf_term = np.where(s, self.sR[a[0], a[1]] / L, 0.0)
            src = Q * ((self.generation[a] - self.R[a]) * vf - surf_term) / S[a]
            if var == ELECTRONS:
                src = -src
            terms = [k * S[g] * (P[g] - P[a]) for k, g in nbs] + [src]
        else:
            xp, xn, _, _ = self._exponents(a)
            p, n = self._carriers(xp, xn)
            q_s = self.sQ[a[0], a[1]]
            adj = s & (np.abs(q_s) > self.vt / (self.q_eps * L))
            nd_i, na_i = self._dopants(self.ND[a], self.NA[a], xp, xn)
            pa, na_ = self._debye_adjust(p, n, nd_i, na_i)
            p = np.where(adj, pa, p)
            n = np.where(adj, na_, n)
            charge = np.where(s, q_s / L, 0.0) + (p - n + nd_i - na_i) * vf
            terms = [k * (self.psi[g] - self.psi[a]) for k, g in nbs] + [self.q_eps * charge]
        return sum(terms), sum(np.abs(t) for t in terms)

    # ------------------------------------------------------------ CurrentDensity / LateralCurrent
    def _current_x(self, carrier, i, j, k):
        """[VBA: Functions.CurrentDensity] x component without Gamma correction (0-based i, j, k)."""
        nx, ny = self.nx, self.ny
        nl = i if i == 0 else i - 1
        nr = i if i == nx - 1 else i + 1
        if k == self.ks[i, j]:
            I, J = i + 1, j + 1
            if self.tex == GROOVES:
                nr = i
            elif self.tex == PYRAMIDS:
                if J >= ny - I + 1:
                    nr = i
            elif self.tex == INVERTED:
                if J >= I:
                    nr = i
        S = self.sigp if carrier == HOLES else self.sign
        P = self.phip if carrier == HOLES else self.phin
        jx = (S[nl, j, k] * S[i, j, k] * (P[nl, j, k] - P[i, j, k])
              + S[nr, j, k] * S[i, j, k] * (P[i, j, k] - P[nr, j, k])) / (2 * self.dx)
        if nl == i or nr == i:
            jx = 2 * jx
        return jx

    def lateral_current(self, i):
        """Current (A) of the surface layer's majority carrier through the x plane ``i`` (0-based), with trapezoid
        and cut-cell weights; Lateral mode reports it for the mid-plane.  [VBA: Functions.LateralCurrent]"""
        tot = 0.0
        ny, nz = self.ny, self.nz
        I = i + 1
        for j in range(ny):
            J = j + 1
            for k in range(self.ks[i, j], nz):
                f = 1.0
                if k == self.ks[i, j]:
                    f = 0.5
                    if self.tex == PYRAMIDS:
                        if J == 1:
                            f = 3 / 4
                        if J == ny - I + 1:
                            f = 3 / 8
                        if I == self.nx and J == 1:
                            f = 1 / 2
                        if I == 1 and J == ny:
                            f = 1 / 4
                    elif self.tex == INVERTED:
                        if J == 1:
                            f = 1 / 4
                        if J == I:
                            f = 5 / 8
                        if I == 1 and J == 1:
                            f = 1 / 2
                        if I == self.nx and J == ny:
                            f = 3 / 4
                if k == nz - 1:
                    f = f / 2
                if j == 0 or j == ny - 1:
                    f = f / 2
                tot += f * self._current_x(self.surface_type, i, j, k) * self.dy * self.dz
        return tot

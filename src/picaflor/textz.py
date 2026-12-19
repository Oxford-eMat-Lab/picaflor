"""Text-Z optics (Fell et al., IEEE J. Photovolt. 6, 611 (2016); Quokka3's Text-Z model).

The optics are lumped into the external transmission T_ext(λ) and the path-length enhancement Z(λ): the generated
fraction is A_G = 1 − exp(−αZW) (Fell 2016 Eq. (3)), J_G = q Σ Φ T_ext A_G (Eq. (5)), and the generation profile is the
first pass at the bulk angle θ_1 plus the rest spread evenly over the thickness (Eq. (6)):

    G(ζ, λ) = Φ T_ext (α/cos θ_1) e^{−αζ/cos θ_1} + W⁻¹ Φ T_ext (e^{−α l_1} − e^{−αZW}),   l_1 = W/cos θ_1.

When ZW < l_1 the remainder is 0 and the first pass is scaled to Φ T_ext A_G. Z models: "user" (a Z(α) table, linear in
ln α), "4n2" (4n²), "green" (Green 2002), "mcintosh" (Fell 2016 Eq. (7)), "basore" (the extended Basore model: A from
the pass series with first-pass reflectances R_f1, R_b1, later-pass R_fn, R_bn and the Lambertian diffuse pass
T_n = e^{−x}(1 − x) + x²E1(x), x = αW). The result is a user generation G(z) for picaflor's electrical solve.

With `Physics.fca_model` on the device the free carriers absorb too: the optical depth
of the bulk's and the two surface regions' free carriers (`fca_depth`) is added to αW in A = 1 − exp(−ZαW), and the
band-to-band share αW/x_tot of it generates (`TextZ.absorbed`, `TextZ.j_fca`). Without the option nothing changes.
"""
from __future__ import annotations

import dataclasses
import math
from dataclasses import dataclass, field

import numpy as np
from scipy.special import exp1

from .units import HC, Q

MODELS = ("user", "4n2", "green", "mcintosh", "basore")


def t_diffuse(x):
    """Transmission of one Lambertian (diffuse) pass through a layer of optical thickness x = αW."""
    x = np.asarray(x, float)
    with np.errstate(over="ignore", invalid="ignore"):
        out = np.exp(-x) * (1 - x) + x ** 2 * exp1(np.where(x > 0, x, 1.0))
    return np.where(x > 0, out, 1.0)


def z_green(alpha_w, n):
    """Green 2002: Z = 4 + ln(n² + (1 − n²)e^{−4αW})/(αW)."""
    x = np.asarray(alpha_w, float)
    # ln(n² + (1 − n²)e^{−4x}) = log1p(−(n² − 1)·expm1(−4x)): no cancellation as αW → 0
    return 4.0 + np.log1p(-(n ** 2 - 1) * np.expm1(-4 * x)) / x


def z_mcintosh(alpha_w, z0, zinf, zp):
    """Fell 2016 Eq. (7): Z = Z∞ + ln(Z0/Z∞ − (Z0/Z∞ − 1)e^{−αZ∞ZpW})/(αZpW)."""
    x = np.asarray(alpha_w, float)
    r = z0 / zinf
    # ln(r − (r − 1)e^{−y}) = log1p(−(r − 1)·expm1(−y)): no cancellation as αW → 0
    return zinf + np.log1p(-(r - 1) * np.expm1(-x * zinf * zp)) / (x * zp)


def basore_rat(alpha_w, rf1, rfn, rb1, rbn, theta1_deg=0.0, rear="diffuse", front="diffuse", first="angle"):
    """(A, R_esc, T) of the extended Basore model (T_ext = 1, no parasitic absorption), from the pass series: pass 1
    at θ_1 (or diffuse with first="diffuse"), pass 2 after the rear (diffuse if the rear is diffuse, else at θ_1),
    later passes diffuse if either side is diffuse (else at θ_1)."""
    x = np.asarray(alpha_w, float)
    td = t_diffuse(x)
    ta = np.exp(-x / math.cos(math.radians(theta1_deg)))
    t1 = td if first == "diffuse" else ta
    t2 = td if (rear == "diffuse" or first == "diffuse") else ta
    tn = td if (rear == "diffuse" or front == "diffuse" or first == "diffuse") else ta
    xx = t1 * rb1 * t2 * rf1
    q = tn ** 2 * rbn * rfn
    a = 1 - t1 + t1 * rb1 * (1 - t2) + xx * (1 - tn) * (1 + rbn * tn) / (1 - q)
    t = t1 * (1 - rb1) + xx * tn * (1 - rbn) / (1 - q)
    r = t1 * rb1 * t2 * (1 - rf1) + xx * tn ** 2 * rbn * (1 - rfn) / (1 - q)
    return a, r, t


def _lin(tab, x):
    tab = np.asarray(tab, float)
    return np.interp(x, tab[:, 0], tab[:, 1])


@dataclass(frozen=True)
class TextZ:
    """Text-Z optics. `t_ext`: ((λ nm, T_ext), ...) (linear, held beyond the ends) or a number; `model` and its
    inputs: n (refractive index: a number or ((λ, n), ...); no default) for "4n2" and "green"; `z_table`
    ((α cm⁻¹, Z), ...) for "user"; (z0, zinf, zp) for "mcintosh"; `basore` = dict(rf1, rfn, rb1, rbn, rear, front)
    for "basore". `theta1_deg`: the first pass's angle in the bulk (0: planar front).

    `spectral` (default False) keeps the wavelength resolution of the optics for the quantum efficiency. Off, the light
    is the one depth profile summed over the spectrum (`generation`), which is all a light I-V needs, and a quantum
    efficiency is refused. On, the generation of a single wavelength can be asked for (`monochromatic`) and the quantum
    efficiency tasks (`Simulation.eqe_fast`, `Simulation.eqe_accurate`) scan the wavelengths of their range with it,
    each with the profile and the scaling to Φ T_ext A_G that `generation` uses. The setting changes no light
    I-V and no generation table; it costs one generation table per wavelength of the scan (the optics are evaluated at
    every wavelength of the range, and the electrical solve of the accurate quantum efficiency is done at each)."""
    t_ext: object
    model: str = "green"
    n: object = None
    z_table: tuple = None
    z0: float = None
    zinf: float = None
    zp: float = None
    basore: dict = field(default=None, hash=False, compare=False)
    theta1_deg: float = 0.0
    spectral: bool = False

    def check(self):
        if self.model not in MODELS:
            raise ValueError(f"TextZ.model: one of {MODELS}")
        if self.model in ("4n2", "green") and self.n is None:
            raise ValueError("TextZ: the refractive index n is needed for '4n2' and 'green'")
        if self.model == "user" and self.z_table is None:
            raise ValueError("TextZ: 'user' needs z_table ((alpha, Z), ...)")
        if self.model == "mcintosh" and None in (self.z0, self.zinf, self.zp):
            raise ValueError("TextZ: 'mcintosh' needs z0, zinf, zp")
        if self.model == "basore" and not self.basore:
            raise ValueError("TextZ: 'basore' needs basore=dict(rf1, rfn, rb1, rbn[, rear, front])")
        if not (0 <= self.theta1_deg < 90):
            raise ValueError("TextZ.theta1_deg in [0, 90)")
        if not isinstance(self.spectral, (bool, np.bool_)):
            raise ValueError("TextZ.spectral is True or False")
        return self

    def text(self, lam):
        if isinstance(self.t_ext, (int, float)):
            return np.full_like(np.asarray(lam, float), float(self.t_ext))
        return _lin(self.t_ext, lam)

    def n_at(self, lam):
        if isinstance(self.n, (int, float)):
            return np.full_like(np.asarray(lam, float), float(self.n))
        return _lin(self.n, lam)

    def z(self, alpha, lam, w):
        """Z at absorption coefficient α (cm⁻¹), wavelength λ (nm) and thickness W (cm)."""
        x = np.asarray(alpha, float) * w
        m = self.model
        if m == "4n2":
            return 4 * self.n_at(lam) ** 2 * np.ones_like(x)
        if m == "green":
            return z_green(x, self.n_at(lam))
        if m == "mcintosh":
            return z_mcintosh(x, self.z0, self.zinf, self.zp)
        if m == "user":
            t = np.asarray(self.z_table, float)
            return np.interp(np.log(np.asarray(alpha, float)), np.log(t[:, 0]), t[:, 1])
        b = dict(rear="diffuse", front="diffuse")
        b.update(self.basore)
        a, _, _ = basore_rat(x, b["rf1"], b["rfn"], b["rb1"], b["rbn"], self.theta1_deg, b["rear"], b["front"],
                             b.get("first", "angle"))
        with np.errstate(divide="ignore"):
            return -np.log1p(-a) / x                     # A = 1 (αW large): Z = ∞, A_G = 1

    def absorbed(self, alpha, lam, w, extra=0.0):
        """A_G = 1 − exp(−αZW) (inside the wafer; T_ext not included). With free-carrier absorption (`extra` > 0, the
        optical depth of the free carriers at normal incidence: the bulk's α_FCA W plus the two surface regions'
        σ_n N_e + σ_p N_h): x_tot = αW + extra, A_tot = 1 − exp(−Z(x_tot/W) x_tot), A_G = A_tot αW/x_tot (the
        free carriers take the share extra/x_tot of what is absorbed; the surface regions are lumped with the bulk)."""
        if extra == 0.0:
            return -np.expm1(-np.asarray(alpha, float) * self.z(alpha, lam, w) * w)
        x_tot = float(alpha) * w + extra
        return -math.expm1(-float(self.z(x_tot / w, lam, w)) * x_tot) * (float(alpha) * w / x_tot)

    def profile(self, alpha, lam, w, phi, extra=0.0):
        """G(ζ) (cm⁻³ s⁻¹) for incident photon flux phi (cm⁻² s⁻¹): a callable of ζ (cm). `extra`: see `absorbed`
        (the first pass is then attenuated with the total coefficient, its band-to-band share generating)."""
        ph = phi * float(self.text(lam))
        c = math.cos(math.radians(self.theta1_deg))
        l1 = w / c
        a_tot = float(self.absorbed(alpha, lam, w, extra))
        if extra != 0.0:
            a_t = alpha + extra / w                      # total coefficient, the free carriers spread over W
            a1 = -math.expm1(-a_t * l1) * (alpha / a_t)
            if a_tot >= a1:
                rem, k = ph * (a_tot - a1) / w, 1.0
            else:
                rem, k = 0.0, a_tot / a1
            return lambda zeta: k * ph * alpha / c * np.exp(-a_t * np.asarray(zeta, float) / c) + rem
        a1 = -math.expm1(-alpha * l1)
        if a_tot >= a1:
            rem = ph * (a_tot - a1) / w
            k = 1.0
        else:
            rem, k = 0.0, a_tot / a1
        return lambda zeta: k * ph * alpha / c * np.exp(-alpha * np.asarray(zeta, float) / c) + rem

    def generation(self, dev, n_points=400, suns=None):
        """The device's front-light generation as a UserGeneration (each wavelength's profile on the grid scaled so
        that its trapezoid integral is Φ T_ext A_G exactly, Fell 2016 step 7)."""
        from .generation import UserGeneration
        self.check()
        h_um = float(dev.height_um)
        w = h_um * 1e-4
        z_um = np.unique(np.concatenate([[0.0], np.geomspace(1e-3, h_um, n_points - 1), [h_um]]))
        z = z_um * 1e-4
        g = np.zeros_like(z)
        suns = dev.illumination.front_suns if suns is None else suns
        for lam, phi, alpha in spectrum_rows(dev, suns):
            extra = fca_depth(dev, lam)
            prof = self.profile(alpha, lam, w, phi, extra)(z)
            target = phi * float(self.text(lam)) * float(self.absorbed(alpha, lam, w, extra))
            tz = np.trapezoid(prof, z)
            if tz > 0:
                g += prof * (target / tz)
        return UserGeneration(z_um=tuple(z_um), g=tuple(g), optics=self)

    def monochromatic(self, dev, lam, alpha, phi, n_points=400):
        """The generation of one wavelength as a UserGeneration: the profile of `generation` for a single row, on the
        same depth grid and scaled in the same way so that its trapezoid integral is Φ T_ext A_G exactly. `lam` in nm,
        `alpha` in cm⁻¹, `phi` the incident photon flux in cm⁻² s⁻¹. A wavelength that the optics skip in `generation`
        (α·H·MAX_PASSES ≤ SMALL_DELTA) has no generation: the table is zero. The same optics as `generation`, with the
        wavelength of the call."""
        from .generation import UserGeneration
        from .lambertian import MAX_PASSES, SMALL_DELTA
        self.check()
        h_um = float(dev.height_um)
        w = h_um * 1e-4
        z_um = np.unique(np.concatenate([[0.0], np.geomspace(1e-3, h_um, n_points - 1), [h_um]]))
        z = z_um * 1e-4
        g = np.zeros_like(z)
        if lam > 0 and phi > 0 and alpha * w * MAX_PASSES > SMALL_DELTA:
            extra = fca_depth(dev, lam)
            prof = self.profile(alpha, lam, w, phi, extra)(z)
            target = phi * float(self.text(lam)) * float(self.absorbed(alpha, lam, w, extra))
            tz = np.trapezoid(prof, z)
            if tz > 0:
                g = prof * (target / tz)
        return UserGeneration(z_um=tuple(z_um), g=tuple(g), optics=self)

    def jg(self, dev, suns=None):
        """J_G = q Σ Φ T_ext A_G (A/cm²)."""
        suns = dev.illumination.front_suns if suns is None else suns
        w = float(dev.height_um) * 1e-4
        return float(sum(Q * phi * float(self.text(lam)) * float(self.absorbed(alpha, lam, w, fca_depth(dev, lam)))
                         for lam, phi, alpha in spectrum_rows(dev, suns)))

    def j_fca(self, dev, suns=None):
        """The current density (A/cm²) that free-carrier absorption takes with `Physics.fca_model`:
        q Σ Φ T_ext A_tot extra/x_tot (0 without the option)."""
        suns = dev.illumination.front_suns if suns is None else suns
        w = float(dev.height_um) * 1e-4
        out = 0.0
        for lam, phi, alpha in spectrum_rows(dev, suns):
            extra = fca_depth(dev, lam)
            if extra > 0:
                out += Q * phi * float(self.text(lam)) * float(self.absorbed(alpha, lam, w, extra)) * extra / (alpha * w)
        return float(out)


def fca_depth(dev, lam):
    """Optical depth of the device's free carriers at normal incidence at the wavelength `lam` (nm), with
    `Physics.fca_model`: α_FCA W of the bulk (if `fca_bulk`; equilibrium densities plus `fca_dn`) plus
    σ_n N_e + σ_p N_h of the front and rear regions (`fca_front`, `fca_rear`; a profile counts with its sheet
    densities). 0.0 without the option. Regions per sheet resistance (`fca_*_by_sheet`) are refused: Text-Z has
    no lateral structure."""
    ph = getattr(dev, "physics", None)
    if ph is None or ph.fca_model == "none":
        return 0.0
    if ph.fca_front_by_sheet or ph.fca_rear_by_sheet:
        raise ValueError("Text-Z optics: Physics.fca_front_by_sheet and fca_rear_by_sheet need the surface layout "
                         "of PC3D's optics; give one region per face (fca_front, fca_rear)")
    from . import tmodels
    from .units import T_OFFSET
    t = dev.temperature_c + T_OFFSET
    sn, sp = (float(v) for v in tmodels.fca_cross_sections(float(lam), t, ph.fca_model, ph.fca_t_law))
    out = 0.0
    if ph.fca_bulk:
        n0, p0 = tmodels.fca_equilibrium(dev)
        out += (sn * (n0 + ph.fca_dn) + sp * (p0 + ph.fca_dn)) * float(dev.height_um) * 1e-4
    for region in (ph.fca_front, ph.fca_rear):
        n_e, n_h = tmodels.fca_region_sheet(region)
        out += sn * n_e + sp * n_h
    return float(out)


def spectrum_rows(dev, suns):
    """(λ nm, Φ cm⁻² s⁻¹, α cm⁻¹) of the spectrum table's rows up to its first maximum λ, with the filter column
    applied, Φ = suns·filter·P/10⁴·λ/(q·hc), skipping the rows PC3D's optics skip (α·H·100 ≤ 10⁻³)."""
    from .lambertian import MAX_PASSES, SMALL_DELTA
    sp = np.asarray(dev.spectrum, float)
    n_max = int(np.argmax(sp[:, 0]))
    h = float(dev.height_um) * 1e-4
    out = []
    for lam, power, alpha, filt in sp[: n_max + 1]:
        if lam > 0 and power > 0 and alpha * h * MAX_PASSES > SMALL_DELTA:
            out.append((float(lam), suns * 0.01 * filt * power / 10000 * lam / (Q * HC), float(alpha)))
    return out


def textz_device(dev, optics: TextZ, n_points=400):
    """The device with its generation replaced by the Text-Z generation."""
    return dataclasses.replace(dev, user_generation=optics.generation(dev, n_points))

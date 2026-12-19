"""PC3D photogeneration with specular and Lambertian light on laterally varying surfaces, in 2D or 3D.

Port of Photogeneration.SolveGeneration, Photogeneration.CalculatePhotogeneration and
Photogeneration.CalculateBuriedPhotogeneration (Basore 2019 extension of Green's Lambertian approximation).
Diffuse light is carried in the lateral DCT basis of the electrical solver (r2fX/r2fY, f2rX/f2rY).
In 2D, nHarmonicsY = 1 and nNodesY = 2, exactly as PC3D.
"""
from __future__ import annotations

import math

import numpy as np

from . import fourier as fz
from .data import interpolate_columns
from .device import PC3DDevice, SurfaceNodes
from .units import HC, PI, Q

SMALL_DELTA = 0.001       #: rSmallDelta
MAX_PASSES = 100          #: nMaxPasses


def _pow067(x):
    return 0.0 if x <= 0 else x ** 0.67


def _fca_classes(dev, side, nx, ny):
    """The free-carrier regions of one face with `Physics.fca_<side>_by_sheet`: [(region, weights (nx, ny)), ...],
    the weights being each node's share of the surface regions of that class (the engine's own mapping of the
    surface tables or layout, applied to an indicator), or None without the option. The class of a region is the
    row whose sheet resistance equals the region's; regions that match no row keep `Physics.fca_<side>`."""
    import dataclasses
    from .device import map_surface
    ph = dev.physics
    rows = getattr(ph, f"fca_{side}_by_sheet")
    if not rows:
        return None
    d = dev.fitted()
    layout = getattr(d, f"{side}_layout")
    spec = getattr(d, side)

    def weights(match):
        """Node weights of the regions whose sheet resistance satisfies `match`."""
        if layout is not None:
            import copy
            lay = copy.deepcopy(layout)
            for props in [lay.background] + [f.props for f in lay.features]:
                props.trans = 100.0 if match(props.sheet_rho) else 0.0
            return lay.map_nodes(d.width, d.length, nx, ny, d.p_type).trans
        ind = np.where(match(np.asarray(spec.sheet_rho, float)), 100.0, 0.0)
        return map_surface(dataclasses.replace(spec, trans=ind), d.width, d.length, nx, ny, d.p_type, d.enable3d).trans

    out, rest = [], np.ones((nx, ny))
    for rho, n_e, n_h in rows:
        w = weights(lambda v, rho=float(rho): np.asarray(v, float) == rho)
        out.append(((float(n_e), float(n_h)), w))
        rest = rest - w
    out.append((getattr(ph, f"fca_{side}"), np.clip(rest, 0.0, 1.0)))
    return out


class Photogeneration:
    """Optics on a fixed node grid. dev must be fitted (PC3DDevice.fitted())."""

    def __init__(self, dev: PC3DDevice, hx: int, hy: int, hz: int, front: SurfaceNodes, rear: SurfaceNodes):
        self.dev = dev
        self.hx, self.hy, self.hz = hx, hy, hz
        self.nx, self.ny, self.nz = hx + 1, hy + 1, hz + 1
        self.front, self.rear = front, rear
        self.f2rX, self.r2fX = fz.f2r(hx), fz.r2f(hx)
        self.f2rY, self.r2fY = fz.f2r(hy), fz.r2f(hy)
        m = np.arange(hx + 1)[:, None]
        n = np.arange(hy + 1)[None, :]
        self.keff = PI * np.sqrt((m / dev.width) ** 2 + (n / dev.length) ** 2)
        self.n_el = (self.nx - 1) * (self.ny - 1)
        wx = np.ones(self.nx); wx[[0, -1]] = 0.5
        wy = np.ones(self.ny); wy[[0, -1]] = 0.5
        self.wxy = wx[:, None] * wy[None, :]
        self.dz = dev.height / (self.nz - 1)
        sl = dev.spectral[:, 0]
        self._spec_rows = [k for k in range(len(sl))]
        ph = dev.physics
        self._fca_on = ph.fca_model != "none"       # free-carrier absorption (Physics.fca_*; off: PC3D's optics)
        self.fca_bulk_on = self._fca_on and ph.fca_bulk
        self.fca_dn = float(ph.fca_dn)              #: excess density of the bulk's free-carrier absorption, cm⁻³
        if self._fca_on:
            from . import tmodels
            self._fca_n0p0 = tmodels.fca_equilibrium(dev) if ph.fca_bulk else None
            # regions with their own sheet densities (Physics.fca_*_by_sheet): per face, the classes (region spec,
            # node weights (nx, ny)); None: one region per face
            self._fca_classes = {side: _fca_classes(dev, side, self.nx, self.ny) for side in ("front", "rear")}
            if dev.user_generation is not None and getattr(dev.user_generation, "optics", None) is None:
                import warnings
                from .robust import with_reference
                w = UserWarning(with_reference("Physics.fca_model is set, but the device has a given generation profile: "
                                               "free-carrier absorption acts on PC3D's pass optics and on Text-Z "
                                               "optics, and does not change a profile that is given.", "L72"))
                w.limit = "L72"                    # limitation L72: free-carrier absorption outside the pass optics
                warnings.warn(w, stacklevel=3)

    # ------------------------------------------------------------------ transforms
    def _r2f(self, s):
        return (self.r2fX @ s) @ self.r2fY.T

    def _f2r(self, f):
        return self.f2rX @ f @ self.f2rY.T

    def _transport(self, f, alpha_d, x_green):
        """Diffuse flux harmonics after one pass through the wafer."""
        h = self.dev.height
        kh = self.keff * h
        gamma = (2 + x_green) / (1 + x_green + 0.4 * kh)
        ok = (gamma * alpha_d < 10) & (kh < 10)
        out = f * (2 / (1 + np.exp(np.where(ok, 0.91 * kh, 0.0)))) * np.exp(np.where(ok, -gamma * alpha_d, 0.0))
        return np.where(ok, out, 0.0)

    # ------------------------------------------------------------------ free-carrier absorption
    def _fca(self, lam, alpha):
        """(α_par of the bulk in cm⁻¹, t_s and t_d of one crossing of the front region, the same of the rear region)
        at one wavelength; (0, 1, 1, 1, 1) without `Physics.fca_model`."""
        if not self._fca_on:
            return 0.0, 1.0, 1.0, 1.0, 1.0
        from . import tmodels
        from .units import T_OFFSET
        ph = self.dev.physics
        t = self.dev.temperature_c + T_OFFSET
        a_par = 0.0
        if self._fca_n0p0 is not None:
            n0, p0 = self._fca_n0p0
            a_par = float(tmodels.alpha_fca(lam, n0 + self.fca_dn, p0 + self.fca_dn, t, ph.fca_model, ph.fca_t_law))
        out = [a_par]
        for side, region in (("front", ph.fca_front), ("rear", ph.fca_rear)):
            classes = self._fca_classes[side]
            if classes is None:                    # one region per face: two numbers
                out.extend(tmodels.fca_region_transmission(region, lam, t, ph.fca_model, ph.fca_t_law, alpha))
                continue
            ts, td = 0.0, 0.0                      # per node: the area-weighted mean over the regions in its patch
            for reg, wgt in classes:
                a, b = tmodels.fca_region_transmission(reg, lam, t, ph.fca_model, ph.fca_t_law, alpha)
                ts, td = ts + a * wgt, td + b * wgt
            out.extend((ts, td))
        return tuple(out)

    # ------------------------------------------------------------------ CalculatePhotogeneration
    def calculate(self, lam, alpha, front_power, rear_power, front_illum, rear_illum):
        """Returns (photoGen cm^-2 s^-1, vGen (nx, ny, nz) cm^-3 s^-1)."""
        d = self.dev
        F, R = self.front, self.rear
        nx, ny, nz = self.nx, self.ny, self.nz
        vgen = np.zeros((nx, ny, nz))
        a_par, tsf, tdf, tsr, tdr = self._fca(lam, alpha)      # all neutral (0, 1, 1, 1, 1) unless Physics.fca_model
        alpha_bb = alpha
        alpha = alpha + a_par                                  # the light is absorbed with the total coefficient
        alpha_d = alpha * d.height
        t_front = interpolate_columns(lam, d.spectral[:, 0], d.spectral[:, 1]) / 100
        t_rear = interpolate_columns(lam, d.spectral[:, 0], d.spectral[:, 2]) / 100
        k_ph = lam / (Q * HC)
        top_spec0 = front_illum * F.trans * t_front * (1 - F.haze) * front_power * k_ph
        bot_spec0 = rear_illum * R.trans * t_rear * (1 - R.haze) * rear_power * k_ph
        top_diff0 = front_illum * F.trans * t_front * F.haze * front_power * k_ph
        bot_diff0 = rear_illum * R.trans * t_rear * R.haze * rear_power * k_ph
        top_spec, bot_spec, top_diff, bot_diff = top_spec0, bot_spec0, top_diff0, bot_diff0
        x_green = 0.935 * _pow067(alpha_d)
        e_ad = math.exp(-alpha_d) if alpha_d < 10 else 0.0
        g_ref = (2 + x_green) / (1 + x_green)
        e_pass = e_ad * tsf * tsr                              # one pass: the region left, the wafer, the region reached
        save_source = 0.0
        for _ in range(MAX_PASSES):
            save_source = float((top_spec + top_diff + bot_spec + bot_diff).sum())
            if save_source == 0:
                return 0.0, vgen
            bot_spec_in = top_spec * e_pass
            bot_diff_in = self._f2r(self._transport(self._r2f(top_diff * tdf), alpha_d, x_green)) * tdr
            r_spec = bot_spec_in * R.spec_ref * (1 - R.haze) + bot_diff_in * R.spec_ref * (2 - g_ref) * (1 - R.haze)
            r_diff = bot_spec_in * R.diff_ref * R.haze + bot_diff_in * R.diff_ref * ((g_ref - 1) + R.haze * (2 - g_ref))
            bot_spec = bot_spec0 + r_spec
            bot_diff = bot_diff0 + r_diff
            top_spec_in = bot_spec * e_pass
            top_diff_in = self._f2r(self._transport(self._r2f(bot_diff * tdr), alpha_d, x_green)) * tdf
            r_spec = top_spec_in * F.spec_ref * (1 - F.haze) + top_diff_in * F.spec_ref * (2 - g_ref) * (1 - F.haze)
            r_diff = top_spec_in * F.diff_ref * F.haze + top_diff_in * F.diff_ref * ((g_ref - 1) + F.haze * (2 - g_ref))
            top_spec = top_spec0 + r_spec
            top_diff = top_diff0 + r_diff
            sum_source = float((top_spec + top_diff + bot_spec + bot_diff).sum())
            if abs(sum_source - save_source) < SMALL_DELTA * save_source:
                break
        cut = SMALL_DELTA * save_source * alpha / self.n_el
        k_idx = np.arange(nz)
        z_top = k_idx * self.dz
        z_bot = (nz - 1 - k_idx) * self.dz
        wz = np.ones(nz); wz[[0, -1]] = 0.5
        photo = 0.0

        def finish(raw, active, absorb_calc):
            raw = np.where(raw < cut, 0.0, raw)
            raw = np.where(active[None, None, :], raw, 0.0)
            absorb_sum = float((self.wxy[:, :, None] * wz[None, None, :] * raw).sum()) * self.dz / self.n_el
            fine = absorb_calc / absorb_sum if absorb_sum > 0 else 1.0
            return np.where(active[None, None, :], raw * fine, 0.0)

        # specular light, front then rear (inside the bulk: after the crossing of the region it leaves)
        for flux, z in ((top_spec * tsf, z_top), (bot_spec * tsr, z_bot)):
            absorb_calc = float((self.wxy * flux).sum()) * (1 - math.exp(-alpha_d)) / self.n_el
            photo += absorb_calc
            active = np.exp(-alpha * z) > SMALL_DELTA
            raw = flux[:, :, None] * (alpha * np.exp(-alpha * z))[None, None, :]
            vgen = vgen + finish(raw, active, absorb_calc)
        # diffuse light, front then rear
        for flux, z in ((top_diff * tdf, z_top), (bot_diff * tdr, z_bot)):
            f = self._r2f(flux)
            absorb_calc = f[0, 0] * (1 - math.exp(-g_ref * alpha_d)) if g_ref * alpha_d < 10 else f[0, 0]
            photo += absorb_calc
            active = np.exp(-alpha * z) > SMALL_DELTA
            raw = np.zeros((nx, ny, nz))
            for k in range(nz):
                if not active[k]:
                    continue
                zk = z[k]
                xg = 0.935 * _pow067(alpha * zk)
                mod = 0.67 * xg / (1 + xg) ** 2
                kz = self.keff * zk
                gamma = (2 + xg) / (1 + xg + 0.47 * kz)
                gp = gamma - mod
                ok = (alpha * zk < 10) & (kz < 10)
                fm = np.where(ok, alpha * f * gp * (2 / (1 + np.exp(np.where(ok, 0.88 * kz, 0.0))))
                              * np.exp(np.where(ok, -gamma * alpha * zk, 0.0)), 0.0)
                raw[:, :, k] = self._f2r(fm)
            vgen = vgen + finish(raw, active, absorb_calc)
        if a_par > 0:                                          # the band-to-band part of what was absorbed
            photo, vgen = photo * (alpha_bb / alpha), vgen * (alpha_bb / alpha)
        return photo, vgen

    # ------------------------------------------------------------------ Phase F, Gate F4d: the optical balance
    def calculate_rat(self, lam, alpha, front_power, rear_power, front_illum, rear_illum):
        """PC3D's multipass optics of :meth:`calculate` with its losses booked (photon fluxes per area, cm⁻² s⁻¹):
        dict(incident, R_ext_front, R_ext_rear, escape_front, escape_rear, A, in_flight, dropped) and the fractions
        R = (R_ext_front + escape_front)/incident, T = (R_ext_rear + escape_rear)/incident, A/incident, ...

        "escape" is the light incident on a face from inside that PC3D's internal reflectances do not return (it lumps
        escape and parasitic absorption at that face). "in_flight" is the next reflection PC3D's iteration did not
        add when it stopped; "dropped" the specular flux PC3D lets vanish when αW ≥ 10 (it books 1 − e^{−αW} absorbed
        and none arriving). A is computed with :meth:`calculate`'s own arithmetic (its ``photo``, bit for bit)."""
        d = self.dev
        F, R = self.front, self.rear
        a_par, tsf, tdf, tsr, tdr = self._fca(lam, alpha)      # neutral unless Physics.fca_model (then "A_fca" is booked)
        alpha_bb = alpha
        alpha = alpha + a_par
        alpha_d = alpha * d.height
        t_front = interpolate_columns(lam, d.spectral[:, 0], d.spectral[:, 1]) / 100
        t_rear = interpolate_columns(lam, d.spectral[:, 0], d.spectral[:, 2]) / 100
        k_ph = lam / (Q * HC)
        avg = lambda m: float((self.wxy * m).sum()) / self.n_el
        inc_f = front_illum * front_power * k_ph * np.ones((self.nx, self.ny))
        inc_r = rear_illum * rear_power * k_ph * np.ones((self.nx, self.ny))
        top_spec0 = front_illum * F.trans * t_front * (1 - F.haze) * front_power * k_ph
        bot_spec0 = rear_illum * R.trans * t_rear * (1 - R.haze) * rear_power * k_ph
        top_diff0 = front_illum * F.trans * t_front * F.haze * front_power * k_ph
        bot_diff0 = rear_illum * R.trans * t_rear * R.haze * rear_power * k_ph
        top_spec, bot_spec, top_diff, bot_diff = top_spec0, bot_spec0, top_diff0, bot_diff0
        x_green = 0.935 * _pow067(alpha_d)
        e_ad = math.exp(-alpha_d) if alpha_d < 10 else 0.0
        g_ref = (2 + x_green) / (1 + x_green)
        e_pass = e_ad * tsf * tsr

        def rear_reflect(spec_in, diff_in):
            r_spec = spec_in * R.spec_ref * (1 - R.haze) + diff_in * R.spec_ref * (2 - g_ref) * (1 - R.haze)
            r_diff = spec_in * R.diff_ref * R.haze + diff_in * R.diff_ref * ((g_ref - 1) + R.haze * (2 - g_ref))
            return r_spec, r_diff

        def front_reflect(spec_in, diff_in):
            r_spec = spec_in * F.spec_ref * (1 - F.haze) + diff_in * F.spec_ref * (2 - g_ref) * (1 - F.haze)
            r_diff = spec_in * F.diff_ref * F.haze + diff_in * F.diff_ref * ((g_ref - 1) + F.haze * (2 - g_ref))
            return r_spec, r_diff

        out = dict(incident=avg(inc_f) + avg(inc_r), R_ext_front=avg(inc_f - (top_spec0 + top_diff0)),
                   R_ext_rear=avg(inc_r - (bot_spec0 + bot_diff0)))
        if float((top_spec + top_diff + bot_spec + bot_diff).sum()) == 0:
            out.update(escape_front=0.0, escape_rear=0.0, A=0.0, in_flight=0.0, dropped=0.0)
            if self._fca_on:
                out["A_fca"] = 0.0
            return self._rat_fractions(out)
        for _ in range(MAX_PASSES):
            save_source = float((top_spec + top_diff + bot_spec + bot_diff).sum())
            bot_spec_in = top_spec * e_pass
            bot_diff_in = self._f2r(self._transport(self._r2f(top_diff * tdf), alpha_d, x_green)) * tdr
            r_spec, r_diff = rear_reflect(bot_spec_in, bot_diff_in)
            bot_spec = bot_spec0 + r_spec
            bot_diff = bot_diff0 + r_diff
            top_spec_in = bot_spec * e_pass
            top_diff_in = self._f2r(self._transport(self._r2f(bot_diff * tdr), alpha_d, x_green)) * tdf
            r_spec, r_diff = front_reflect(top_spec_in, top_diff_in)
            top_spec = top_spec0 + r_spec
            top_diff = top_diff0 + r_diff
            sum_source = float((top_spec + top_diff + bot_spec + bot_diff).sum())
            if abs(sum_source - save_source) < SMALL_DELTA * save_source:
                break
        # absorption: calculate's photo, with its arithmetic
        photo = 0.0
        for flux in (top_spec * tsf, bot_spec * tsr):
            photo += float((self.wxy * flux).sum()) * (1 - math.exp(-alpha_d)) / self.n_el
        for flux in (top_diff * tdf, bot_diff * tdr):
            f = self._r2f(flux)
            photo += f[0, 0] * (1 - math.exp(-g_ref * alpha_d)) if g_ref * alpha_d < 10 else f[0, 0]
        # arrivals of the final departing fluxes and what the faces return of them
        tr_top = self._f2r(self._transport(self._r2f(top_diff * tdf), alpha_d, x_green))   # after the region left
        tr_bot = self._f2r(self._transport(self._r2f(bot_diff * tdr), alpha_d, x_green))
        arr_r_spec = top_spec * e_pass
        arr_r_diff = tr_top * tdr
        arr_f_spec = bot_spec * e_pass
        arr_f_diff = tr_bot * tdf
        if self._fca_on:          # parasitic: the bulk's share, the region each flux leaves and the region it reaches
            out["A_fca"] = photo * (a_par / alpha if alpha > 0 else 0.0) \
                + avg(top_spec * (1 - tsf) + top_diff * (1 - tdf) + bot_spec * (1 - tsr) + bot_diff * (1 - tdr)) \
                + avg(top_spec * (tsf * e_ad * (1 - tsr)) + tr_top * (1 - tdr)
                      + bot_spec * (tsr * e_ad * (1 - tsf)) + tr_bot * (1 - tdf))
            photo = photo * (alpha_bb / alpha if alpha > 0 else 1.0)
        rr_spec, rr_diff = rear_reflect(arr_r_spec, arr_r_diff)
        rf_spec, rf_diff = front_reflect(arr_f_spec, arr_f_diff)
        out["escape_front"] = avg(arr_f_spec + arr_f_diff - (rf_spec + rf_diff))
        out["escape_rear"] = avg(arr_r_spec + arr_r_diff - (rr_spec + rr_diff))
        out["A"] = photo
        # the front reflection of the final bottom flux is in the final top flux; the rear reflection of the final
        # top flux is not yet in the bottom flux: that difference is in flight
        out["in_flight"] = avg(rr_spec + rr_diff - (bot_spec - bot_spec0) - (bot_diff - bot_diff0)) \
            + avg(rf_spec + rf_diff - (top_spec - top_spec0) - (top_diff - top_diff0))
        drop = 0.0 if alpha_d < 10 else math.exp(-alpha_d)
        out["dropped"] = avg(top_spec * tsf + bot_spec * tsr) * drop
        return self._rat_fractions(out)

    @staticmethod
    def _rat_fractions(out):
        inc = out["incident"]
        if inc > 0:
            out["R"] = (out["R_ext_front"] + out["escape_front"]) / inc
            out["T"] = (out["R_ext_rear"] + out["escape_rear"]) / inc
            out["A_frac"] = out["A"] / inc
            out["in_flight_frac"] = out["in_flight"] / inc
            out["dropped_frac"] = out["dropped"] / inc
        return out

    # ------------------------------------------------------------------ CalculateBuriedPhotogeneration
    def buried(self, side, flux):
        """Generation of a buried point source (``Shape.point_z`` > 0): a 3D Gaussian of radius ``point_diameter``/2
        centred inside the wafer, normalised to the photon flux ``flux`` (s⁻¹). Returns (photoGen per area in
        cm⁻² s⁻¹, G (nx, ny, nz) in cm⁻³ s⁻¹).  [VBA: Photogeneration.CalculateBuriedPhotogeneration]"""
        d = self.dev
        sh = d.illumination.front if side == "front" else d.illumination.rear
        nx, ny, nz = self.nx, self.ny, self.nz
        W, L, H = d.width, d.length, d.height
        r0 = 0.1 * sh.point_diameter / 2
        x0 = sh.point_x * W / 100
        y0 = (100 - sh.point_y) * L / 100
        z0 = (sh.point_z if side == "front" else 100 - sh.point_z) * H / 100
        eff_vol = PI ** 1.5 * r0 ** 3
        cell_vol = W * L * H / ((nx - 1) * (ny - 1) * (nz - 1))
        if eff_vol == 0:
            eff_vol = cell_vol
        vgen = np.zeros((nx, ny, nz))
        photo = 0.0
        if flux > 0:
            if x0 == 0 or x0 == W:
                flux = 2 * flux
            if y0 == 0 or y0 == L:
                flux = 2 * flux
            if z0 == 0 or z0 == H:
                flux = 2 * flux
            max_gen = flux / eff_vol
            x = np.arange(nx) / (nx - 1) * W
            y = (ny - 1 - np.arange(ny)) / (ny - 1) * L
            z = np.arange(nz) / (nz - 1) * H
            r = np.sqrt((x[:, None, None] - x0) ** 2 + (y[None, :, None] - y0) ** 2 + (z[None, None, :] - z0) ** 2)
            vgen = max_gen * np.exp(-(r / r0) ** 2)
            wz = np.ones(nz); wz[[0, -1]] = 0.5
            photo = float((self.wxy[:, :, None] * wz[None, None, :] * vgen).sum())
        photo = photo * cell_vol
        if photo > 0:
            vgen = vgen * flux / photo
        return flux / (W * L), vgen

    # ------------------------------------------------------------------ SolveGeneration
    def solve(self, front_suns=None, rear_suns=None, b_spectrum=None, b_mono=None, front_illum=None, rear_illum=None):
        """Spectrum and/or mono generation as SolveGeneration; defaults from the device's illumination."""
        d = self.dev
        il = d.illumination
        b_spectrum = il.b_spectrum if b_spectrum is None else b_spectrum
        b_mono = il.b_mono if b_mono is None else b_mono
        fs = (il.front_suns if b_spectrum else 0.0) if front_suns is None else front_suns
        rs = (il.rear_suns if b_spectrum else 0.0) if rear_suns is None else rear_suns
        fi = self.illumination("front") if front_illum is None else front_illum
        ri = self.illumination("rear") if rear_illum is None else rear_illum
        total = 0.0
        vgen = np.zeros((self.nx, self.ny, self.nz))
        sp = d.spectrum
        n_max = int(np.argmax(sp[:, 0]))       # first maximum, as the VBA ">" scan
        hc_q = Q * HC
        if b_spectrum:
            for n in range(0, n_max + 1):
                lam, power, alpha, filt = sp[n]
                f = 0.01 * filt
                fp = f * fs * power / 10000
                rp = rs * power / 10000
                if alpha * d.height * MAX_PASSES > SMALL_DELTA:
                    g, v = self.calculate(lam, alpha, fp, rp, fi, ri)
                    total += g; vgen = vgen + v
                if il.front.shape == "Point" and il.front.point_z > 0 and fp > 0:
                    r0 = 0.1 * il.front.point_diameter / 2
                    g, v = self.buried("front", fp * lam / hc_q * PI * r0 ** 2)
                    total += g; vgen = vgen + v
                if il.rear.shape == "Point" and il.rear.point_z > 0 and rp > 0:
                    r0 = 0.1 * il.rear.point_diameter / 2
                    g, v = self.buried("rear", rp * lam / hc_q * PI * r0 ** 2)
                    total += g; vgen = vgen + v
        if b_mono:
            lam = il.mono_lambda
            alpha = interpolate_columns(lam, sp[:, 0], sp[:, 2], log=True)
            f = 0.01 * interpolate_columns(lam, sp[:, 0], sp[:, 3])
            if alpha * d.height * MAX_PASSES > SMALL_DELTA:
                g, v = self.calculate(lam, alpha, f * il.front_power, il.rear_power, fi, ri)
                total += g; vgen = vgen + v
            if il.front.shape == "Point" and il.front.point_z > 0 and il.front_power > 0:
                r0 = 0.1 * il.front.point_diameter / 2
                g, v = self.buried("front", f * il.front_power * lam / hc_q * PI * r0 ** 2)
                total += g; vgen = vgen + v
            if il.rear.shape == "Point" and il.rear.point_z > 0 and il.rear_power > 0:
                r0 = 0.1 * il.rear.point_diameter / 2
                g, v = self.buried("rear", il.rear_power * lam / hc_q * PI * r0 ** 2)
                total += g; vgen = vgen + v
        return total, vgen

    def illumination(self, side):
        """Illumination-shape map (nx, ny) of ``side`` ("front" or "rear"), 1 for uniform light.
        [VBA: Calculations.CalculateIlluminationUniformity]"""
        from .device import illumination_uniformity
        return illumination_uniformity(self.dev.illumination, side, self.dev.width, self.dev.length, self.nx, self.ny)

    def probe(self, lam, power=0.001, side="front"):
        """Monochromatic probe as MacroSlowEQE: alpha (log-parabolic) and filter interpolated from the spectrum table.
        Returns (alpha, filter fraction, photoGen, vGen)."""
        sp = self.dev.spectrum
        alpha = interpolate_columns(lam, sp[:, 0], sp[:, 2], log=True)
        filt = 0.01 * interpolate_columns(lam, sp[:, 0], sp[:, 3])
        fp, rp = (power, 0.0) if side == "front" else (0.0, power)
        g, v = self.calculate(lam, alpha, fp, rp, self.illumination("front"), self.illumination("rear"))
        return alpha, filt, g, v

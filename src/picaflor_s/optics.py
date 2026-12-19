"""Coating optics and photogeneration inside the texture.
[VBA: WaveOptics.ARC; Photogeneration.SolveGeneration / CalculatePhotogeneration / OriginOnSurface]"""
from __future__ import annotations

import math

import numpy as np

from .constants import GROOVES, HC, PI, PLANAR, PYRAMIDS, Q
from .data import interpolate_columns
from .materials import exp_power, vba_round


class OpticsMixin:
    """Optics part of :class:`picaflor_s.PC3S` (its methods are listed under PC3S)."""

    # ------------------------------------------------------------ optics
    def _coating_layer(self, col, eph, lam):
        c = self.dev.coating
        d_nm = c[0, col]
        n = c[1, col] + c[2, col] * (eph - 2)
        if n < 1:
            n = 1.0
        eg = c[3, col]
        if eg <= 0:
            eg = eph
        lam_eg = HC / eg
        k = c[5, col] * (lam / lam_eg) ** 3
        if eph > eg:
            k = k + c[4, col] * (eph / eg - 1) ** 2
        return d_nm, complex(n, k)

    def arc(self, pol, angle, lam):
        """Reflected and transmitted power fractions (R, T) of the coating stack between the encapsulant and silicon,
        for polarisation ``pol`` (1 TE, 2 TM), incidence ``angle`` (rad) and wavelength ``lam`` (nm); T is the
        fraction entering the silicon.  [VBA: WaveOptics.ARC]"""
        d = self.dev
        eph = HC / lam
        beta = 2 * PI / lam
        n1 = complex(d.encapsulation_index, 0.0)
        d2, n2 = self._coating_layer(2, eph, lam)
        d3, n3 = self._coating_layer(1, eph, lam)
        d4, n4 = self._coating_layer(0, eph, lam)
        a_si = interpolate_columns(lam, d.spectrum[:, 0], d.spectrum[:, 2]) * 1e-7
        n_si = interpolate_columns(lam, d.spectrum[:, 0], d.spectrum[:, 3])
        n5 = complex(n_si, a_si * lam / (4 * PI))

        def cinv(c):
            mag = abs(c)
            ph = 0.0
            if mag > 0:
                ph = math.atan2(c.imag, c.real)
                mag = 1 / mag
                ph = -ph
            return complex(mag * math.cos(ph), mag * math.sin(ph))

        def cdiv(a, b):
            return a * cinv(b)

        def croot(c):
            mag = abs(c)
            ph = math.atan2(c.imag, c.real) if mag > 0 else 0.0
            mag = math.sqrt(mag)
            ph = ph / 2
            return complex(mag * math.cos(ph), mag * math.sin(ph))

        def cexp(c):
            e = float(exp_power(c.real))
            return complex(e * math.cos(c.imag), e * math.sin(c.imag))

        s1 = complex(math.sin(angle), 0.0)
        s2 = cdiv(n1 * s1, n2); s3 = cdiv(n2 * s2, n3); s4 = cdiv(n3 * s3, n4); s5 = cdiv(n4 * s4, n5)
        c1, c2, c3, c4, c5 = (croot(1 - s * s) for s in (s1, s2, s3, s4, s5))

        def refl(na, ca, nb, cb):
            if pol == 1:
                return cdiv(na * ca - nb * cb, na * ca + nb * cb)
            return cdiv(nb * ca - na * cb, nb * ca + na * cb)

        def trans(na, ca, nb, cb):
            if pol == 1:
                return cdiv(na * ca, na * ca + nb * cb) * 2
            return cdiv(na * ca, nb * ca + na * cb) * 2

        r12, r23, r34, r45 = refl(n1, c1, n2, c2), refl(n2, c2, n3, c3), refl(n3, c3, n4, c4), refl(n4, c4, n5, c5)
        t12, t23, t34, t45 = trans(n1, c1, n2, c2), trans(n2, c2, n3, c3), trans(n3, c3, n4, c4), trans(n4, c4, n5, c5)
        p2, p3, p4 = n2 * c2 * (beta * d2), n3 * c3 * (beta * d3), n4 * c4 * (beta * d4)
        j = 1j
        lr = lambda top, bot, ph: cdiv(top + bot * cexp(j * (ph * 2)), 1 + top * (bot * cexp(j * (ph * 2))))
        lt = lambda tt, tr, br, ph: cdiv(tt * cexp(j * ph), 1 + tr * (br * cexp(j * (ph * 2))))
        rr4 = r45
        rr3 = lr(r34, rr4, p4)
        rr2 = lr(r23, rr3, p3)
        rr1 = lr(r12, rr2, p2)
        reflected = abs(rr1) ** 2
        tt2 = lt(t12, r12, rr2, p2)
        tt3 = lt(t23, r23, rr3, p3)
        tt4 = lt(t34, r34, rr4, p4)
        t15 = ((tt2 * tt3) * tt4) * t45
        transmitted = (n5.real * c5.real) / (n1.real * c1.real) * abs(t15) ** 2
        return reflected, transmitted

    def _origin_on_surface(self, x0, y0, z0, theta, phi):
        """[VBA: Photogeneration.OriginOnSurface] vectorised over nodes; returns (ok, xs, ys, zs)."""
        W, L, H, td, ta = self.W, self.L, self.H, self.depth, self.angle
        while phi < 0:
            phi += 2 * PI
        while phi > 2 * PI:
            phi -= 2 * PI
        r3 = lambda v: np.round(v, 3)
        tt, tta = math.tan(theta), math.tan(ta)
        cp, sp, ct = math.cos(phi), math.sin(phi), math.cos(theta)
        f = np.zeros_like(x0, dtype=bool)
        xs = ys = zs = np.zeros_like(x0)
        if self.tex == PLANAR:
            xs, ys, zs = x0, y0, np.zeros_like(x0)
            ok = r3((z0 - zs) / H) * ct >= 0
            return ok, xs, ys, zs
        if self.tex == GROOVES:
            c = vba_round(phi / PI)
            if c == 0:
                xs = (x0 - z0 * tt * cp) / (1 + tta * tt * cp); zs = -xs * tta; ys = y0 - (z0 - zs) * tt * sp
                f = (r3(zs / td) >= 0) & (r3(zs / td) <= 1) & (r3(xs / W) <= 0) & (r3((z0 - zs) / H) * ct >= 0)
            elif c == 1:
                xs = (x0 - z0 * tt * cp) / (1 - tta * tt * cp); zs = xs * tta; ys = y0 - (z0 - zs) * tt * sp
                f = (r3(zs / td) >= 0) & (r3(zs / td) <= 1) & (r3(xs / W) >= 0) & (r3((z0 - zs) / H) * ct >= 0)
            return f, xs, ys, zs
        c = vba_round(phi / (PI / 2))
        if self.tex == PYRAMIDS:
            if c == 0:
                xs = (x0 - z0 * tt * cp) / (1 + tta * tt * cp); zs = -xs * tta; ys = y0 - (z0 - zs) * tt * sp
                f = ((r3(zs / td) >= 0) & (r3(zs / td) <= 1) & (r3(ys / L) >= r3(1 + xs / W))
                     & (r3(ys / L) <= r3(1 - xs / W)) & (r3((z0 - zs) / H) * ct >= 0))
            elif c == 1:
                ys = (y0 - (z0 - td) * tt * sp) / (1 + tta * tt * sp); zs = (L - ys) * tta; xs = x0 - (z0 - zs) * tt * cp
                f = ((r3(zs / td) >= 0) & (r3(zs / td) <= 1) & (r3(xs / W) >= r3(-1 + ys / L))
                     & (r3(xs / W) <= r3(1 - ys / L)) & (r3((z0 - zs) / H) * ct >= 0))
            elif c == 2:
                xs = (x0 - z0 * tt * cp) / (1 - tta * tt * cp); zs = xs * tta; ys = y0 - (z0 - zs) * tt * sp
                f = ((r3(zs / td) >= 0) & (r3(zs / td) <= 1) & (r3(ys / L) >= r3(1 - xs / W))
                     & (r3(ys / L) <= r3(1 + xs / W)) & (r3((z0 - zs) / H) * ct >= 0))
            elif c == 3:
                ys = (y0 - (z0 + td) * tt * sp) / (1 - tta * tt * sp); zs = (ys - L) * tta; xs = x0 - (z0 - zs) * tt * cp
                f = ((r3(zs / td) >= 0) & (r3(zs / td) <= 1) & (r3(xs / W) >= r3(1 - ys / L))
                     & (r3(xs / W) <= r3(-1 + ys / L)) & (r3((z0 - zs) / H) * ct >= 0))
            return f, xs, ys, zs
        r0 = lambda v: np.round(v)
        if c == 0:
            xs = (x0 - z0 * tt * cp) / (1 + tta * tt * cp); zs = -xs * tta; ys = y0 - (z0 - zs) * tt * sp
            f = ((r3(zs / td) >= 0) & (r0(zs / td) <= 1) & (r3(ys / L) > r3(-xs / W)) & (r3(ys / L) < r3(2 + xs / W))
                 & (r3((z0 - zs) / H) * ct >= 0))
        elif c == 1:
            ys = (y0 - z0 * tt * sp) / (1 + tta * tt * sp); zs = -ys * tta; xs = x0 - (z0 - zs) * tt * cp
            f = ((r3(zs / td) >= 0) & (r0(zs / td) <= 1) & ((r3(xs / W) > r3(-ys / L)) | (r3(xs / W) < r3(ys / L)))
                 & (r3((z0 - zs) / H) * ct >= 0))
        elif c == 2:
            xs = (x0 - z0 * tt * cp) / (1 - tta * tt * cp); zs = xs * tta; ys = y0 - (z0 - zs) * tt * sp
            f = ((r3(zs / td) >= 0) & (r3(zs / td) <= 1) & (r3(ys / L) > r3(xs / W)) & (r3(ys / L) < r3(2 - xs / W))
                 & (r3((z0 - zs) / H) * ct >= 0))
        elif c == 3:
            ys = (y0 - z0 * tt * sp) / (1 - tta * tt * sp); zs = ys * tta; xs = x0 - (z0 - zs) * tt * cp
            f = ((r3(zs / td) >= 0) & (r0(zs / td) <= 1) & ((r3(xs / W) > r3(ys / L)) | (r3(xs / W) < r3(-ys / L)))
                 & (r3((z0 - zs) / H) * ct >= 0))
        return f, xs, ys, zs

    def photogeneration(self, lam, power):
        """Optics of one wavelength ``lam`` (nm) at ``power`` (W/cm²): (reflected fraction, coating-absorbed
        fraction, generation array in cm⁻³ s⁻¹), with the second bounce for facet angles above 30°.
        [VBA: Photogeneration.CalculatePhotogeneration]"""
        d = self.dev
        a = self.A
        vgen = np.zeros((self.nx, self.ny, self.nz))
        a_si = interpolate_columns(lam, d.spectrum[:, 0], d.spectrum[:, 2])
        n_si = interpolate_columns(lam, d.spectrum[:, 0], d.spectrum[:, 3])
        if a_si == 0:
            return 0.0, 0.0, vgen
        a_tot = a_si + self._fca_alpha(lam)      # with dev.fca_model: absorbed with α + α_FCA, generating α of it
        flux0 = power * lam / (Q * HC)
        x0 = a[0] / (self.nx - 1) * self.W
        y0 = a[1] / (self.ny - 1) * self.L
        z0 = a[2] / (self.nz - 1) * self.H
        ta = self.angle
        phis = {GROOVES: (0.0, PI)}.get(self.tex, (0.0, PI / 2, PI, 3 * PI / 2))

        def generate(flux_si, theta, scale, zmin):
            g = np.zeros(len(a[0]))
            if a_si * self.H > 0.000001:
                if self.tex == PLANAR:
                    g = g + flux_si * self.cos * a_si * exp_power(-a_tot * (a[2] * self.dz))
                else:
                    for phi in phis:
                        ok, xs, ys, zs = self._origin_on_surface(x0, y0, z0, theta, phi)
                        if zmin is not None:
                            ok = ok & (zs > zmin)
                        dist = np.sqrt((x0 - xs) ** 2 + (y0 - ys) ** 2 + (z0 - zs) ** 2)
                        g = g + np.where(ok, flux_si * scale * a_si * exp_power(-a_tot * dist), 0.0)
            v = np.zeros((self.nx, self.ny, self.nz))
            v[a] = g
            pg = self.volume_average(v) * self.H
            if pg > flux_si:
                v = v * (flux_si / pg)
            return v

        inc = ta
        fte = ftm = 0.5 * power * lam / (Q * HC)
        rte, tte = self.arc(1, inc, lam)
        rtm, ttm = self.arc(2, inc, lam)
        reflected = fte * rte + ftm * rtm
        absorbed = fte * (1 - rte - tte) + ftm * (1 - rtm - ttm)
        si_flux = fte * tte + ftm * ttm
        t_ang = math.asin(d.encapsulation_index / n_si * math.sin(inc))
        v1 = generate(si_flux, ta - t_ang, self.cos, None)
        v2 = np.zeros_like(v1)
        if ta > PI / 6:
            fte = 0.5 * power * rte * lam / (Q * HC)
            ftm = 0.5 * power * rtm * lam / (Q * HC)
            inc = PI - 3 * ta
            t_ang = math.asin(d.encapsulation_index / n_si * math.sin(inc))
            rte, tte = self.arc(1, inc, lam)
            rtm, ttm = self.arc(2, inc, lam)
            absorbed = absorbed + fte * (1 - rte - tte) + ftm * (1 - rtm - ttm)
            reflected = fte * rte + ftm * rtm
            si_flux = fte * tte + ftm * ttm
            zmin = 0.0
            if ta > PI / 4:
                zmin = 2 * self.depth / (1 - math.tan(ta) * math.tan(2 * ta))
            v2 = generate(si_flux, ta - t_ang, math.cos(inc), zmin)
        return reflected / flux0, absorbed / flux0, v1 + v2

    def solve_generation(self):
        """Set the generation for the device's illumination settings (spectrum and/or monochromatic beam); returns
        the total generation per projected area, cm⁻² s⁻¹.  [VBA: Photogeneration.SolveGeneration]"""
        d = self.dev
        b_spec = d.spectrum_select in ("Spectrum", "Both")
        b_mono = d.spectrum_select in ("Mono", "Both")
        g = np.zeros((self.nx, self.ny, self.nz))
        sp = d.spectrum
        n_max = int(np.argmax(sp[:, 0]))
        if b_spec:
            for n in range(n_max + 1):
                g = g + self.photogeneration(sp[n, 0], d.front_suns * sp[n, 1] / 10000)[2]
        if b_mono:
            g = g + self.photogeneration(d.mono_lambda, d.front_power)[2]
        self.generation = g
        self.total_generation = self.volume_average(g) * self.H
        return self.total_generation

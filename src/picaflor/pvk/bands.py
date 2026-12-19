"""Band diagrams and the standard figure of the one-dimensional perovskite cell (picaflor.pvk).

A band diagram of the stack solver is :meth:`picaflor.pvk.stack.PVKStack.band_diagram`. For the reduced model it is
drawn from a state of :class:`picaflor.pvk.PVKSimulation` (resolved boundary layers): the potential is
the bulk line plus the profiles of the four boundary layers, the transport layers are in quasi-equilibrium with their
contacts (flat majority quasi-Fermi level), and the vacancies follow the potential of the perovskite's layers,
P = N0 exp(-(phi - phi_bulk) / V_T). Energies are in eV relative to the Fermi level of the ETL contact, so the Fermi
level of the HTL contact lies at -V. Positions are in cm, 0 at the ETL/perovskite interface.

The standard figure shows the band diagram and the densities of electrons, holes and vacancies at equilibrium (dark,
0 V) and at the stabilised maximum power point, the same densities close to the two interfaces (where the vacancies
accumulate or deplete within a few Debye lengths), and the J-V curve."""
from dataclasses import dataclass, field

import numpy as np

from .device import SelectiveContact
from .layers import layer_profile
from .simulate import iv_figures


@dataclass
class BandDiagram:
    x: np.ndarray            # cm, 0 at the ETL/perovskite interface
    layer: np.ndarray        # 0 ETL, 1 perovskite, 2 HTL
    potential: np.ndarray    # V, relative to the ETL contact
    Ec: np.ndarray           # eV relative to the Fermi level of the ETL contact (nan where the model has no band)
    Ev: np.ndarray
    Efn: np.ndarray          # electron quasi-Fermi level, eV (nan where the model has no electrons)
    Efp: np.ndarray
    n: np.ndarray            # cm-3 (nan where the model has no electrons)
    p: np.ndarray
    vacancies: np.ndarray    # cm-3 (nan outside the perovskite)
    V: float
    Q: float
    drops: np.ndarray = field(default=None)
    illumination: float = 1.0
    ions2: np.ndarray = field(default=None)     # a second ionic species: cm-3 (nan outside the perovskite); None: one species


def _side_grid(thickness, debye, n=160):
    """Distances from an interface into a transport layer, fine near the interface."""
    d0 = min(debye, thickness) * 1e-3
    return np.concatenate(([0.0], np.geomspace(d0, thickness, n)))


def band_diagram(sim, point):
    """The band diagram of ``point`` (a :class:`PVKPoint` of ``sim`` that kept its profiles)."""
    if sim.layers != "resolved":
        raise ValueError("picaflor.pvk: band diagrams need PVKSimulation(layers='resolved')")
    if point.z is None:
        raise ValueError("picaflor.pvk: the point has no profiles (keep_profiles=False)")
    dev = sim.dev
    a, vt, b = dev.absorber, dev.Vt, dev.absorber.thickness
    V1, V2, V3, V4 = point.drops
    E = point.field
    z = point.z
    ld = dev.debye_length
    phi0 = vt * (layer_profile(z / ld, V2 / vt) + layer_profile((b - z) / ld, -V3 / vt))
    psi_pvk = -V1 - V2 + phi0 - E * z                      # relative to the ETL contact (or the ETL side of the interface)
    etl_tl = not isinstance(dev.etl, SelectiveContact)
    htl_tl = not isinstance(dev.htl, SelectiveContact)
    ef0 = (dev.etl.band_edge + vt * np.log(dev.etl.doping / dev.etl.dos)) if etl_tl else dev.etl.fermi_level
    nan = np.nan

    xs, lay, psi, ec, ev, efn, efp, nn, pp, vac = ([] for _ in range(10))
    if etl_tl:
        t = dev.etl
        dist = _side_grid(t.thickness, np.sqrt(t.eps_r / a.eps_r * a.vacancy_density / t.doping) * ld)[::-1]
        g = layer_profile(dist / (np.sqrt(t.eps_r / a.eps_r * a.vacancy_density / t.doping) * ld), V1 / vt)
        ps = -vt * g
        xs.append(-dist); lay.append(np.zeros(len(dist), int)); psi.append(ps)
        ec.append(t.band_edge - ps - ef0)
        ev.append(np.full(len(dist), nan) if t.other_band_edge is None else t.other_band_edge - ps - ef0)
        efn.append(np.zeros(len(dist))); efp.append(np.full(len(dist), nan))
        nn.append(t.doping * np.exp(-g)); pp.append(np.full(len(dist), nan)); vac.append(np.full(len(dist), nan))
    Ec = a.Ec - psi_pvk - ef0
    Ev = a.Ev - psi_pvk - ef0
    xs.append(z); lay.append(np.ones(len(z), int)); psi.append(psi_pvk); ec.append(Ec); ev.append(Ev)
    efn.append(Ec + vt * np.log(point.n / a.Nc)); efp.append(Ev - vt * np.log(point.p / a.Nv))
    nn.append(point.n); pp.append(point.p); vac.append(a.vacancy_density * np.exp(-phi0 / vt))
    if htl_tl:
        t = dev.htl
        lh = np.sqrt(t.eps_r / a.eps_r * a.vacancy_density / t.doping) * ld
        dist = _side_grid(t.thickness, lh)
        g = layer_profile(dist / lh, V4 / vt)
        psi_h = -(dev.Vbi - point.V)
        ps = psi_h + vt * g
        xs.append(b + dist); lay.append(np.full(len(dist), 2)); psi.append(ps)
        ev.append(t.band_edge - ps - ef0)
        ec.append(np.full(len(dist), nan) if t.other_band_edge is None else t.other_band_edge - ps - ef0)
        efp.append(np.full(len(dist), -point.V)); efn.append(np.full(len(dist), nan))
        pp.append(t.doping * np.exp(-g)); nn.append(np.full(len(dist), nan)); vac.append(np.full(len(dist), nan))
    c = np.concatenate
    return BandDiagram(x=c(xs), layer=c(lay), potential=c(psi), Ec=c(ec), Ev=c(ev), Efn=c(efn), Efp=c(efp), n=c(nn),
                       p=c(pp), vacancies=c(vac), V=point.V, Q=point.Q, drops=np.asarray(point.drops, float),
                       illumination=float(sim.illumination))


@dataclass
class StandardResult:
    equilibrium: BandDiagram
    mpp: BandDiagram
    stabilised: object                 # PVKSweep
    reverse: object = None             # PVKSweep of the scans, when a rate was given
    forward: object = None
    figures: dict = field(default_factory=dict)
    rate: float = None
    scan_from: str = "high"


def standard_analysis(sim, rate=None, step=0.02, points=241, scan_from="high", v_max=None):
    """Equilibrium, the stabilised J-V curve, its maximum power point and, with ``rate`` (V/s), two scans of ``points``
    voltages each. ``scan_from="high"``: the cell is stabilised just above the open-circuit voltage (or at ``v_max``),
    scanned down to 0 V and back up. ``scan_from="equilibrium"``: from the ionic state of 0 V, up to ``v_max`` (default
    just above the open-circuit voltage) and back down. The stabilised open-circuit voltage is found as a root (a
    curve of 20 mV steps read by straight lines gives it about 1 mV low).

    ``sim`` may be a :class:`picaflor.pvk.PVKStack` (the default solver): then this is
    :meth:`picaflor.pvk.stack.PVKStack.standard_result` (the scans run from the state of rest at 0 V in the dark by the
    adaptive second-order march; ``scan_from`` and ``points`` do not apply)."""
    from .stack import PVKStack
    if isinstance(sim, PVKStack):
        return sim.standard_result(step=step, v_max=v_max, rate=rate)
    eq_pt = sim.equilibrium()
    eq = band_diagram(sim, eq_pt)
    eq.illumination = 0.0
    sim._guess = None
    pts, v = [], 0.0
    jsc = None
    while v <= sim.dev.absorber.Ec - sim.dev.absorber.Ev:      # the open-circuit voltage can exceed V_bi
        try:
            q = sim.stabilised(v)
        except Exception:
            break
        pts.append(q)
        jsc = q.J if jsc is None else jsc
        if q.J < -0.3 * abs(jsc) - 1e-12:
            break
        v += step
    sweep = sim._sweep(pts)
    figs = iv_figures(sweep.V, sweep.J)
    k = np.nonzero(np.diff(np.sign(sweep.J)) != 0)[0]
    if len(k):
        from scipy.optimize import brentq
        sim._guess = None
        figs["Voc"] = float(brentq(lambda u: sim.stabilised(u).J, sweep.V[k[0]], sweep.V[k[0] + 1], xtol=1e-8))
    out = StandardResult(equilibrium=eq, mpp=None, stabilised=sweep, figures=dict(figs), rate=rate)
    if np.isfinite(figs["Voc"]) and figs["Jsc"] > 0:
        m = sim.maximum_power(0.0, figs["Voc"])
        out.mpp = band_diagram(sim, m)
        out.figures.update(Vmpp=m.V, Jmpp=m.J, Pmax=m.V * m.J, FF=m.V * m.J / (figs["Jsc"] * figs["Voc"]),
                           delta_mpp=m.delta, interface_ratio_mpp=m.interface_ratio)
    if rate:
        vh = v_max
        if vh is None and np.isfinite(figs["Voc"]):
            vh = np.ceil((figs["Voc"] + 0.03) / 0.05) * 0.05
        if vh is not None:
            sim._guess = None
            try:
                if scan_from == "equilibrium":
                    out.forward = sim.scan(0.0, vh, rate, points=points, prebias=0.0)
                    out.reverse = sim.scan(vh, 0.0, rate, points=points, Q0=out.forward.Q[-1])
                else:
                    out.reverse, out.forward = sim.hysteresis(vh, 0.0, rate, points=points)
                out.figures.update(reverse=out.reverse.figures(), forward=out.forward.figures())
            except Exception as e:                       # a scan that leaves the range of the model: no scans
                out.reverse = out.forward = None
                out.figures["scan_error"] = str(e)
            out.scan_from = scan_from
    return out


_STYLE = {"font.family": ["Arial", "Liberation Sans", "DejaVu Sans"], "font.size": 12, "axes.labelsize": 13,
          "axes.titlesize": 13, "legend.fontsize": 11, "axes.linewidth": 1.0, "axes.edgecolor": "black",
          "xtick.direction": "in", "ytick.direction": "in", "xtick.top": True, "ytick.right": True,
          "legend.frameon": False, "mathtext.default": "regular"}


def _pick(o, n=70):
    """Indices of an overlay's nodes to draw: about n spread over the stack, and every node near an interface."""
    x = np.asarray(o["x"])
    k = set(np.linspace(0, len(x) - 1, n).astype(int))
    for i in np.nonzero(np.diff(o["layer"]) != 0)[0]:
        k.update(range(max(i - 12, 0), min(i + 14, len(x))))
    return np.array(sorted(k))


def _draw_bands(ax, d, title, overlay=None):
    x = d.x * 1e7
    h = [ax.plot(x, d.Ec, color="black", lw=1.6)[0]]
    ax.plot(x, d.Ev, color="black", lw=1.6)
    h.append(ax.plot(x, d.Efn, color="tab:blue", lw=1.6, ls="--")[0])
    h.append(ax.plot(x, d.Efp, color="tab:red", lw=1.6, ls=(0, (1.5, 1.5)))[0])
    lo, hi = np.nanmin(d.Ev), np.nanmax(d.Ec)
    if overlay is not None:
        k = _pick(overlay)
        for key, col in (("Ec", "black"), ("Ev", "black"), ("Efn", "tab:blue"), ("Efp", "tab:red")):
            ax.plot(1e7 * overlay["x"][k], np.asarray(overlay[key])[k], ".", color=col, ms=4.5)
        lo, hi = min(lo, np.nanmin(overlay["Ev"])), max(hi, np.nanmax(overlay["Ec"]))
    ax.set_ylim(lo - 0.08 * (hi - lo), hi + 0.24 * (hi - lo))
    ax.set_ylabel("Energy (eV)")
    ax.set_title(title)
    ax.legend(h, ["$E_c$, $E_v$", "$E_{Fn}$", "$E_{Fp}$"], loc="upper center", ncol=3, handlelength=1.8,
              columnspacing=1.2)


def _draw_densities(ax, d, n0, legend=True, lw=1.6, vacancies=True, overlay=None, dense=False):
    x = d.x * 1e7
    ax.semilogy(x, d.n, color="tab:blue", lw=lw, label="electrons")
    ax.semilogy(x, d.p, color="tab:red", lw=lw, label="holes")
    if vacancies:
        ax.semilogy(x, d.vacancies, color="tab:green", lw=lw, label="vacancies")
        ax.axhline(n0, color="tab:green", lw=0.8, ls=":")
    if overlay is not None:
        k = np.arange(len(overlay["x"])) if dense else _pick(overlay)
        for key, col in (("n", "tab:blue"), ("p", "tab:red")) + ((("vacancies", "tab:green"),) if vacancies else ()):
            ax.semilogy(1e7 * overlay["x"][k], np.asarray(overlay[key])[k], ".", color=col, ms=4.5)
    if legend:
        ax.legend(loc="center", bbox_to_anchor=(0.5, 0.66), handlelength=1.8)


def _shade(ax, d, names=True, y=0.03):
    x = d.x * 1e7
    for k, name in ((0, "ETL"), (2, "HTL")):
        m = d.layer == k
        if m.any():
            ax.axvspan(x[m].min(), x[m].max(), color="0.9", lw=0, zorder=0)
            if names:
                ax.text(0.5 * (x[m].min() + x[m].max()), y, name, transform=ax.get_xaxis_transform(), ha="center",
                        va="bottom", fontsize=11)


def _zoom_windows(sim):
    """Position windows (nm) around the two interfaces: twelve Debye lengths of each side's layer."""
    dev = sim.dev
    a, ld, b = dev.absorber, dev.debye_length, dev.absorber.thickness

    def side(layer):
        if isinstance(layer, SelectiveContact):
            return 0.0
        return min(12.0 * np.sqrt(layer.eps_r / a.eps_r * a.vacancy_density / max(abs(layer.doping), 1.0)) * ld, layer.thickness)
    w = min(12.0 * ld, 0.3 * b)
    return (-1e7 * side(dev.etl), 1e7 * w), (1e7 * (b - w), 1e7 * (b + side(dev.htl)))


def standard_figure(sim, rate=None, title=None, result=None, overlay=None, **analysis):
    """The standard figure: band diagram and densities (electrons, holes, vacancies) at equilibrium and at the
    stabilised maximum power point, the densities close to the two interfaces, and the J-V curve (stabilised; with
    ``rate`` also two scans) with, on a logarithmic right-hand axis, ``|J - J_sc|`` of every trace (each with its own
    J_sc). Returns (figure, :class:`StandardResult`). Needs matplotlib.

    ``overlay``: results of another solver drawn as dots and open circles over the module's lines: a dictionary with
    ``label``, ``equilibrium`` and ``mpp`` (each a dictionary of x [cm], layer, Ec, Ev, Efn, Efp [eV], n, p, vacancies
    [cm-3]), ``curves`` (a dictionary of "stabilised", "reverse", "forward" to (V, J [A/cm2])) and ``figures`` (the same
    keys to dictionaries of Jsc, Voc, FF, Pmax). Further keywords go to :func:`standard_analysis`."""
    try:
        import matplotlib.pyplot as plt
        from matplotlib import rc_context
    except ImportError as e:                                          # pragma: no cover
        raise ImportError("picaflor.pvk.standard_figure needs matplotlib (pip install matplotlib)") from e
    res = standard_analysis(sim, rate=rate, **analysis) if result is None else result
    n0 = sim.dev.absorber.vacancy_density
    wl, wr = _zoom_windows(sim)
    ov = overlay or {}
    with rc_context(_STYLE):
        fig = plt.figure(figsize=(16.0, 10.6))
        gs = fig.add_gridspec(3, 3, width_ratios=[1.0, 1.0, 1.05], height_ratios=[1.15, 1.0, 0.9], hspace=0.3,
                              wspace=0.3, left=0.055, right=0.955, top=0.93, bottom=0.065)
        cols = [(res.equilibrium, "Equilibrium (dark, 0 V)", ov.get("equilibrium"))]
        if res.mpp is not None:
            cols.append((res.mpp, f"Maximum power point ({res.mpp.V:.3f} V, ions at rest)", ov.get("mpp")))
        for k, (d, name, o) in enumerate(cols):
            x = d.x * 1e7
            a1 = fig.add_subplot(gs[0, k])
            a2 = fig.add_subplot(gs[1, k], sharex=a1)
            _draw_bands(a1, d, name, o)
            _draw_densities(a2, d, n0, overlay=o)
            _shade(a1, d, names=False)
            _shade(a2, d)
            a1.set_xlim(x.min(), x.max())
            a2.set_ylabel("Density (cm$^{-3}$)")
            a2.set_xlabel("Position (nm)")
            sub = gs[2, k].subgridspec(1, 2, wspace=0.09)
            z1 = fig.add_subplot(sub[0, 0])
            z2 = fig.add_subplot(sub[0, 1], sharey=z1)
            m = ((x >= wl[0]) & (x <= wl[1])) | ((x >= wr[0]) & (x <= wr[1]))
            vals = np.concatenate([v[m][np.isfinite(v[m])] for v in (d.n, d.p)])
            rel = d.vacancies / n0
            top = np.nanmax(rel[m])
            if o is not None:
                xo = 1e7 * o["x"]
                mo = ((xo >= wl[0]) & (xo <= wl[1])) | ((xo >= wr[0]) & (xo <= wr[1]))
                relo = np.asarray(o["vacancies"]) / n0
                if np.isfinite(relo[mo]).any():
                    top = max(top, np.nanmax(relo[mo]))
            top = 1.15 * max(top, 1.0)
            for z, win, nm in ((z1, wl, "ETL interface"), (z2, wr, "HTL interface")):
                _draw_densities(z, d, n0, legend=False, vacancies=False, overlay=o, dense=True)
                _shade(z, d, names=False)
                z.set_xlim(*win)
                z.set_title(nm, fontsize=12)
                z.set_xlabel("Position (nm)")
                tw = z.twinx()                      # the vacancies on a linear axis, in units of their mean density
                tw.plot(x, rel, color="tab:green", lw=1.6)
                if o is not None:
                    tw.plot(xo, relo, ".", color="tab:green", ms=4.5)
                tw.axhline(1.0, color="tab:green", lw=0.8, ls=":")
                tw.set_ylim(0.0, top)
                tw.tick_params(axis="y", colors="tab:green", labelright=z is z2)
                if z is z2:
                    tw.set_ylabel("Vacancies / $N_0$", color="tab:green")
            z1.set_ylim(0.3 * vals.min(), 3.0 * vals.max())
            z1.set_ylabel("Electrons, holes (cm$^{-3}$)")
            z1.tick_params(right=False)
            z2.tick_params(labelleft=False, right=False)
        # ---- J-V: linear on the left axis; |J - J_sc| of every trace, with its own J_sc, on a logarithmic right axis
        ax = fig.add_subplot(gs[0:2, 2])
        axr = ax.twinx()
        f = res.figures
        s = res.stabilised
        first = "forward" if getattr(res, "scan_from", "high") == "equilibrium" else "reverse"
        traces = [("stabilised", s, "black", "-", "stabilised (ions at rest)")]
        if res.reverse is not None:
            both = {"reverse": (res.reverse, "tab:orange", "--"), "forward": (res.forward, "tab:purple", "-.")}
            for name in (first, "reverse" if first == "forward" else "forward"):
                c, col, ls = both[name]
                traces.append((name, c, col, ls, f"{name} scan, {res.rate:g} V/s"))
        lows, top = [], 1e-9
        for name, c, col, ls, label in traces:
            V, J = np.asarray(c.V), np.asarray(c.J)
            ax.plot(V, 1e3 * J, color=col, lw=1.8 if name == "stabilised" else 1.6, ls=ls, label=label)
            top = max(top, 1e3 * np.max(J))
            j0 = (f if name == "stabilised" else f.get(name, {})).get("Jsc", np.nan)
            if np.isfinite(j0):
                dj = 1e3 * np.abs(J - j0)
                ok = (dj > 0) & (V > 0)
                axr.semilogy(V[ok], dj[ok], color=col, lw=0.9, ls=ls)
                lows.append(dj[ok & (V > 0.25 * V.max())].min() if (ok & (V > 0.25 * V.max())).any() else np.nan)
        for name, (V, J) in ov.get("curves", {}).items():
            col = {"stabilised": "black", "reverse": "tab:orange", "forward": "tab:purple"}[name]
            V, J = np.asarray(V), np.asarray(J)
            n = max(len(V) // 40, 1)
            ax.plot(V[::n], 1e3 * J[::n], "o", color=col, ms=4.5, mfc="none",
                    label=f"{ov.get('label', 'overlay')}, {name}")
            j0 = ov.get("figures", {}).get(name, {}).get("Jsc", np.nan)
            if np.isfinite(j0):
                dj = 1e3 * np.abs(J - j0)
                ok = (dj > 0) & (V > 0)
                axr.semilogy(V[ok][::n], dj[ok][::n], ".", color=col, ms=4)
            top = max(top, 1e3 * np.max(J))
        if "Vmpp" in f:
            ax.plot([f["Vmpp"]], [1e3 * f["Jmpp"]], "o", color="black", ms=8, mfc="white", zorder=5,
                    label="maximum power point")
        ax.plot([], [], color="0.4", lw=0.9, label="thin lines: $|J - J_{sc}|$, right axis")
        ax.axhline(0.0, color="black", lw=0.6)
        ax.set_ylim(-0.12 * top, 1.12 * top)
        vmax = max(np.max(c.V) for _, c, *_ in traces)
        ax.set_xlim(0.0, vmax)
        ax.set_xlabel("Voltage (V)")
        ax.set_ylabel("Current density (mA cm$^{-2}$)")
        ax.set_title("J-V curve")
        ax.legend(loc="lower left", fontsize=10, frameon=True, framealpha=0.9, facecolor="white", edgecolor="none")
        lows = [v for v in lows if np.isfinite(v) and v > 0]
        lo = 10.0 ** np.floor(np.log10(min(lows))) if lows else 1e-6
        axr.set_ylim(max(lo, 1e-7 * top), 10.0 ** np.ceil(np.log10(3.0 * top)))
        axr.set_ylabel("$|J - J_{sc}|$ (mA cm$^{-2}$)")
        ax.set_zorder(axr.get_zorder() + 1)
        ax.patch.set_visible(False)
        ax.tick_params(right=False)
        # ---- figures of merit
        at = fig.add_subplot(gs[2, 2])
        at.axis("off")
        v = sim.dev.validity()
        names = ["stabilised"] + ([first, "reverse" if first == "forward" else "forward"] if res.reverse is not None else [])
        rows = [("$J_{sc}$ (mA cm$^{-2}$)", "Jsc", 1e3, "%.2f"), ("$V_{oc}$ (V)", "Voc", 1.0, "%.3f"),
                ("Fill factor (%)", "FF", 100.0, "%.1f"), ("$P_{max}$ (mW cm$^{-2}$)", "Pmax", 1e3, "%.2f")]
        dy = 0.092 if overlay else 0.115

        def block(y, head, figs):
            at.text(0.0, y, head, transform=at.transAxes, ha="left", va="top", fontsize=11, style="italic")
            for j, nm in enumerate(names):
                at.text(0.52 + 0.2 * j, y, nm, transform=at.transAxes, ha="center", va="top", fontsize=11)
            y -= dy
            for label, key, scale, fmt in rows:
                at.text(0.0, y, label, transform=at.transAxes, ha="left", va="top")
                for j, nm in enumerate(names):
                    d = figs if nm == "stabilised" and "stabilised" not in figs else figs.get(nm, {})
                    val = d.get(key, np.nan)
                    at.text(0.52 + 0.2 * j, y, fmt % (scale * val) if np.isfinite(val) else "-", transform=at.transAxes,
                            ha="center", va="top")
                y -= dy
            return y
        y = block(1.02, "picaflor.pvk" if overlay else "", f)
        if overlay and "figures" in ov:
            y = block(y - 0.02, ov.get("label", "overlay"), ov["figures"])
        y -= 0.03
        note = [f"Debye length / thickness: {v['lambda']:.2g}"]
        if "delta_mpp" in f:
            note[0] += f";  carriers / vacancies at the maximum power point: bulk {f['delta_mpp']:.1e}, interfaces {f['interface_ratio_mpp']:.1e}"
        for line in note:
            at.text(0.0, y, line, transform=at.transAxes, ha="left", va="top", fontsize=9.5, wrap=True)
            y -= 0.085
        if title:
            fig.suptitle(title, x=0.055, y=0.985, ha="left", fontsize=14)
    return fig, res

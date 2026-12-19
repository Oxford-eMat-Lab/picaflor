"""Physics options beyond PC3D v1.7.

`Physics()` (mode "pc3d_v1.7") is PC3D v1.7 exactly: every extension is an explicit, opt-in switch, and with
all switches off the extensions code reproduces v0.2.0 bit for bit.

The options travel with the device: `PC3DDevice.physics`. They are saved in the PC3D device file as
`picaflor.Physics.<name>=<value>` lines, which PC3D itself ignores (LoadFileContents skips unknown keys); a device with
default physics writes a file identical to v0.2.0's.

A switch is "off" at its default value.
"""
from __future__ import annotations

from dataclasses import dataclass, fields, replace

PC3D_MODE = "pc3d_v1.7"
KEY_PREFIX = "picaflor.Physics."


#: the allowed values of every option of Physics that takes a name (read by Physics.check and by the examples)
CHOICES = {"radiative": ("off", "altermatt2005", "blow_constant"), "b_low": ("trupke2003_300K", "trupke2003_fit", "nguyen2014"),
           "intrinsic": ("pc3d", "niewelt2022", "black2026", "sentaurus", "richter2012", "kerr2002",
                         "altermatt1997"),
           "mobility": ("pc3d", "klaassen1992", "pc3d_variable_path", "klaassen1992_arsenic", "lattice",
                        "masetti1983", "arora1982", "reggiani2002", "dorkel1981", "mnatsakanov2004"),
           "bgn": ("none", "schenk1998", "bennett_wilson", "slotboom", "old_slotboom", "del_alamo",
                   "jain_roulston"),
           "ni_model": ("input", "couderc2014", "dos", "sproul1991", "misiakos1993", "sproul1993", "trupke2003"),
           "eg_model": ("passler2002", "sentaurus", "green1990"),
           "dos_model": ("none", "sentaurus_formula1", "sentaurus_formula2", "green1990"),
           "ionisation": ("complete", "fixed_level", "altermatt2006"), "dopant": ("", "B", "Al", "In", "P", "As", "Sb"),
           "srh_tau_law": ("none", "power", "exp", "multiphonon"), "skin_tlaw": ("none", "nieff"),
           "optics_tlaw": ("none", "eg_shift", "green2022"),
           "photon_recycling": ("none", "niewelt2022_planar", "niewelt2022_diffuse", "fell2021_planar",
                                "fell2021_diffuse"),
           "statistics": ("boltzmann", "fermi_dirac"),
           "fca_model": ("none", "baker_finch2014", "sturm_reaves1992"), "fca_t_law": ("linear", "none")}


@dataclass(frozen=True)
class Physics:
    #: "pc3d_v1.7": the faithful PC3D model. Any other value is rejected.
    mode: str = PC3D_MODE

    # ---- Gate 13: radiative recombination and modern Si models (picaflor.simodels)
    radiative: str = "off"                 #: "off" | "altermatt2005" (B_low·B_rel·(np − n_i,eff²)) |
                                           #: "blow_constant" (B_low·(np − n_i,eff²), B_rel = 1: Quokka3 3.1.2 free)
    b_low: str = "trupke2003_300K"         #: "trupke2003_300K" (4.73e-15) | "trupke2003_fit" (77 to 300 K) |
                                           #: "nguyen2014" (90 to 363 K)
    b_scale: float = 1.0                   #: multiplies B (test reductions)
    intrinsic: str = "pc3d"                #: "pc3d" (single Ca) | "niewelt2022" | "black2026" | ... (check())
    niewelt_params: tuple = ()             #: overrides as (("ceeh", 3.41e-31), ...) (test reductions)
    mobility: str = "pc3d"                 #: "pc3d" | "klaassen1992" | "klaassen1992_arsenic" | "lattice" |
                                           #: "masetti1983" | "arora1982" | "reggiani2002" | "dorkel1981" |
                                           #: "mnatsakanov2004" |
                                           #: "pc3d_variable_path" (test); the list is physics.CHOICES["mobility"]
    bgn: str = "none"                      #: "none" | "schenk1998" | "bennett_wilson" | "slotboom" | "old_slotboom" |
                                           #: "del_alamo" | "jain_roulston" (the last five: doping-only fits)
    bgn_scale: float = 1.0                 #: multiplies ΔE_g (test reductions)
    ni_model: str = "input"                #: "input" | "couderc2014" | "dos" | "sproul1991" | "misiakos1993" |
                                           #: "sproul1993" | "trupke2003" (published fits of n_i(T))
    # ---- Gate 11 follow-up (5 Oct 2026): Quokka3's skin convention
    skin_nieff: float = 0.0                #: > 0: skin J0/J02/Gsh laws use n·p / skin_nieff² (Quokka3
                                           #: Solver.Electrical.SkinJ0nieff 'user-const'); 0: local n_i,eff
    # ---- Gate 14: injection-dependent skin J0 and surface SRH (picaflor.skins); off when empty
    skin_j0_front: tuple = ()              #: ((x, F), ...): the J01 of the selected front nodes is multiplied by F(x)
    skin_j0_rear: tuple = ()               #: same for the rear
    skin_j0_x: str = "dn"                  #: "dn": x = Δn at the skin (cm^-3), F linear in ln Δn | "v": x = local
                                           #: splitting (V), F linear in V; F constant beyond the table's ends
    skin_j0_apply: str = "passivated"      #: "passivated": nodes without a contact | "all": every node
    skin_srh_front: tuple = ()             #: (S_n0, S_p0) cm/s: mid-gap surface SRH added on the selected front nodes
    skin_srh_rear: tuple = ()              #: same for the rear
    # ---- Phase F, Gate F11: fixed charge in the surface SRH (picaflor.skins); off when 0
    skin_charge_front: float = 0.0         #: Q_f cm^-2 (signed, units of q) over the front skin_srh nodes: S-model at
                                           #: the surface of the quasi-equilibrium space-charge region
    skin_charge_rear: float = 0.0          #: same for the rear
    skin_charge_eps_r: float = 11.9        #: relative permittivity of silicon in Gauss's law
    # ---- Gate 16: MIS contacts and vertical resistance under contacts (picaflor.contacts); off when empty / 0
    mis_front: tuple = ()                  #: (phi_B eV, P_t, A* A/cm2K2, rho_par ohm cm2 (0 = none)) at front contacts
    mis_rear: tuple = ()                   #: same for the rear
    contact_rv_front: float = 0.0          #: ohm cm2, vertical bulk-skin resistance in series under front contacts
    contact_rv_rear: float = 0.0           #: same for the rear
    # ---- Phase F, Gate F1: bulk SRH through defect levels, boron-oxygen, lifetime curves (picaflor.srh)
    srh_defects: tuple = ()                #: ((name, N_t cm⁻³), ...): metal impurities of picaflor.tmodels.DEFECTS ("Ti",
                                           #: "Mo", "Fe_i", "FeB", "Ni_p", "Ni_n"; Rein 2005), each with the temperature
                                           #: law of its capture cross-sections; needs dos_model
    srh_levels: tuple = ()                 #: ((E_t - E_i eV, tau_n0 s, tau_p0 s), ...): levels added to the bulk
    srh_device: bool = True                #: keep the device's own mid-gap SRH (tau_n, tau_p of the device)
    bo_defect: tuple = ()                  #: (O_i cm^-3, m, deactivated fraction): Altermatt 2011 Eq. (9), p-type only
    bulk_tau_table: tuple = ()             #: ((dn cm^-3, tau s), ...): R = dn/tau(dn); ln tau linear in ln dn between the first and last row, tau constant (first and last value) outside
    bulk_tau_kind: str = "total"           #: "total": the table is the whole bulk recombination | "extrinsic": added
    # ---- Phase F, Gate F2: metal-semiconductor (Schottky) contacts (picaflor.contacts); off when empty
    ms_front: tuple = ()                   #: (phi_B eV, A*_maj, A*_min A/cm2K2): MS contacts on the front (A*_min 0: no
                                           #: minority path)
    ms_rear: tuple = ()                    #: same for the rear
    ms_image_front: tuple = ()             #: (N cm^-3, psi_bi V[, eps_r]): image-force lowering of the front MS barrier
    ms_image_rear: tuple = ()              #: same for the rear
    # ---- Phase F, Gate F3: vertical resistance between the bulk edge and the skin (picaflor.skinrv); off when 0
    skin_rv_front: float = 0.0             #: ohm cm2 at every front node with a conducting skin (contacted or not)
    skin_rv_rear: float = 0.0              #: same for the rear
    # ---- Phase F, Gate F6: resistive metal in the unit cell (picaflor.metal); off when 0
    metal_front: float = 0.0               #: ohm/sq, sheet resistance of the metal on the front contact nodes
    metal_rear: float = 0.0                #: same for the rear
    metal_links_front: str = "x"           #: "x" | "y" (lines along that axis) | "xy" (a sheet)
    metal_links_rear: str = "x"            #: same for the rear
    metal_pad_front: str = "x0"            #: pad edge "x0" | "x1" | "y0" | "y1", or "a/b" (holes/electrons)
    metal_pad_rear: str = "x0"             #: same for the rear
    # ---- Phase F, Gate F9: transport-layer selective (TLS) contacts (picaflor.contacts); off when empty
    tls_front: tuple = ()                  #: (phi_B,el eV, A*_el, A*_hol A/cm2K2, offset_el eV, offset_hol eV): every
                                           #: front contact collects its carrier over its barrier, the other crosses
    tls_rear: tuple = ()                   #: same for the rear
    # ---- Phase F, Gate F15: a TLS stack per contact polarity on one face; off when empty
    tls_n_front: tuple = ()                #: same 5-tuple; when set, the front's electron contacts use it and
                                           #: tls_front applies to its hole contacts only
    tls_n_rear: tuple = ()                 #: same for the rear
    # ---- Temperature-dependent models (picaflor.tmodels); each is off at its default
    eg_model: str = "passler2002"          #: band gap E_g(T): "passler2002" | "sentaurus" (E_g0 − αT²/(T + β)) |
                                           #: "green1990" (Bludau 1974 and Macfarlane, three ranges)
    dos_model: str = "none"                #: densities of states N_c(T), N_v(T): "none" | "sentaurus_formula1"
                                           #: (temperature-dependent masses) | "sentaurus_formula2" (T^1.5) | "green1990"
    ni_300: float = 0.0                    #: > 0: n_i of ni_model is pinned to this value (cm^-3) at 300 K by a rigid
                                           #: band-gap offset; needs ni_model other than "input"
    ionisation: str = "complete"           #: "complete" | "fixed_level" (dopant level with a doping shift) |
                                           #: "altermatt2006" (dopant band; P, As, B, Al); both need dos_model and dopant
    dopant: str = ""                       #: bulk dopant species: "" | "B" | "Al" | "In" | "P" | "As" | "Sb"
    srh_tau_law: str = "none"              #: SRH lifetimes against temperature: "none" | "power" ((T/300)^c) |
                                           #: "exp" (exp(c (T/300 − 1))) | "multiphonon" (capture barrier c in eV);
                                           #: the lifetimes entered are then those at 300 K
    srh_tau_coeff: float = 0.0             #: the coefficient c of srh_tau_law
    skin_tlaw: str = "none"                #: PC3DDevice.with_temperature: "none" | "nieff" (J01 ∝ n_i,eff², J02 ∝
                                           #: n_i,eff of the models chosen here)
    statistics: str = "boltzmann"          #: "boltzmann" | "fermi_dirac" (bulk: pn = n_i,eff² γ_n γ_p exp(V/V_t) and
                                           #: D = μ V_t F_1/2/F_−1/2; needs dos_model)
    skin_gamma: float = 0.0                #: with skin_tlaw "nieff": J01 also ∝ T^skin_gamma (J02 ∝ T^(skin_gamma/2))
    skin_ea: float = 0.0                   #: with skin_tlaw "nieff": J01 also ∝ exp(−skin_ea/kT), eV (J02: half of it)
    photon_recycling: str = "none"         #: "none" | "niewelt2022_planar" | "niewelt2022_diffuse": the radiative rate
                                           #: times 1 − f_PR(wafer thickness, Δn) (Niewelt et al. 2022) |
                                           #: "fell2021_planar" | "fell2021_diffuse": 1 − f_reabs,bb of Fell et al. 2021
                                           #: (thickness, temperature, carrier densities; tmodels.f_reabs_fell2021)
    optics_tlaw: str = "none"              #: PC3DDevice.with_temperature: "none" | "eg_shift" (absorption column
                                           #: shifted by the change of E_g of eg_model) | "green2022" (column scaled with
                                           #: the temperature coefficients of Green 2022)
    fca_model: str = "none"                #: free-carrier absorption in the optics: "none" | "baker_finch2014" (heavily
                                           #: doped silicon, 300 K) | "sturm_reaves1992" (∝ T λ²); picaflor.tmodels
    fca_t_law: str = "linear"              #: "linear": Baker-Finch's fit times T/300 (an assumption) | "none"
    fca_front: tuple = ()                  #: the heavily doped region at the front: () | sheet densities (N_e, N_h) in
                                           #: cm⁻² | its depth profile, rows (z in µm from the surface, n, p in cm⁻³)
    fca_rear: tuple = ()                   #: the same at the rear (z from the rear surface)
    fca_front_by_sheet: tuple = ()         #: front regions with their own sheet densities: rows (sheet resistance of
                                           #: the region in Ω/sq, signed as in the surface tables, N_e, N_h in cm⁻²);
                                           #: regions with that sheet resistance take the row, the others fca_front
    fca_rear_by_sheet: tuple = ()          #: the same at the rear
    fca_bulk: bool = True                  #: the bulk's own free carriers (equilibrium densities plus fca_dn) absorb too
    fca_dn: float = 0.0                    #: excess carrier density of the bulk for its free-carrier absorption, cm⁻³
                                           #: (tmodels.fca_coupled_solve takes it from the solution)

    # ------------------------------------------------------------------ validation and helpers
    def check(self):
        if self.mode != PC3D_MODE:
            raise ValueError(f"unknown physics mode {self.mode!r}")
        for k, ok in CHOICES.items():
            if getattr(self, k) not in ok:
                raise ValueError(f"Physics.{k} = {getattr(self, k)!r}; allowed: {ok}")
        if self.ni_model == "dos" and self.dos_model == "none":
            raise ValueError("Physics.ni_model = 'dos' needs dos_model (the densities of states)")
        if not (self.ni_300 >= 0):
            raise ValueError("Physics.ni_300 must be >= 0")
        if self.ni_300 > 0 and self.ni_model == "input":
            raise ValueError("Physics.ni_300 pins a model of n_i(T); with ni_model = 'input' set the device's n_i instead")
        if self.ionisation != "complete" and (self.dos_model == "none" or not self.dopant):
            raise ValueError(f"Physics.ionisation = {self.ionisation!r} needs dos_model and dopant")
        if not (self.skin_nieff >= 0):
            raise ValueError("Physics.skin_nieff must be >= 0")
        if self.skin_j0_x not in ("dn", "v") or self.skin_j0_apply not in ("passivated", "all"):
            raise ValueError("Physics.skin_j0_x must be 'dn' or 'v'; skin_j0_apply 'passivated' or 'all'")
        for name in ("skin_j0_front", "skin_j0_rear"):
            rows = getattr(self, name)
            if rows:
                x = [float(a) for a, _ in rows]
                f = [float(b) for _, b in rows]
                if any(b < 0 for b in f) or any(b <= a for a, b in zip(x, x[1:])) or \
                        (self.skin_j0_x == "dn" and x[0] <= 0):
                    raise ValueError(f"Physics.{name}: x strictly increasing (> 0 for 'dn'), factors >= 0")
        for name in ("mis_front", "mis_rear"):
            v = getattr(self, name)
            if v and (len(v) != 4 or not (0 < v[1] <= 1) or v[2] <= 0 or v[3] < 0):
                raise ValueError(f"Physics.{name} must be (phi_B, 0 < P_t <= 1, A* > 0, rho_par >= 0)")
        for side in ("front", "rear"):
            ms, img, mis = (getattr(self, f"ms_{side}"), getattr(self, f"ms_image_{side}"), getattr(self, f"mis_{side}"))
            if ms and (len(ms) != 3 or ms[1] <= 0 or ms[2] < 0):
                raise ValueError(f"Physics.ms_{side} must be (phi_B, A*_maj > 0, A*_min >= 0)")
            if ms and mis:
                raise ValueError(f"Physics.ms_{side} and mis_{side} cannot both be set")
            if img and (not ms or len(img) not in (2, 3) or img[0] < 0 or img[1] <= 0 or (len(img) == 3 and img[2] <= 0)):
                raise ValueError(f"Physics.ms_image_{side} must be (N >= 0, psi_bi > 0[, eps_r > 0]) with ms_{side} set")
        if self.skin_rv_front < 0 or self.skin_rv_rear < 0:
            raise ValueError("Physics.skin_rv_* must be >= 0")
        for side in ("front", "rear"):
            if getattr(self, f"skin_rv_{side}") > 0 and (getattr(self, f"mis_{side}") or getattr(self, f"ms_{side}")):
                raise ValueError(f"Physics.skin_rv_{side} cannot be combined with an MIS or MS contact on that face")
        for side in ("front", "rear"):                         # Gate F9
            tls = getattr(self, f"tls_{side}")
            if tls and (len(tls) != 5 or tls[1] <= 0 or tls[2] <= 0):
                raise ValueError(f"Physics.tls_{side} must be (phi_B,el, A*_el > 0, A*_hol > 0, offset_el, offset_hol)")
            if tls and (getattr(self, f"mis_{side}") or getattr(self, f"ms_{side}") or getattr(self, f"skin_rv_{side}") > 0
                        or getattr(self, f"metal_{side}") > 0):
                raise ValueError(f"Physics.tls_{side} cannot be combined with MIS, MS, skin_rv or a resistive metal on "
                                 "that face")
        for side in ("front", "rear"):                         # Gate F15
            tn = getattr(self, f"tls_n_{side}")
            if tn and not getattr(self, f"tls_{side}"):
                raise ValueError(f"Physics.tls_n_{side} needs tls_{side} (the law of that face's hole contacts)")
            if tn and (len(tn) != 5 or tn[1] <= 0 or tn[2] <= 0):
                raise ValueError(f"Physics.tls_n_{side} must be (phi_B,el, A*_el > 0, A*_hol > 0, offset_el, offset_hol)")
        from .metal import check_physics as _metal_check     # Gate F6
        _metal_check(self)
        if self.contact_rv_front < 0 or self.contact_rv_rear < 0:
            raise ValueError("Physics.contact_rv_* must be >= 0")
        for name in ("skin_srh_front", "skin_srh_rear"):
            v = getattr(self, name)
            if v and (len(v) != 2 or min(v) < 0):
                raise ValueError(f"Physics.{name} must be (S_n0, S_p0) >= 0")
        for side in ("front", "rear"):                         # Gate F11
            if getattr(self, f"skin_charge_{side}") != 0 and not getattr(self, f"skin_srh_{side}"):
                raise ValueError(f"Physics.skin_charge_{side} needs skin_srh_{side} = (S_n0, S_p0)")
        if not self.skin_charge_eps_r > 0:
            raise ValueError("Physics.skin_charge_eps_r must be > 0")
        if not (self.fca_dn >= 0):
            raise ValueError("Physics.fca_dn must be >= 0 (cm⁻³)")
        for name in ("fca_front", "fca_rear"):
            reg = getattr(self, name)
            if len(reg) == 0:
                continue
            if all(isinstance(v, (int, float)) for v in reg):
                if len(reg) != 2 or min(reg) < 0:
                    raise ValueError(f"Physics.{name}: sheet densities (N_e, N_h) >= 0 in cm⁻², or profile rows (z µm, n, p)")
                continue
            rows = [tuple(r) if isinstance(r, (tuple, list)) else () for r in reg]
            if len(rows) < 2 or any(len(r) != 3 for r in rows):
                raise ValueError(f"Physics.{name}: a profile is at least two rows (z in µm, n, p in cm⁻³)")
            if rows[0][0] != 0 or any(b[0] <= a[0] for a, b in zip(rows, rows[1:])):
                raise ValueError(f"Physics.{name}: the depths of a profile start at 0 and increase")
            if min(min(r[1], r[2]) for r in rows) < 0:
                raise ValueError(f"Physics.{name}: the densities of a profile must be >= 0")
        for name in ("fca_front_by_sheet", "fca_rear_by_sheet"):
            rows = [tuple(r) if isinstance(r, (tuple, list)) else () for r in getattr(self, name)]
            if any(len(r) != 3 or min(r[1], r[2]) < 0 for r in rows):
                raise ValueError(f"Physics.{name}: rows (sheet resistance Ω/sq, N_e >= 0, N_h >= 0 in cm⁻²)")
            if len({float(r[0]) for r in rows}) != len(rows):
                raise ValueError(f"Physics.{name}: each sheet resistance once")
        for row in self.srh_defects:
            if len(row) != 2 or not isinstance(row[0], str) or not float(row[1]) > 0:
                raise ValueError("Physics.srh_defects rows must be (name, density > 0 in cm⁻³)")
        for row in self.srh_levels:
            if len(row) != 3 or not (-1.0 <= row[0] <= 1.0) or not (row[1] > 0 and row[2] > 0):
                raise ValueError("Physics.srh_levels rows must be (E_t - E_i in [-1, 1] eV, tau_n0 > 0, tau_p0 > 0)")
        if self.bo_defect and (len(self.bo_defect) != 3 or self.bo_defect[0] <= 0 or self.bo_defect[1] <= 0
                               or not (0.0 <= self.bo_defect[2] <= 1.0)):
            raise ValueError("Physics.bo_defect must be (O_i > 0, m > 0, 0 <= deactivated fraction <= 1)")
        if self.bulk_tau_table:
            x = [float(a) for a, _ in self.bulk_tau_table]
            t = [float(b) for _, b in self.bulk_tau_table]
            if x[0] <= 0 or any(b <= a for a, b in zip(x, x[1:])) or min(t) <= 0:
                raise ValueError("Physics.bulk_tau_table: dn > 0 strictly increasing, tau > 0")
        if self.bulk_tau_kind not in ("total", "extrinsic"):
            raise ValueError("Physics.bulk_tau_kind must be 'total' or 'extrinsic'")
        return self

    @classmethod
    def quokka3_free(cls, skin_nieff: float, **kw) -> "Physics":
        """The silicon models the Quokka3 3.1.2 free core uses (it ignores Material.* settings), as identified from
        its own results (5 Oct 2026): n_i,0 Couderc 2014 with Schenk BGN,
        Niewelt 2022 Auger, constant radiative B_low (no B_rel), Klaassen mobility; skins referred to a constant
        n_i,eff = skin_nieff (the settings file's SkinJ0nieff 'user-const' value)."""
        base = dict(radiative="blow_constant", intrinsic="niewelt2022", mobility="klaassen1992", bgn="schenk1998",
                    ni_model="couderc2014", skin_nieff=float(skin_nieff))
        base.update(kw)
        return cls(**base).check()

    @classmethod
    def modern(cls, **kw) -> "Physics":
        """All modern silicon models on: Altermatt radiative, Niewelt Auger, Klaassen mobility, Schenk BGN, Couderc n_i."""
        base = dict(radiative="altermatt2005", intrinsic="niewelt2022", mobility="klaassen1992", bgn="schenk1998",
                    ni_model="couderc2014")
        base.update(kw)
        return cls(**base).check()

    @classmethod
    def temperature_set(cls, **kw) -> "Physics":
        """A consistent set of models that follow the device temperature: Couderc n_i pinned to 9.65e9 cm⁻³ at 300 K
        (Altermatt 2003), Schenk band-gap narrowing, Klaassen mobility, Altermatt radiative with the B(T) of Nguyen
        2014, Black 2026 Auger, and with ``dopant="B"`` (or "P", "As", "Al") the incomplete ionisation of Altermatt 2006; surfaces and absorption follow the temperature in ``PC3DDevice.with_temperature``."""
        base = dict(radiative="altermatt2005", b_low="nguyen2014", intrinsic="black2026", mobility="klaassen1992",
                    bgn="schenk1998", ni_model="couderc2014", ni_300=9.65e9, skin_tlaw="nieff", optics_tlaw="green2022")
        if kw.get("dopant") and "ionisation" not in kw:      # the dopant-band model of Altermatt, Schenk, Heiser 2006
            base.update(ionisation="altermatt2006", dos_model="sentaurus_formula1")
        base.update(kw)
        return cls(**base).check()

    @property
    def is_default(self) -> bool:
        return self == Physics()

    #: Skin-law switches only; they do not need the bulk models (simodels.BulkPhysics)
    SKIN_FIELDS = ("skin_j0_front", "skin_j0_rear", "skin_j0_x", "skin_j0_apply", "skin_srh_front", "skin_srh_rear",
                   "skin_charge_front", "skin_charge_rear", "skin_charge_eps_r", "mis_front", "mis_rear", "contact_rv_front", "contact_rv_rear",
                   "ms_front", "ms_rear", "ms_image_front", "ms_image_rear", "skin_rv_front", "skin_rv_rear",
                   "metal_front", "metal_rear", "metal_links_front", "metal_links_rear", "metal_pad_front",
                   "metal_pad_rear", "tls_front", "tls_rear", "tls_n_front", "tls_n_rear", "skin_tlaw", "optics_tlaw",
                   "skin_gamma", "skin_ea", "fca_model", "fca_t_law", "fca_front", "fca_rear", "fca_bulk", "fca_dn",
                   "fca_front_by_sheet", "fca_rear_by_sheet")

    @property
    def bulk_is_default(self) -> bool:
        """True when every switch except the skin and contact laws is at its PC3D default."""
        d = Physics()
        return replace(self, **{k: getattr(d, k) for k in self.SKIN_FIELDS}) == d

    @property
    def has_contact_laws(self) -> bool:
        return bool(self.mis_front or self.mis_rear or self.contact_rv_front > 0 or self.contact_rv_rear > 0
                    or self.ms_front or self.ms_rear or self.tls_front or self.tls_rear)

    @property
    def has_skin_laws(self) -> bool:
        return bool(self.skin_j0_front or self.skin_j0_rear or self.skin_srh_front or self.skin_srh_rear)

    def with_(self, **kw) -> "Physics":
        return replace(self, **kw).check()

    # ------------------------------------------------------------------ device-file keys
    def to_kv(self) -> dict:
        """Non-default options as {key: text} for the device file."""
        out = {}
        d = Physics()
        for f in fields(self):
            v = getattr(self, f.name)
            if v != getattr(d, f.name):
                out[KEY_PREFIX + f.name] = _fmt(v)
        return out

    @classmethod
    def from_kv(cls, kv: dict) -> "Physics":
        args = {}
        for f in fields(cls):
            key = KEY_PREFIX + f.name
            if key in kv:
                args[f.name] = _parse(kv[key].strip(), getattr(cls(), f.name))
        return cls(**args).check()


def _fmt(v):
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, float):
        return repr(v)
    if isinstance(v, tuple):
        if v and isinstance(v[0], tuple):
            if all(len(r) == 2 for r in v):
                return ";".join(f"{a}:{b!r}" for a, b in v)
            return ";".join(":".join(repr(float(x)) for x in r) for r in v)      # rows of three or more numbers
        return ",".join(_fmt(x) for x in v)
    return str(v)


def _parse(text, default):
    if isinstance(default, bool):
        return text in ("1", "True", "TRUE", "true", "Enable")
    if isinstance(default, int):
        return int(float(text))
    if isinstance(default, float):
        return float(text)
    if isinstance(default, tuple):
        if ":" in text:
            rows = [x.split(":") for x in text.split(";") if x.strip()]
            if all(len(r) == 2 for r in rows):
                return tuple((_num_or_text(a), float(b)) for a, b in rows)
            return tuple(tuple(float(c) for c in r) for r in rows)
        return tuple(float(x) for x in text.split(",") if x.strip() != "")
    return text


def _num_or_text(a):
    try:
        return float(a)
    except ValueError:
        return a

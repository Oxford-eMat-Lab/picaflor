# Analysis functions

{mod}`picaflor.analysis` works on solved cells: the current losses, the series resistance, temperature
coefficients, the optical balance, a Lambertian reference, the lifetime of a photoconductance measurement and
fitting. Currents are in A/cm², photon fluxes in cm⁻² s⁻¹.

## Standard analysis steps

The example cell notebooks (1, 2, 4 and 5) end with the same section, "Loss and characterisation analysis", which
runs these steps after the light I–V; notebook 1, section 9 explains each result:

1. `current_losses` at short circuit and at maximum power (the contact voltage of the light I–V's last solve,
   `iv.solutions[-1].voltage`), with the balance checked;
2. `lambertian_reference` (the avoidable light-trapping loss);
3. `optical_balance` at a few wavelengths;
4. `rs_mpp` and `rs_curve` from the light and the pseudo I–V;
5. `temperature_coefficients` with PC3D's temperature model enabled.

Run them on their own `Simulation` (`Simulation(dev)`), so the solver state of a study is not changed. Steps 2 and 5
work on PC3D's surface tables and do not apply to devices whose surfaces are layouts (below). Notebooks 12–15 use
the other functions of this page: `qss_lifetime` (notebook 12) and the Lambertian reference beside Text-Z optics
(notebook 14).

## Current losses

```python
from picaflor import analysis as an

sim = Simulation(dev)
res = sim.solve(0.55)
cla = an.current_losses(sim, res)        # call it right after the solve
```

The dictionary balances J_ideal (every incident photon one electron) down to the terminal current:

| key | meaning |
|---|---|
| `J_ideal` | q × the incident photon flux, as the optics count it |
| `R_ext_front` | light that does not enter the wafer at the front (reflection, shading) |
| `escape_front`, `escape_rear` | light incident on a face from inside that the internal reflectances do not return: escape and parasitic absorption at that face |
| `R_ext_rear` | rear light that does not enter |
| `in_flight`, `dropped` | the optics' truncations: the next reflection when PC3D's iteration stops; the specular light PC3D lets vanish when αW ≥ 10 |
| `fca` | with `Physics.fca_model` only: the light the free carriers absorb ({doc}`../modelling/free_carrier_absorption`); the key is absent without the option |
| `unbooked` | what PC3D's optics leave unbalanced between their two lateral averages, about 10⁻¹¹ of J_ideal |
| `J_generation` | q·G_tot |
| `bulk`, `bulk_defects` | bulk recombination; the point, line and plane defects' part of it |
| `front_skin`, `rear_skin`, `front_shunt`, `rear_shunt` | surface recombination without, and its shunt (Gsh) term |
| `contact_minority` | the minority path of Schottky contacts ({doc}`../modelling/contacts`) |
| `R_tot`, `J_terminal` | q·R_tot and q(G_tot − R_tot) |

`J_ideal` − the optical items − the recombination items = `J_terminal` (to 10⁻¹⁶). With a user generation there is no
incident light, and `current_losses` refuses; {func}`~picaflor.analysis.recombination_split` gives the recombination part
alone, {func}`~picaflor.analysis.recombination_split_1d` that of a 1D solve.

## Series resistance

```python
light, pseudo = sim.light_iv(), sim.pseudo_iv()
j, rs = an.rs_curve(light, pseudo)       # Rs(J) = (V_pseudo(J) − V_light(J)) / J, Ω·cm²
rs_mpp = an.rs_mpp(light, pseudo)         # at the light curve's maximum-power current
```

Either curve can be a list of (V, J) rows; a Suns-Voc curve serves as well as the pseudo I–V. V(J) is interpolated
linearly in J, so the curves' own points give the most accurate values. Read Rs(J) at and below the maximum-power
current: towards Jsc both curves are flat, a small difference in current is a large difference in voltage, and the
formula diverges without describing a resistance (notebook 1, section 9).

## Temperature coefficients

```python
dev = dataclasses.replace(dev, enable_temperature_model="Enable")
coef, (iv_lo, iv_hi) = an.temperature_coefficients(dev, 25.0, delta=2.0)   # dVoc/dT (V/K), dJsc/dT, dFF/dT, deff/dT
```

Central differences over `dev.with_temperature(T ± δ)`; PC3D's temperature model ({ref}`temperature-model`) acts when
the device enables it. The model edits PC3D's surface tables (J01, J02, Gsh), n_i, the absorption column and the
lifetimes; it does not edit surface layouts, so on a layout device the surfaces keep their room-temperature J0 and the
coefficients are wrong (Voc can even rise with T). Use tables for temperature studies.

With PC3D's temperature model disabled, `with_temperature` applies the laws of the device's `Physics`
({doc}`temperature`): the surface tables follow the n_i,eff of the chosen models with `skin_tlaw="nieff"`, the absorption
column with `optics_tlaw`. A device whose `ni_model` follows the temperature while its J0 tables stay fixed (the temperature
model disabled and `skin_tlaw="none"`) gives dVoc/dT of the wrong sign, +1.06 mV/K on the PERC 2D example against
−2.08 mV/K with the law ({ref}`L64 <limit-l64>`). {func}`~picaflor.analysis.temperature_sweep` gives the figures at a list of
temperatures.

## Optical balance

```python
o = an.optical_balance(sim, 1000.0)       # R, A_frac, T, in_flight_frac, dropped_frac at 1000 nm
```

PC3D's multipass optics with its losses booked (`lambertian.Photogeneration.calculate_rat`): A equals the optics' own
absorption bit for bit. The balance R + A + T + in flight + dropped closes to about 10⁻¹⁰ (within 10⁻⁹), not to
round-off, because PC3D averages diffuse light by its Fourier mode 0 (with its truncated π) and specular light with
trapezoid weights, and the two differ by about 3 × 10⁻¹¹.

## Lambertian reference

```python
ref = an.lambertian_reference(dev, n=3.5)   # J_gen, J_gen_lambertian, avoidable
```

The same device with ideal Lambertian internal optics (haze 100 % on both faces, rear internal reflectance 100 %,
front 1 − 1/n²; PC3D's model takes one value for all wavelengths, so n is an input), the transmissions into the wafer
unchanged: the difference of the generation currents is the avoidable light-trapping loss. With n = 3.5 the PERC 2D
example has 39.90 mA/cm² against 40.69 mA/cm². `lambertian_device` edits the surface tables; a device whose surfaces
are layouts keeps its optics, and the avoidable loss comes out as 0.

## Photoconductance lifetime

```python
for o in an.qss_lifetime(dev, (1e17, 1e19, 1e21)):   # uniform G, cm⁻³ s⁻¹
    print(o["dn_av"], o["tau_eff"])
```

Open-circuit solves under a uniform generation; τ_eff = Δn_av/G with Δn_av the volume average of Γ.

The open-circuit solve starts at PC3D's flat-band estimate. At high injection, or with a lifetime table (which the
estimate does not know), that start can fail; the solve is then repeated from an estimate that uses the table, from lower
starts and then by raising the generation in doubling steps from a fraction of it, which reaches 10²¹ cm⁻³ s⁻¹ on the PERC, TOPCon and IBC examples. A generation at
which no steady state is found ends with a `QSSLifetimeError` (a `RuntimeError`) whose sentence names the generation;
catch it to leave the point out of a list. With `Numerics.legacy()` the old four starts remain.

## Fitting

```python
def make(x):                              # x: positive parameters
    return dataclasses.replace(dev, tau_n_entered=x[0], tau_p_entered=x[0])
def measure(d):
    s = Simulation(d)
    return [r.j_terminal for r in s.sweep((0.5, 0.55, 0.6), np.zeros_like(s.gen), 0.0)]

res = an.fit(make, x0=(500.0,), target=measured, measure=measure)
res.x
```

Least squares (SciPy) in ln x on the relative residuals. Every evaluation runs the solves, so keep the number of
parameters and points small.

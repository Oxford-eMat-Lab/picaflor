# Simulations

Units on this page: V, A/cm² (printed in mA/cm²), s, V/s. The solver is {class}`~picaflor.pvk.stack.PVKStack`:

```none
PVKStack(device, nodes=300, layer_nodes=120, tol=1e-6, tol_psi=1e-9, max_passes=80, majority=None,
         predictor=True, compiled=None, carrier_storage=False)
```

| option | default | when to change it |
|---|---|---|
| `majority` | None: the layers' majority carriers solved when both have `majority_mobility`, else flat with `PVKFlatLayersWarning` | `"flat"` for speed on well-conducting layers ({ref}`LP9 <limit-lp9>`) |
| `compiled` | None: the assembly compiled by numba, a dependency of picaflor | False for the numpy assembly (the reference) |
| `carrier_storage` | False: the carriers follow at once | True for transients below about 1 µs and impedance at high frequency ({doc}`protocols`, {ref}`LP15 <limit-lp15>`) |
| `predictor` | True: quadratic extrapolation in time | `"linear"`, False |
| `nodes`, `layer_nodes` | 300, 120 | to check the grid ({doc}`numerics`) |
| `tol`, `tol_psi`, `max_passes` | 10⁻⁶, 10⁻⁹ V, 80 | the Gummel iteration of flat layers ({doc}`../modelling/newton`) |

## States

A state is a {class}`~picaflor.pvk.stack.StackState`: voltage, current, the profiles ψ, a, n, p (and the layers' majority
densities when solved) and the illumination. The ions are either at rest (their distribution in equilibrium at that
voltage, the stabilised point) or frozen (a given vacancy profile):

```python
eq = stack.equilibrium()                       # dark, 0 V, ions at rest
st = stack.rest(1.0)                           # ions at rest at 1.0 V under the device's light
fr = stack.frozen(1.0, eq.vacancies)           # ions frozen as at equilibrium, at 1.0 V
print(f"equilibrium |J| < 1e-20 A/cm2: {abs(eq.J) < 1e-20}; at 1.0 V: at rest {1e3 * st.J:.3f}, frozen {1e3 * fr.J:.3f} mA/cm2")
```

```text
equilibrium |J| < 1e-20 A/cm2: True; at 1.0 V: at rest 14.743, frozen 10.815 mA/cm2
```

`illumination` (default 1) scales the device's generation in every state, curve and scan; 0 is the dark. `start`
gives a nearby state to start from. A state at rest far below 0 V (`stack.rest(-5.0)`) is reached in voltage steps from
the state at 0 V when its direct solve fails ({doc}`../modelling/newton`); it takes 0.2 to 0.5 s.

## J–V curves

```python
import numpy as np

V = np.linspace(0.0, 1.2, 7)
stab = stack.stabilised_iv(V)                  # ions at rest at every voltage
froz = stack.frozen_iv(V, stack.rest(1.2).vacancies)  # ions frozen as at rest at 1.2 V
for v, a, b in zip(V, stab, froz):
    print(f"{v:.1f} V: stabilised {1e3 * a.J:7.3f}, frozen from 1.2 V {1e3 * b.J:7.3f} mA/cm2")
```

```text
0.0 V: stabilised  14.960, frozen from 1.2 V  14.979 mA/cm2
0.2 V: stabilised  14.960, frozen from 1.2 V  14.979 mA/cm2
0.4 V: stabilised  14.960, frozen from 1.2 V  14.979 mA/cm2
0.6 V: stabilised  14.959, frozen from 1.2 V  14.978 mA/cm2
0.8 V: stabilised  14.957, frozen from 1.2 V  14.972 mA/cm2
1.0 V: stabilised  14.743, frozen from 1.2 V  14.614 mA/cm2
1.2 V: stabilised  -3.433, frozen from 1.2 V  -3.433 mA/cm2
```

{meth}`~picaflor.pvk.stack.PVKStack.figures` returns J_sc, V_oc by root finding, the maximum power point by maximisation and
the fill factor of the stabilised curve ({doc}`../modelling/figures_of_merit`).

## Scans

{meth}`~picaflor.pvk.stack.PVKStack.scan` moves the voltage at a constant rate from a start state (default: the state at
rest at `v_start` in the dark, the light switched on at t = 0):

```none
scan(v_start, v_end, rate, steps=400, start=None, illumination=1.0, keep=False, method="bdf2", rtol=None,
     max_steps=20000)
```

`method="adaptive"` chooses the steps by an estimate of the local error, `rtol` (default 3 × 10⁻⁵) relative to the
vacancy densities and to q times the generation for the current, with `steps` setting only the largest voltage step
(1/50 of the branch or less). `"bdf2"` takes `steps` equal steps of the second-order formula; `"euler"` equal implicit
Euler steps. The adaptive method is the one to use: at equal accuracy fixed steps need about 1600 steps per branch
({ref}`LP17 <limit-lp17>`). A scan keeps the states that {meth}`~picaflor.pvk.stack.PVKStack.scan_figures` needs, or all of
them with `keep=True`.

```python
for rate in (0.01, 1.0, 100.0):
    fw = stack.scan(0.0, 1.25, rate, method="adaptive")
    rv = stack.scan(1.25, 0.0, rate, start=fw.last, method="adaptive")
    a, b = stack.scan_figures(fw), stack.scan_figures(rv)
    print(f"{rate:g} V/s: Pmax forward {1e3 * a['Pmax']:.3f}, reverse {1e3 * b['Pmax']:.3f} mW/cm2")
```

```text
0.01 V/s: Pmax forward 15.012, reverse 14.790 mW/cm2
1 V/s: Pmax forward 12.198, reverse 12.851 mW/cm2
100 V/s: Pmax forward 11.010, reverse 11.020 mW/cm2
```

At 0.01 V/s the forward scan delivers more power than the reverse one (inverted hysteresis); at 1 V/s the reverse scan
delivers more; at 100 V/s the ions hardly move during a branch and the two agree.

## The standard analysis

{meth}`~picaflor.pvk.stack.PVKStack.standard_result` (and {func}`~picaflor.pvk.bands.standard_analysis`, which calls it for a
stack) gives the equilibrium, the stabilised curve and its maximum power point and, with `rate`, a forward and a reverse
scan from the state of rest at 0 V in the dark, up to just above V_oc and back, by the adaptive method; with the figures
of merit of each branch and the hysteresis index (P_max,rev − P_max,fwd)/P_max,rev. The same result draws the standard
figure ({doc}`results`).

```python
res = stack.standard_result(rate=1.0)
r, f = res.figures["reverse"], res.figures["forward"]
print(f"reverse Voc {r['Voc']:.4f} V, forward Voc {f['Voc']:.4f} V, hysteresis index {r['HI']:.4f}")
```

```text
reverse Voc 1.2060 V, forward Voc 1.2052 V, hysteresis index 0.0508
```

## Series resistance

`rest`, `stabilised_iv`, `scan` and `transient` take `series_resistance=` (Ω cm²), an external series resistance R_s.
The voltages given are then terminal voltages, V_T = V − J R_s, and the cell's own voltage V is solved with each
state or step; results carry both (`V`, `V_terminal`). In a scan the cell's voltage does not follow the terminal's
ramp, so a resistance applied to a finished scan is right only for slow scans ({doc}`../modelling/time`). A scan with a
resistance starts from the state at rest at its first terminal voltage under the scan's light and returns a
`StackTransient`; its figures of merit are `iv_figures(sc.V_terminal, sc.J)`.

## Quantum efficiency

`stack.eqe(optics, voltage=0.0, bias=1.0, ions="frozen")` gives the external quantum efficiency at the wavelengths of
`optics` (the function of `tmm_generation`, a `TandemOptics`, or a `TransferMatrix` with `absorber=` and `through=`): the
response of the current to a little monochromatic light added to the bias light, with the ions held as at the bias
point (`"frozen"`, a chopped beam) or at rest again (`"rest"`). The result has `eqe`, the perovskite's `absorptance` and
their ratio `collection`. One solve per wavelength (about 3 ms each).

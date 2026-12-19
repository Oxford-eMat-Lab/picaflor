# Transients and measurement protocols

Units on this page: s, V, A/cm² (printed in mA/cm²), Hz, F/cm². {mod}`picaflor.pvk.protocols` holds the measurement
protocols; each is a thin layer on {meth}`~picaflor.pvk.stack.PVKStack.transient`, the adaptive second-order march of the
scans, which lands on every output time ({doc}`../modelling/time`). The returned
{class}`~picaflor.pvk.stack.StackTransient` has the times `t`, voltages `V`, currents `J` (and the carriers' part
`J_carriers`) at the output times, the number of steps, rejected steps and solves, the times of the jumps the march
took (`jumps`), and the last state.

## The carriers' storage

By default (`PVKStack(carrier_storage=False)`) only the vacancies carry a time derivative: the electrons and holes follow
the voltage, the light and the ions at once. That resolves the ionic time scales (milliseconds to hours) and the
displacement current of the perovskite's field, not the charging of the geometric and chemical capacitance, nanoseconds
to microseconds. `carrier_storage=True` adds the carriers' time derivatives: use it for times below about 1 µs, for a
transient photovoltage, and for impedance at high frequency ({ref}`LP15 <limit-lp15>`). A step costs the same; a march
from nanoseconds takes three to four and a half times more steps. The default stays off; scans and states at rest are
unchanged by it within 1.6 × 10⁻⁴ of max(qG, |J|) at 1 V/s.

## Preconditioning

{func}`~picaflor.pvk.protocols.precondition` holds a voltage for a time and returns the state; by default from the state at
rest at 0 V in the dark:

```python
from picaflor.pvk import protocols as pr

pre = pr.precondition(stack, 1.2, 10.0)        # 10 s at 1.2 V under light
sc = stack.scan(1.2, 0.0, 0.1, start=pre, method="adaptive")
print(f"reverse scan after 10 s at 1.2 V: Pmax {1e3 * stack.scan_figures(sc)['Pmax']:.3f} mW/cm2")
```

```text
reverse scan after 10 s at 1.2 V: Pmax 14.861 mW/cm2
```

## Voltage steps

{func}`~picaflor.pvk.protocols.voltage_step` steps the voltage from V0 to V1 at t = 0, from the state at rest at V0 (or
`start`); the current then relaxes as the ions follow:

```python
import numpy as np

times = np.logspace(-6, 4, 6)
st = pr.voltage_step(stack, 0.0, 0.9, times)
for t, j in zip(st.t, st.J):
    print(f"t = {t:.0e} s: J = {1e3 * j:.3f} mA/cm2")
print(f"at rest at 0.9 V: {1e3 * stack.rest(0.9).J:.3f} mA/cm2; {st.steps} steps")
```

```text
t = 1e-06 s: J = 11.362 mA/cm2
t = 1e-04 s: J = 11.363 mA/cm2
t = 1e-02 s: J = 11.386 mA/cm2
t = 1e+00 s: J = 13.477 mA/cm2
t = 1e+02 s: J = 14.937 mA/cm2
t = 1e+04 s: J = 14.937 mA/cm2
at rest at 0.9 V: 14.937 mA/cm2; 146 steps
```

## Any voltage and light

{func}`~picaflor.pvk.protocols.transient` takes the voltage and the illumination as numbers or functions of time, taken
at the end of each step. `jumps` lists the times of their discontinuities: the march lands on each and restarts from the
state with the carriers at the new conditions and the ions as they are. The step that lands on a jump reads the
functions just before it and the restart just after it, so the value a function returns at the jump time itself does
not matter. A jump that is not listed is found by the march: when a step fails or is rejected, the functions are
bisected over that step, and a change of more than 10⁻⁶ (V, or of the illumination) within 2.5 × 10⁻¹³ of the time is
taken as a jump there ({doc}`../modelling/time`). `tr.jumps` lists the jumps the march took; listing them saves the
steps that fail at them. A light pulse of 1 s at 0.5 V, with the jump listed and without:

```python
light = lambda t: 1.0 if t < 1.0 else 0.0
start = stack.rest(0.5, illumination=0.0)
for listed in ([1.0], ()):
    tr = pr.transient(stack, [0.5, 1.5, 3.0], 0.5, illumination=light, jumps=listed, start=start)
    print(", ".join(f"{1e3 * j:.3f}" for j in tr.J), "mA/cm2; jumps at",
          ", ".join(f"{tj:.6f}" for tj in tr.jumps), f"s; {tr.steps} steps, {tr.rejected} rejected")
```

```text
14.960, -0.000, -0.000 mA/cm2; jumps at 1.000000 s; 67 steps, 0 rejected
14.960, -0.000, -0.000 mA/cm2; jumps at 1.000000 s; 67 steps, 1 rejected
```

## Open-circuit photovoltage

{func}`~picaflor.pvk.protocols.photovoltage` holds the terminal current at zero and follows the open-circuit voltage for the
light as a function of time, by default from the state at rest at 0 V in the dark (the light switched on at t = 0 gives
the rise of V_oc). `floor=None` (the default) drops output times below 1 µs without the carriers' storage, where the
open-circuit step has no solution ({doc}`../modelling/time`), and none with it:

```python
t = np.logspace(-9, 2, 12)
plain = pr.photovoltage(stack, t, 1.0)                   # from 1 us
stored = pr.photovoltage(PVKStack(dev, carrier_storage=True), t, 1.0)
for a, va in zip(stored.t, stored.V):
    vb = plain.V[np.argmin(abs(plain.t - a))] if a >= 1e-6 else float("nan")
    print(f"t = {a:.0e} s: V = {va:.4f} V with storage, {vb:.4f} V without")
```

```text
t = 1e-09 s: V = 0.0003 V with storage, nan V without
t = 1e-08 s: V = 0.0037 V with storage, nan V without
t = 1e-07 s: V = 0.0383 V with storage, nan V without
t = 1e-06 s: V = 0.3368 V with storage, 1.2037 V without
t = 1e-05 s: V = 0.8605 V with storage, 1.2037 V without
t = 1e-04 s: V = 1.2037 V with storage, 1.2037 V without
t = 1e-03 s: V = 1.2037 V with storage, 1.2037 V without
t = 1e-02 s: V = 1.2038 V with storage, 1.2038 V without
t = 1e-01 s: V = 1.2050 V with storage, 1.2050 V without
t = 1e+00 s: V = 1.2093 V with storage, 1.2093 V without
t = 1e+01 s: V = 1.1896 V with storage, 1.1897 V without
t = 1e+02 s: V = 1.1913 V with storage, 1.1913 V without
```

Without the storage the light's jump moves the voltage at once to the open-circuit voltage of the frozen ions; with it,
the voltage rises as the carriers charge the cell. Later the two agree.

## Impedance

{func}`~picaflor.pvk.protocols.impedance` gives the small-signal admittance about a state at rest ({doc}`../modelling/impedance`):

```python
z = pr.impedance(stack, stack.rest(0.9), np.logspace(-3, 6, 4))
for f, y in zip(z.f, z.Y):
    print(f"{f:8.0e} Hz: Y = {y.real:.3e} + {y.imag:.3e}j S/cm2, C = {y.imag / (2 * np.pi * f):.3e} F/cm2")
```

```text
   1e-03 Hz: Y = 5.201e-04 + 3.341e-06j S/cm2, C = 5.317e-04 F/cm2
   1e+00 Hz: Y = 6.875e-04 + 8.288e-06j S/cm2, C = 1.319e-06 F/cm2
   1e+03 Hz: Y = 6.874e-04 + 3.151e-04j S/cm2, C = 5.015e-08 F/cm2
   1e+06 Hz: Y = 6.874e-04 + 3.151e-01j S/cm2, C = 5.015e-08 F/cm2
```

`z.Z` is the impedance and `z.parts` the carriers', ions' and displacement parts of −Y. The capacitance at high frequency
includes the carriers' chemical capacitance only with `carrier_storage=True`.

## External circuit

The voltage is applied between the two metals' quasi-Fermi levels. `series_resistance=` puts an external series
resistance between the cell and the terminals in `rest`, `stabilised_iv`, `scan` and `transient` ({doc}`simulations`);
`transient(load=f)` marches the cell against any circuit. There is no model of a measurement circuit
({ref}`LP11 <limit-lp11>`).

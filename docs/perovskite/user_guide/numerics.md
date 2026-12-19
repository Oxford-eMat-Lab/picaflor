# Numerics and speed

Units on this page: s, ms. The method is on {doc}`../modelling/newton` and {doc}`../modelling/time`.

## The compiled assembly

The residual and the Jacobian of the coupled system are assembled by one function compiled with numba, a dependency of
picaflor, into the band array of LAPACK's banded solver. `PVKStack(compiled=None)` (the default) uses it when numba
imports; `compiled=False` uses the numpy assembly, which is the same equations term by term and the reference;
`compiled=True` requires numba. If numba does not import, the solver assembles with numpy and gives one
`PVKPerformanceWarning` per process. The environment variable `picaflor_PVK_NUMBA=0` selects the numpy assembly for every
solver made with `compiled=None`.

The function is compiled at its first call, about 6 s once (numba caches it on disk), and loaded in about 0.2 s by a new
process. The two assemblies agree to the round-off of the arithmetic; an adaptive scan, whose step choice depends on
the last digits, agrees within about 10⁻⁸ of max(qG, |J|):

```python
import numpy as np

a = stack.scan(0.0, 1.2, 1.0, method="adaptive")
b = PVKStack(dev, compiled=False).scan(0.0, 1.2, 1.0, method="adaptive")
qG = 1.602176634e-19 * 9.4e16                                    # A/cm2
print(f"same steps: {len(a.t) == len(b.t)}; largest difference below 1e-7 of max(qG, |J|): "
      f"{np.max(np.abs(a.J - b.J) / np.maximum(qG, np.abs(a.J))) < 1e-7}")
```

```text
same steps: True; largest difference below 1e-7 of max(qG, |J|): True
```

## Measured times

Rule of thumb on one core of an Intel Xeon at 2.1 to 2.3 GHz (Linux), the compiled Boltzmann assembly, the default grid:

| calculation | time |
|---|---|
| a state at rest (a point of a stabilised curve) | 6.6 to 9 ms |
| the stabilised figures of the TiO2 set (`figures`) | 0.55 s |
| an adaptive scan branch of the TiO2 set (about 140 steps) | 0.24 s |
| a 100-step BDF2 branch | 0.17 to 0.18 s |
| a voltage step from 1 µs to 10⁴ s (about 150 to 190 steps) | 0.26 to 0.33 s |
| the open-circuit voltage after the light is switched on, 1 µs to 10⁴ s | 2.0 to 2.5 s |
| impedance at 121 frequencies | 0.15 to 0.17 s |
| transfer-matrix generation, 19 wavelengths, 5 layers | 1.1 ms |

The numpy assembly is two to three times slower per Newton iteration (1.1 to 1.4 ms against 0.47 to 0.56 ms on the
TiO2 set). Fermi–Dirac statistics take 8 to 12 ms per state at rest and 3.5 to 4 ms per scan step, against 7 ms and
1.7 ms with Boltzmann statistics. The flat transport layers (`majority="flat"`) save 15 to 40 % per scan step and nothing
at rest. With the carriers' storage a step costs the same and a march from nanoseconds takes 3 to 4.5 times more steps.
For comparison, ChargeTransport.jl took about 1 s per stabilised point and 20 ms per scan step on the same cases.

## Grids

`nodes` (default 300) is the number of intervals in the perovskite and `layer_nodes` (default 120) in each transport
layer, graded towards the faces by the Debye lengths ({doc}`../modelling/discretisation`). The error falls as the square
of the spacing. On the triple-cation set twice the default grid moves P_max by 0.0014 %; on the TiO2 set by 0.015 %
(J_sc 0.013 %, V_oc 0.003 mV), the change below ({ref}`LP17 <limit-lp17>`). A check of a result that matters:

```python
fine = PVKStack(dev, nodes=600, layer_nodes=240).figures()
base = stack.figures()
print(f"Pmax {1e3 * base['Pmax']:.4f} mW/cm2 at the default grid, {1e3 * fine['Pmax']:.4f} at twice it")
```

```text
Pmax 15.0345 mW/cm2 at the default grid, 15.0322 at twice it
```

## Time steps

`method="adaptive"` with `rtol` (default 3 × 10⁻⁵) is the method to use for scans and is the one of the transients and of
`standard_result`. Adaptive scans are within 2.7 × 10⁻⁴ of max(J_sc, |J|) of a reference with 12800 steps per branch;
100 equal BDF2 steps carry up to 1.1 × 10⁻² of J_sc where the ions turn, and the same accuracy as the adaptive method
needs about 1600 equal steps per branch ({ref}`LP17 <limit-lp17>`). Halve `rtol` to check a transient.

## When a solve fails

A solve that does not converge ends with `PVKSolveError`, whose message names the solve and limitation LP19
({ref}`LP19 <limit-lp19>`).

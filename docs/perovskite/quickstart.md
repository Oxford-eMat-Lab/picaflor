# Quickstart

A first calculation with the stack solver on a published parameter set: the TiO2 / MAPbI3 / spiro-OMeTAD cell with
IonMonger's default parameters ({ref}`Courtier et al. 2019c <ref-pvk-ionmonger>`), as ChargeTransport.jl distributes
them ({doc}`reference/parameter_sets`). Units are cm, s, V, eV, cm⁻³ and A/cm². The whole page runs in about 4 s
(measured on one core of an Intel Xeon at 2.1 GHz; the first run in a new Python process adds about 6 s to compile the
assembly, which is then cached on disk).

## The device

```python
from picaflor.pvk import Perovskite, PVKStack, PVKStackDevice, StackLayer, beer_lambert

T = 298.0                                    # K
vt = 8.617333262e-5 * T                      # thermal voltage, V
pvk = Perovskite(thickness=400e-7, eps_r=24.1, Ec=-3.7, Ev=-5.4, Nc=8.1e18, Nv=5.8e18,
                 Dn=66.2 * vt, Dp=66.2 * vt, vacancy_density=1.6e19, vacancy_diffusivity=3.93e-12 * vt,
                 tau_n=3e-9, tau_p=3e-7, radiative=3.6e-12)
etl = StackLayer(thickness=100e-7, eps_r=10.0, Ec=-4.0, Ev=-5.8, Nc=5e19, Nv=5e19, doping=1e18,
                 majority_mobility=3.89, minority_mobility=3.89, radiative=6.8e-11)
htl = StackLayer(thickness=200e-7, eps_r=3.0, Ec=-3.4, Ev=-5.1, Nc=5e19, Nv=5e19, doping=-1e18,
                 majority_mobility=0.389, minority_mobility=0.389, radiative=6.3e-11)
dev = PVKStackDevice(etl, pvk, htl, temperature=T, vacancy_limit=1e21,
                     generation=beer_lambert(9.4e16, 1.3e5, 400e-7, through="ETL"))
stack = PVKStack(dev)
```

The perovskite takes diffusivities (D = μV_T), the transport layers mobilities; the ETL is doped with donors (positive
`doping`) and the HTL with acceptors (negative). With `majority_mobility` on both layers the solver solves their
majority carriers; with `minority_mobility` and a radiative coefficient each layer's minority-carrier loss is a skin
({doc}`user_guide/devices`). `vacancy_limit` is the ceiling of the vacancy density.

## Stabilised J–V

With the ions at rest at every voltage (the limit of a very slow scan):

```python
f = stack.figures()
print(f"Jsc {1e3 * f['Jsc']:.3f} mA/cm2, Voc {f['Voc']:.4f} V, FF {100 * f['FF']:.2f} %, "
      f"Pmax {1e3 * f['Pmax']:.3f} mW/cm2")
```

```text
Jsc 14.960 mA/cm2, Voc 1.1913 V, FF 84.36 %, Pmax 15.034 mW/cm2
```

## A scan

From the state at rest at 0 V in the dark, with the light switched on at t = 0, to 1.25 V at 0.1 V/s and back:

```python
sc = stack.scan(0.0, 1.25, 0.1, method="adaptive")
back = stack.scan(1.25, 0.0, 0.1, start=sc.last, method="adaptive")
for name, s in (("forward", sc), ("reverse", back)):
    g = stack.scan_figures(s)
    print(f"{name}: Voc {g['Voc']:.4f} V, Pmax {1e3 * g['Pmax']:.3f} mW/cm2, {len(s.t)} steps")
```

```text
forward: Voc 1.1963 V, Pmax 14.647 mW/cm2, 137 steps
reverse: Voc 1.1918 V, Pmax 15.037 mW/cm2, 144 steps
```

The forward scan from the dark state at 0 V delivers less power than the reverse scan: the ions lag the voltage.

## The standard figure

Equilibrium, the stabilised curve, its maximum power point and the two scans, in one figure:

```python
from picaflor.pvk import standard_figure

fig, res = standard_figure(stack, rate=0.1)
print(f"hysteresis index {res.figures['reverse']['HI']:.4f}")
fig.savefig("standard_figure.png", dpi=100)
```

```text
hysteresis index 0.0259
```

```{figure} ../_static/figures/perovskite/quickstart_standard.png
:width: 100%

The standard figure of the TiO2 set at 0.1 V/s: band diagrams and densities at equilibrium and at the stabilised maximum
power point, the densities near the two interfaces, and the stabilised curve with the reverse and forward scans.
```

## Next

The {doc}`user_guide/index` describes every input and calculation; {doc}`modelling/index` the equations;
{doc}`validation` the comparisons with ChargeTransport.jl; {doc}`limits` the limitations. Notebooks 17 to 19 work through
the stack solver, the protocols and the optics ({doc}`../tutorials/index`).

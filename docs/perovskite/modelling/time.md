# Time stepping, terminal current and open circuit

## Scans and transients

Time enters through the vacancies (and, with the carriers' storage, through the carriers). A scan
({meth}`~picaflor.pvk.stack.PVKStack.scan`) moves the voltage linearly in time from a start state; a transient
({meth}`~picaflor.pvk.stack.PVKStack.transient`) takes the voltage and the illumination as functions of time, or holds the
terminal current at zero. Each step solves the coupled system of {doc}`newton` at the new time.

## Implicit Euler and BDF2

In the vacancy rows the time derivative is, with h the step and r = h/h_prev the ratio to the step before,

$$\frac{\partial a}{\partial t}\Big|_{k+1} \approx \frac{k_0\,a^{k+1} + k_1\,a^{k} + k_2\,a^{k-1}}{h},\qquad
k_0 = \frac{1 + 2r}{1 + r},\quad k_1 = -(1 + r),\quad k_2 = \frac{r^2}{1 + r}$$

(the second-order backward differentiation formula with variable steps; 3/2, −2, 1/2 for equal steps), or implicit
Euler (k₀ = 1, k₁ = −1, k₂ = 0). The first step of a scan and every halved step are implicit Euler. `method`:

- `"adaptive"` (the default of {meth}`~picaflor.pvk.stack.PVKStack.standard_result` and of the transients): BDF2 with steps
  chosen by the local error below;
- `"bdf2"` (the default of `scan`): `steps` equal steps;
- `"euler"`: `steps` equal implicit Euler steps.

A step that does not converge is halved, at most six times ({ref}`LP19 <limit-lp19>`).

## Predictor

Each step's Newton iteration starts from the quadratic in time through the last three solutions at the new time
(Lagrange weights for unequal steps; ψ and the layers' majority logarithms linearly, the densities through their
logarithms); `predictor="linear"` takes the last two, `False` the last state with ψ shifted by the voltage step. The start
of a scan enters the extrapolation only if its illumination is the scan's.

## Adaptive steps

For a step h after a step h₁ the variable-step formula has the local error C_b f‴ with

$$C_b = -\frac{k_1h^3 + k_2(h + h_1)^3}{6k_0},$$

and the quadratic extrapolation through the last three solutions has the error P f‴ with
P = (t₃ − t₀)(t₃ − t₁)(t₃ − t₂)/6. The local error of the step is therefore estimated as

$$e = \frac{C_b}{P - C_b}\,(x - x_{pred})\qquad(-\tfrac{2}{11}(x - x_{pred})\ \text{for equal steps}),$$

measured as the largest over the perovskite's nodes of |e_a|/(rtol |a| + rtol N₀) and, without the carriers' storage,
|e_J|/max(rtol max(qG, |J|), (ε/b) 10⁻¹⁰ V/h) for the current (the second term is the displacement current that
0.1 nV of Newton noise in ψ(0) − ψ(b) carries over the step). With the storage the stored numbers of carriers S enter
with the weights rtol(|S| + 10⁻³ max|S|) and the current does not. A step is accepted at e ≤ 1; the next step is
h · min(2, max(0.2, 0.9 e^{−1/3})). The first step is 10⁻⁷ of the branch's duration, three steps are taken before the
first estimate, a step covers at most 1/50 of the branch, and the last lands on the end voltage. The default rtol is
3 × 10⁻⁵ (`ADAPTIVE_RTOL`). The measured error is on {ref}`LP17 <limit-lp17>`.

## Jumps

A jump of the voltage or the light at a time t_j (at t = 0, at a time listed in `jumps`, or one the march finds)
restarts the march from the frozen state at the new conditions: the carriers at once, the ions as they are, the history
of the time formula cleared and the first step after it by implicit Euler. So the delta of displacement current of an
instantaneous step is not smeared over a time step. With the carriers' storage a jump of the light leaves the carriers
as they are and the march resolves their charging; a jump of the voltage still moves the carriers at once. The step
that lands on t_j reads the protocol at t_j (1 − 10⁻¹²) and the restart at t_j (1 + 10⁻¹²), so the value the protocol
takes at t_j itself is not used.

A jump that is not listed is found when a step from t of length h fails or is rejected. With

$$c(a, b) = \max\bigl(|V(b) - V(a)|,\ |g(b) - g(a)|\bigr)$$

(g, the scale of the illumination, alone at open circuit): if c(t, t + h) > 10⁻⁶, the bracket [lo, hi] = [t, t + h] is
halved, each time keeping the half with the larger c, until hi − lo ≤ 2.5 × 10⁻¹³ hi; if c(lo, hi) is still above 10⁻⁶,
t_j = (lo + hi)/2 is a jump. If an output time lies within 10⁻¹² of t_j, the landing there becomes the jump; if t_j lies
within 10⁻¹² of t, the restart is made at t; otherwise a landing at t_j is added. A continuous protocol is taken for a
jump only if it changes by more than 10⁻⁶ within 2.5 × 10⁻¹³ of the time (a slope above 4 × 10⁶/t, in V/s or 1/s); a
jump smaller than 10⁻⁶ is stepped over under the error control of the march. `StackTransient.jumps` lists the jumps
the march took, listed or found.

## Terminal current

Without the carriers' storage the terminal current of a step is

$$J = q\Bigl(\int G - \int R - R_{s,E} - R_{s,H}\Bigr) + \frac{q}{b}\sum_j h_jF_{a,j+1/2} +
\frac{\varepsilon_p}{b}\,\frac{d e}{dt},\qquad e = \psi(0) - \psi(b),$$

the carriers' part from the balance of the perovskite (the skins' losses inside R_s), the mean ionic current and the
displacement current of the perovskite, de/dt with the step's own formula. With the storage it is the perovskite's
average of the total current,

$$J = \frac{q}{b}\sum_{\text{cells}} h\,(F_p - F_n + F_a) + \frac{\varepsilon}{b}\frac{de}{dt}:$$

the balance rows make q(F_p − F_n + F_a) plus the displacement current the same in every cell, so the average is the
current through any cell. Without storage the two formulas agree to the round-off of the flux sum (F_p − F_n is then the
same in every cell).

## Series resistance

With an external series resistance R_s (`series_resistance=`, {doc}`../user_guide/simulations`) the voltage given is the
terminal voltage, V_T = V − J R_s, with J the cell's total current (positive for photocurrent) and V the cell's own
voltage. At rest V is the root of

$$V - J_\mathrm{rest}(V)\,R_s - V_T = 0$$

between V_T and V_T + J_rest(V_T) R_s (J falls with V; Brent's method). In time the resistor is the load of the march,
J = (V − V_T(t))/R_s, so each step solves J_step(V) − (V − V_T(t))/R_s = 0 for the cell's voltage. The cell's voltage
then lags the terminal ramp by an amount that depends on R_s dJ/dt, and a scan with the resistance differs from the
same scan without it corrected afterwards (V_T = V − J R_s applied to the finished curve): at 1 V/s and 5 Ω cm² on
the TiO2 set the forward branches differ by 1.9 × 10⁻² of qG, and the hysteresis index is 0.0448 against 0.0314.
The two agree as the scan rate falls.

## Open circuit

With `open_circuit=True` the voltage is the unknown of each step. The step is solved by secant steps on J(V) = 0
(a difference slope first), with a bounded bracket and Brent's method as the fall-back, and accepted when

$$|J| \le \max\bigl(10^{-10}\,qG,\ |\partial J/\partial V|\cdot 10^{-12}\ \text{V}\bigr),$$

the slope from the secant steps (with G unscaled; the fall-back accepts max(10⁻⁹ qG, |∂J/∂V| 10⁻¹¹ V)). A jump of the
light without the storage moves the voltage at once to the open-circuit voltage of the frozen ions.

Without the storage the slope of a step at open circuit is

$$\frac{\partial J}{\partial V} = -G_{diode} + \frac{\varepsilon}{b}\,\frac{de/dV}{h},\qquad \frac{de}{dV} > 0$$

(the carriers screen the perovskite at once, so its field falls as V rises). It changes sign for steps of about 10 to
100 ns, where no voltage meets J = 0; {func}`~picaflor.pvk.protocols.photovoltage` therefore takes no step shorter than
1 µs without the storage (`floor=None`), and none is needed with it ({ref}`LP15 <limit-lp15>`).

## The carriers' storage

With `PVKStack(carrier_storage=True)` every step adds to each balance row the time derivative of the stored number S of
its carriers, with the vacancies' formula: (k₀ S + k₁ S_old + k₂ S_older)/h. On the perovskite's nodes S is the control
volume times n or p; with the layers' majority carriers solved the shared interface nodes hold both half cells (the
layer's half by its majority density, which follows ln n of the node with the factor d ln c/d ln n, 1 for Boltzmann
statistics) and the layers' free nodes carry their majority carriers. With flat layers the boundary rows of the
perovskite (n at x = 0 and p at x = b, fixed by the contacts' levels) and the layers carry no storage. The transients
then resolve the charging of the geometric and chemical capacitance, nanoseconds to microseconds. Off (the default), the
carriers follow at once and every result is as without the option.

# Figures of merit

## Stabilised curve

{meth}`~picaflor.pvk.stack.PVKStack.figures` steps the voltage from 0 V in steps of `step` (default 0.02 V) with the ions at
rest, each state started from the one before, until the current is below −0.3 J_sc (or `v_max`). Then:

- J_sc is the current of the state at 0 V;
- V_oc is the root of J(V) of the states at rest by Brent's method between the two points that bracket the sign change
  (tolerance 10⁻⁸ V);
- the maximum power point is a bounded maximisation of V J(V) of the states at rest between the neighbours of the
  largest sampled power (tolerance 10⁻⁶ V); FF = P_max/(J_sc V_oc).

These are the figures of the solver itself, not of a sampled curve.

## Scans

{meth}`~picaflor.pvk.stack.PVKStack.scan_figures` reads a scan by re-steps: a re-step to a trial voltage v is one step of the
scan's own formula from the state k before the feature, with the step length |v − V_k|/rate and, for BDF2, the vacancies
of state k − 1 as the older value. Then

- V_oc is the root of J of the re-steps by Brent's method between the two states that bracket the sign change (tolerance
  10⁻⁹ V);
- the maximum power point is a bounded maximisation of v J(v) on the re-steps from the states on either side of the
  largest sampled power (tolerance 10⁻⁷ V);
- J_sc is the current of the state at 0 V: the end of a scan that ends at 0 V or, for a scan from 0 V, the state just
  after the light is switched on with the ions as at the start;
- FF = P_max/(J_sc V_oc).

A figure the scan does not contain is NaN. The hysteresis index of a pair of scans (`standard_result`) is

$$HI = \frac{P_{max,rev} - P_{max,fwd}}{P_{max,rev}}.$$

The scan keeps the states that the re-steps need (two either side of each feature) unless `keep=True` keeps them all.

## Sampled curves

{func}`~picaflor.pvk.simulate.iv_figures` (used by the reduced model's `PVKSweep.figures`) works on sampled points only.
J_sc is the straight line at V = 0. Around the first sign change of J, between points k and k + 1, the curve
J = a − b e^{V/c} is fitted through three consecutive points: with y = 1/c the ratio of differences fixes y,

$$\frac{e^{y(V_0 - V_1)} - 1}{1 - e^{y(V_2 - V_1)}} = \frac{J_0 - J_1}{J_1 - J_2},$$

solved by bisection on ln y over 10⁻³ to 10⁴ V⁻¹; then b = (J₀ − J₁)/(e^{yV′₁} − e^{yV′₀}), a = J₁ + b e^{yV′₁}
(V′ = V − V₁), and V_oc = V₁ + ln(a/b)/y. The two triples that contain the bracket are fitted and their roots averaged;
a root outside the bracket, a ratio that admits no y > 0, or fewer than three points fall back to the straight line.
P_max is the vertex of a parabola through the three points around the largest V J. The form is exact for a single diode
without series resistance; its error is on {ref}`LP18 <limit-lp18>`.

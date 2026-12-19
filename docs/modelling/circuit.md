# Two-diode circuit model (theory)

After every I–V, PC3D fits the lumped two-diode model

$$J = J_L - J_{01}\left(e^{V_j/V_t}-1\right) - J_{02}\left(e^{V_j/2V_t}-1\right) - G_\mathrm{sh}V_j,
\qquad V_j = V + J\,R_s,$$

to the I–V table ({mod}`picaflor.circuit`). $V_j$ is the junction voltage, V the terminal voltage.

## Linear least squares at fixed Rs

For a fixed Rs, $V_j$ is known at every point and the model is linear in ($J_L$, J01, J02, $G_\mathrm{sh}$). With weights $w_i$ the
normal equations of

$$\min \sum_i w_i\left[J_i - J_L + J_{01}e_{1,i} + J_{02}e_{2,i} + G_\mathrm{sh}V_{j,i}\right]^2,
\qquad e_1 = e^{V_j/V_t}-1,\quad e_2 = e^{V_j/2V_t}-1,$$

are solved for the elements included for that I–V type ({func}`picaflor.circuit.two_diode_fit`). For the dark-type curves
(dark I–V, Suns-Voc) the current sign is flipped and $w_i = 1/J_i^2$, which weights every decade of current equally, as a
log-scale plot does; for the light-type curves $w_i$ = 1. At least 5 points are needed.

| I–V type | $J_L$ | $G_\mathrm{sh}$ | $R_s$ |
|---|---|---|---|
| Light IV | fitted | fitted | fitted |
| Dark IV | 0 | fitted | fitted |
| Pseudo IV | fitted | fitted | 0 |
| SunsVoc | 0 | fitted | 0 |

## Finding Rs

Rs is scanned from 0 in steps of 0.02 Ω·cm² until the RMS error has passed a minimum (or Rs reaches 10 Ω·cm²). A
parabola through the last three (Rs, RMS) points gives the refined Rs, and the linear fit is repeated there
({func}`picaflor.circuit.two_diode_model`). If the fitted $G_\mathrm{sh}$ is negative, the whole fit is repeated without $G_\mathrm{sh}$.

## Pmax and Voc of the circuit

For $J_L$ > 0 PC3D also evaluates the fitted circuit: the junction voltage is stepped in 10 mV increments up to
Vt·ln($J_L$/J01); Pmax comes from a parabola through the three points around the power maximum (in P against P/V²,
i.e. conductance), and Voc from a parabola through the three points around the sign change of J
({func}`~picaflor.circuit.two_diode_pmax`, {func}`~picaflor.circuit.two_diode_voc`).

## Interpretation

The circuit compresses a 2D or 3D simulation into five numbers. J01 collects recombination with ideality 1 (bulk in low
injection, J01-type surfaces), J02 recombination with ideality near 2 (J02 terms, and also distributed effects such as
lateral resistance and injection dependence that bend the curve), and Rs the resistive losses as seen from the
terminals, including lateral transport in the layers, contact resistance and the external Rs. Because these effects
are lumped, the fitted values depend on the voltage range of the I–V.

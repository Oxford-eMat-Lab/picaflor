# Reduced model

{class}`~picaflor.pvk.simulate.PVKSimulation` solves the surface polarisation model of
{ref}`Courtier et al. 2019a <ref-pvk-courtier2019>` and {ref}`Clarke et al. 2023b <ref-pvk-clarke2023>` on a
{class}`~picaflor.pvk.device.PVKDevice`. It is fast and transparent, and it fails in three measured ways listed at the end
of this page. The stack solver ({doc}`newton`) is the default for that reason.

## Assumptions

λ = L_D/b ≪ 1, with L_D = √(ε_p V_T/(qN₀)) the Debye length of the vacancies; electron and hole densities far below N₀
in the perovskite (δ ≪ 1); carriers quasi-steady; Debye lengths of the transport layers much smaller than their widths;
transport-layer majority carriers highly mobile.

## Slow state

One number, Q, the charge per unit area of the right-hand boundary layer of the perovskite (C/cm²):

$$\frac{dQ}{dt} = G_{ion}\,(V_{bi} - V - V_1 - V_2 - V_3 - V_4),\qquad G_{ion} = \frac{qN_0D_I}{bV_T},$$

$$V_1 = -\mathcal{V}(-\Omega_EQ),\quad V_2 = -\mathcal{V}(-Q),\quad V_3 = \mathcal{V}(Q),\quad V_4 = -\mathcal{V}(-\Omega_HQ),$$

with 𝒱 the inverse of Q(v) = Q_s sign(v) √(2(e^{v/V_T} − v/V_T − 1)), Q_s = √(qN₀ε_pV_T) = qN₀L_D, and
Ω_E = √(ε_pN₀/(ε_E d_E)), Ω_H = √(ε_pN₀/(ε_H d_H)) (0 for a selective contact in place of a transport layer). V₁ to V₄
are the drops across the four boundary layers from the ETL to the HTL. The bulk field E = (V_bi − V − ΣV_i)/b is uniform.
The equation is a resistor, the ionic conductance of the bulk, in series with non-linear capacitors; it does not contain
n or p.

## Three modes

| mode | ionic state | method |
|---|---|---|
| stabilised | E = 0: one equation for Q at each V | bracketing root of V_bi − V − ΣV_i(Q) |
| frozen | Q held at its value for a pre-bias; E follows V | one carrier solve per point |
| dynamic | the equation for Q along V(t) | `scipy.integrate.solve_ivp` (LSODA), piecewise-linear V(t) |

𝒱(Q) is a safeguarded Newton iteration on e^u − u − 1 = (Q/Q_s)²/2 in the branch of sign(Q).

## Fast problem

Electrons and holes in the perovskite, quasi-steady, in the potential of the ionic state:

$$\frac{dF_n}{dz} = G - R,\quad F_n = -D_n\Bigl(n' + n\frac{E}{V_T}\Bigr);\qquad
\frac{dF_p}{dz} = G - R,\quad F_p = -D_p\Bigl(p' - p\frac{E}{V_T}\Bigr),$$

with n(0⁺) = n_E e^{−(V₁+V₂)/V_T} (n_E = k_E d_E for a transport layer, the contact's density for a selective contact),
F_p(0⁺) = −R_l, p(b⁻) = p_H e^{−(V₃+V₄)/V_T}, F_n(b⁻) = R_r, and the interface recombination of IonMonger,

$$R_l = \frac{np - n_i^2}{(k_E/v_{n,E})(p + n_i) + (1/v_{p,E})(n + n_i)},\qquad
R_r = \frac{np - n_i^2}{(1/v_{n,H})(p + n_i) + (k_H/v_{p,H})(n + n_i)},$$

k_E = (N_c/N_c^E) e^{(E_c^E − E_c)/V_T}, k_H = (N_v/N_v^H) e^{(E_v − E_v^H)/V_T}. The carriers are solved by node-centred
finite volumes with Scharfetter–Gummel fluxes on a grid graded towards both faces, Newton's method in ln n, ln p.

**Resolved boundary layers (the default, `layers="resolved"`).** A layer depleted of vacancies is not thin: its
equivalent width is |Q|/(qN₀) = L_D √(2(|v| − 1)), 8 L_D for 0.9 V. The carriers are therefore solved on the whole
perovskite in the uniformly valid potential

$$\varphi(z) = -Ez + V_T\,g(z/L_D;\,V_2/V_T) + V_T\,g((b - z)/L_D;\,-V_3/V_T),$$

with g the layer profile, g″ = 1 − e^{−g}, g(0) = u₀, g → 0 far from the face, from its first integral
g′ = −sign(g)√(2(e^{−g} + g − 1)). `layers="thin"` keeps the published form, where the layers have no width; it is the
limit L_D → 0 of the default.

## Current

$$J = J_c + \frac{dQ}{dt} + \varepsilon_p\frac{dE}{dt},\qquad J_c = q\Bigl(\int G - \int R - R_l - R_r\Bigr),$$

the carriers' current from the balance, the ionic current of the bulk and the displacement current.

## Validity numbers

Every result reports λ (and λ_E, λ_H of the transport layers), δ, the largest of n, p over N₀ in the middle half of the
perovskite, and the interface ratio, the larger of n_E e^{−V₁/V_T} and p_H e^{−V₄/V_T} over N₀ (the density a transport
layer supplies at its interface). `PVKValidityWarning` is given above λ = 0.05, δ = 0.05 and an interface ratio of
3 × 10⁻³.

## Where the reduced model fails

1. **Carriers supplied by a transport layer** above about 0.2 % of N₀ change the division of the potential; the model
   underestimates the current ({ref}`LP24 <limit-lp24>`).
2. **Ions that lag the voltage** by more than about 0.3 V: the bulk field opposes collection, the carriers pile up and
   screen it, and the model, which leaves their charge out of the potential, loses far too much current; beyond about
   0.4 V the carrier solve has no solution ({ref}`LP25 <limit-lp25>`).
3. **Flat bands, undoped transport layers and barriers**: the layer relations hold no carrier charge; V_oc is wrong by
   40 to 200 mV on such stacks ({ref}`LP26 <limit-lp26>`).

It also has no recombination in the transport layers ({ref}`LP27 <limit-lp27>`) and needs thin boundary layers and few
carriers ({ref}`LP22 <limit-lp22>`, {ref}`LP23 <limit-lp23>`). The stack solver has none of these limits; it is the
limit of the stack solver for thin ionic layers, doped transport layers depleted or accumulated at the interface and
carrier charge negligible in the perovskite.

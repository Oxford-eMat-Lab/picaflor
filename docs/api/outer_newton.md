# picaflor.outer_newton

The Newton stage of the default numerics (`Numerics(outer="newton")`): after PC3D's outer iteration, PC3D's discrete
equations solved by Newton–Krylov to round-off ({ref}`newton-stage`). Also the checks that work on any solver state,
including `Numerics.legacy()` results: `discrete_residual` (the residual of a state in PC3D's equations), `pc3d_pass` (the
change one more pass of PC3D's own iteration would make), `clipped_nodes` (where the bulk series gives Γ ≤ 0) and
`failure_cause` (the likely cause of a failed stage and the number of the limitation that explains it); `reverse_w_on`
and `reverse_w_supported` say whether a solve below 0 V uses the reverse-bias unknown ({doc}`../modelling/reverse_bias`).

```{eval-rst}
.. automodule:: picaflor.outer_newton
   :members: newton_solve, polish, discrete_residual, pc3d_pass, clipped_mask, clipped_nodes, clipped_next_to_defect, failure_cause, failure_hint, reverse_w_on, reverse_w_supported
```

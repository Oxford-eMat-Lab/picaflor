# picaflor.newton_precond

The preconditioner of the Newton stage: block upper triangular, with the exact coupling
of the surface equations to the bulk source coefficients and a model of the surface Jacobian that contains the bulk's
exact response to the surface values (dense in 2D, Fourier-mode diagonal plus one correction with PC3D's surface
Jacobian in 3D). Used internally by {mod}`picaflor.outer_newton`; see {ref}`newton-stage`.

```{eval-rst}
.. automodule:: picaflor.newton_precond
   :members: build, surface_residual, dense_model_2d, mode_blocks_3d
```

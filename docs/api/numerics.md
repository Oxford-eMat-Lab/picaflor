# picaflor.numerics

Numerical options of the solvers. Defaults: the vectorised solvers, the sparse surface step, the Newton stage with the
bulk-defect states as unknowns, the restarts, a lifetime table in the reference and in the Auto resolution, and the reverse-bias unknown below 0 V;
`Numerics.legacy()`: PC3D's own numerics. {class}`~picaflor.numerics.OuterNewtonWarning` carries the number of the
limitation that explains a failed Newton stage (attribute `limit`).

```{eval-rst}
.. automodule:: picaflor.numerics
   :members:
   :undoc-members:
```

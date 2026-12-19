# picaflor.continuation

Restarts and continuation (`Numerics(continuation=True)`, the default): a solve whose Newton stage fails is solved again
from a state that converges, in a voltage sweep from the nearest converged points of the sweep, in a single contact-mode
solve by the generation ramp and then from a lower voltage (below 0 V from the state at 0 V), at open circuit from other starts and the ramp
({ref}`restarts`). Used by {meth}`~picaflor.simulate.Simulation.solve`, {meth}`~picaflor.simulate.Simulation.sweep` and the
I–V macros.

```{eval-rst}
.. automodule:: picaflor.continuation
   :members: Sweep, recoverable, retry_open_circuit, ramp_generation, recover_contact, solve_contact
```

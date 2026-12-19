"""Start the picaflor interface: ``python gui/run_gui.py`` from the repository root (or any folder).

Standard library only beyond picaflor itself. If picaflor is not installed, the ``src`` folder next to ``gui`` is used.
"""
import os
import sys

# One BLAS thread per process unless set by the user: the Newton stage slows down when threads oversubscribe the cores.
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
try:
    import picaflor  # noqa: F401
except ImportError:
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

if __name__ == "__main__":          # required on Windows: worker processes import this module's package, not this file
    from picaflor_ui.server import main
    main()

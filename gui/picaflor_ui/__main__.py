"""``python -m picaflor_ui`` and the ``picaflor-ui`` command of an installed program: start the interface.

One BLAS thread per process unless set by the user (the Newton stage slows down when threads oversubscribe the cores). When
``picaflor_ui_HOME`` is not set and the package sits in a folder it cannot write to (an installed program), the runs and uploads go
to a folder of the user: ``%LOCALAPPDATA%\\picaflor interface`` on Windows, ``~/.picaflor_ui`` elsewhere."""
import os
import sys


def _home():
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if os.access(here, os.W_OK) and os.path.isdir(os.path.join(here, "presets")):
        return None                                           # the repository's gui/ folder: keep runs next to it as before
    base = os.environ.get("LOCALAPPDATA")
    return os.path.join(base, "picaflor interface") if base else os.path.join(os.path.expanduser("~"), ".picaflor_ui")


def main(argv=None):
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    if not os.environ.get("picaflor_ui_HOME"):
        h = _home()
        if h:
            os.makedirs(h, exist_ok=True)
            os.environ["picaflor_ui_HOME"] = h
    from picaflor_ui.server import main as serve           # imported after the folder is set: cases reads it at import
    serve(argv if argv is not None else sys.argv[1:])


if __name__ == "__main__":
    main()

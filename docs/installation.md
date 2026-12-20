# Installation

## Requirements

- Python 3.10 or later.
- [NumPy](https://numpy.org) 1.23 or later and [SciPy](https://scipy.org) 1.12 or later. SciPy provides the sparse
  linear algebra of the default numerics (the sparse surface step and the Newton solvers of picaflor and picaflor-s) and of
  the full-cell network.
- For the example notebooks and plots: Jupyter (JupyterLab or VS Code), matplotlib and pandas.
- Optional: [h5py](https://www.h5py.org) to read Quokka3's .h5 results faster (picaflor includes a pure-Python
  reader otherwise).

picaflor is pure Python, so it runs on Windows, macOS and Linux.

## Installing from PyPI

To use picaflor without the example notebooks, install the released version:

```bash
python -m pip install picaflor
```

The current state of the repository installs from GitHub:

```bash
python -m pip install "git+https://github.com/Oxford-eMat-Lab/picaflor.git"
```

Either installs `picaflor`, `picaflor_s` and the browser interface `picaflor_ui` (command `picaflor-ui`, see
[The interface](#the-interface)) with NumPy, SciPy and numba (numba compiles the system of the perovskite module
`picaflor.pvk`; without it that module falls back to a slower assembly with a warning). Run the same command with
`--upgrade` to update.

## Installing from the source folder

Download or clone the picaflor repository. Then open a terminal in the picaflor folder (on Windows with Anaconda, use the
*Anaconda Prompt*) and run:

```bash
python -m pip install -e .
```

The command does three things:

- `pip` reads `pyproject.toml`, installs NumPy, SciPy and numba if they are missing, and registers the packages `picaflor`
  (in `src/picaflor`), its add-on `picaflor_s` (in `src/picaflor_s`) and the interface `picaflor_ui` (in `gui/picaflor_ui`)
  with the Python you ran, with the command `picaflor-ui`.
- `-e` means *editable*: Python imports the code directly from this folder, so changes to the source take effect
  the next time you import `picaflor`, without reinstalling.
- `import picaflor` and `import picaflor_s` then work from any folder, script or notebook that uses the same Python.

The example notebooks need further packages:

```bash
python -m pip install -e ".[examples]"
```

This adds `jupyterlab`, `matplotlib` and `pandas`. An Anaconda base environment already has them, so
`python -m pip install -e .` is enough there. Other extras:

| extra | adds | for |
|---|---|---|
| `quokka3` | `h5py` | reading Quokka3's .h5 results with h5py |
| `dev` | `pytest` | running the local test suite (development only) |
| `docs` | Sphinx, sphinx-rtd-theme, MyST-NB, sphinx-copybutton | building this manual |

The tests of the perovskite module's optics also need the `tmm` package (`python -m pip install tmm`); nothing else
uses it.

## The interface

The package holds a browser interface, `picaflor_ui`: the inputs of a cell in tabs, the solve, and the results as charts
and tables. The physics runs in Python on this computer; nothing leaves the computer. After either installation above,

```bash
picaflor-ui
```

opens it at `http://127.0.0.1:8765/`. `python -m picaflor_ui` does the same; `--port 9000` chooses another port,
`--no-browser` starts it without opening a browser, and Ctrl+C stops it. From the source folder,
`python gui/run_gui.py` starts it too. `import picaflor` does not load the interface.

An installed interface keeps its runs and uploaded device files in a folder of the user (`%LOCALAPPDATA%\picaflor interface`
on Windows, `~/.picaflor_ui` elsewhere, or the folder named by the environment variable `picaflor_ui_HOME`); started from
the source folder it keeps them in `gui/runs` and `gui/uploads`. The installed package of a release carries this manual and the
interface's guide as built pages: the interface's Manual button shows them at once, without a network, formulas included.
They are the pages of the web manual without the pages' source text and without the pages of highlighted code. The
interface started from the source folder shows the pages built there.

:::{tip}
Always write `python -m pip` rather than `pip`. It makes sure the package goes into the Python you are going to use,
which matters when several Pythons (system, Anaconda, virtual environments) are installed.
:::

## Checking the installation

```python
import picaflor
print(picaflor.__version__)
```

Then run the first example notebook, `examples/01_PERC_2D.ipynb`, or the {doc}`quickstart`.

## Using picaflor without installing it

The notebooks in `examples/` call `example_helpers.project_root()` in their first cell. If `picaflor` cannot be imported,
it adds the `src` folder to Python's search path, so the notebooks also run without installation, as long as they are
opened from inside the picaflor folder. In your own scripts you can do the same:

```python
import sys
sys.path.insert(0, "path/to/picaflor/src")
import picaflor
```

## Tests

The test suites are development material, kept with the development archive and not published. picaflor and picaflor-s
do not need them to run; {doc}`validation` summarises their content and results.

## Building this manual

The manual is written in Markdown (MyST) for Sphinx. `.readthedocs.yaml` in the repository root builds it on
[Read the Docs](https://readthedocs.org). To build it locally:

```bash
python -m pip install -r docs/requirements.txt
python -m pip install -e .
python -m sphinx -b html docs docs/_build/html
```

Open `docs/_build/html/index.html`. The tutorials are the example notebooks, shown with their saved outputs; they are
not re-run during the build.

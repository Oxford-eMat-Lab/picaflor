"""Sphinx configuration for the picaflor manual (Read the Docs).

Build locally from the repository root with

    python -m pip install -r docs/requirements.txt
    python -m pip install -e .
    python -m sphinx -b html docs docs/_build/html

The tutorials are the example notebooks in ``examples/``; they are copied into ``docs/tutorials/`` at build time and
rendered with their saved outputs (they are not re-executed).
"""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

DOCS = Path(__file__).resolve().parent
ROOT = DOCS.parent
sys.path.insert(0, str(ROOT / "src"))          # autodoc finds picaflor even without `pip install -e .`

# -- project information ---------------------------------------------------------------------------------------------
project = "picaflor"
author = "Sebastian Bonilla"
copyright = "2026, Sebastian Bonilla. PC3D and PC3S: Paul A. Basore"
try:
    import picaflor
    release = picaflor.__version__
except Exception:                                # pragma: no cover - the docs still build without the package
    release = "1.0"
version = ".".join(release.split(".")[:2])

# -- extensions -------------------------------------------------------------------------------------------------------
extensions = [
    "sphinx.ext.autodoc",
    "sphinx.ext.autosummary",
    "sphinx.ext.napoleon",
    "sphinx.ext.mathjax",
    "sphinx.ext.viewcode",
    "sphinx.ext.intersphinx",
]

# MyST-NB renders the notebooks (and Markdown); without it (e.g. a minimal local build) MyST-Parser renders the
# Markdown pages and the tutorials are skipped.
try:
    import myst_nb  # noqa: F401
    extensions.append("myst_nb")
    HAVE_NB = True
except ImportError:
    extensions.append("myst_parser")
    HAVE_NB = False

for optional in ("sphinx_copybutton",):
    try:
        __import__(optional)
        extensions.append(optional)
    except ImportError:
        pass

# MyST-NB registers its own parser ("myst-nb") for both .md and .ipynb; without it, MyST-Parser's "markdown" parser
# reads the .md pages. Naming the other parser here stops Sphinx ("Source parser for markdown not registered").
if HAVE_NB:
    source_suffix = {".rst": "restructuredtext", ".md": "myst-nb", ".ipynb": "myst-nb"}
else:
    source_suffix = {".rst": "restructuredtext", ".md": "markdown"}
root_doc = "index"
exclude_patterns = ["_build", "Thumbs.db", ".DS_Store", "**.ipynb_checkpoints"]
suppress_warnings = ["myst.header", "misc.highlighting_failure"]
if not HAVE_NB:
    exclude_patterns.append("tutorials/*.ipynb")

# -- MyST -------------------------------------------------------------------------------------------------------------
myst_enable_extensions = ["dollarmath", "amsmath", "colon_fence", "deflist", "fieldlist", "substitution"]
myst_heading_anchors = 3
myst_dmath_double_inline = True
nb_execution_mode = "off"          # notebooks are shown with the outputs saved in examples/
nb_merge_streams = True

# -- autodoc ----------------------------------------------------------------------------------------------------------
autodoc_member_order = "bysource"
autodoc_default_options = {"members": True, "undoc-members": True, "show-inheritance": False}
autodoc_typehints = "description"
autodoc_typehints_description_target = "documented"
python_maximum_signature_line_length = 100
autodoc_preserve_defaults = True
napoleon_numpy_docstring = True
napoleon_google_docstring = False
napoleon_use_rtype = False
autosummary_generate = False
intersphinx_mapping = {
    "python": ("https://docs.python.org/3", None),
    "numpy": ("https://numpy.org/doc/stable/", None),
}

# -- HTML -------------------------------------------------------------------------------------------------------------
try:
    import sphinx_rtd_theme  # noqa: F401
    html_theme = "sphinx_rtd_theme"
    html_theme_options = {"navigation_depth": 3, "collapse_navigation": False, "titles_only": False,
                          "logo_only": True, "style_nav_header_background": "#ffffff"}
except ImportError:
    html_theme = "alabaster"
html_title = f"picaflor {release}"
html_static_path = ["_static"]
html_css_files = ["custom.css"]
html_logo = "_static/logo/picaflor_logo_white_800.png"
html_favicon = "_static/logo/favicon.ico"
mathjax3_config = {"tex": {"macros": {"vec": [r"\mathbf{#1}", 1]}}}

# -- notebooks: copy the example notebooks next to the tutorial index ------------------------------------------------
def _copy_notebooks():
    src = ROOT / "examples"
    dst = DOCS / "tutorials"
    dst.mkdir(exist_ok=True)
    for nb in sorted(src.glob("*.ipynb")):
        target = dst / nb.name
        if not target.exists() or target.stat().st_mtime < nb.stat().st_mtime:
            shutil.copy2(nb, target)


if HAVE_NB:
    _copy_notebooks()


# -- attribute comments ----------------------------------------------------------------------------------------------
# Field comments (``#:``) such as "bulk doping, cm⁻³; the sign sets the type: ≥ 0 p-type" contain colons, which
# napoleon would read as "type: description". Mark them as description-only before napoleon sees them.
import re as _re

_CODE = _re.compile(r"(``.+?``|`.+?`)")


def _protect_attribute_colons(app, what, name, obj, options, lines):
    if what in ("attribute", "data", "property") and lines:
        first = _CODE.sub("", lines[0])
        if _re.search(r"(?<!:):(?!:)", first):
            lines[0] = ": " + lines[0]


def setup(app):
    app.connect("autodoc-process-docstring", _protect_attribute_colons, priority=400)

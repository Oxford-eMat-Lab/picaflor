"""Build of the distribution ``picaflor``: three import packages from two folders.

``picaflor`` (the engine) and ``picaflor_s`` (the add-on) are the packages under ``src/``; ``picaflor_ui`` (the browser
interface, command ``picaflor-ui``) is the folder ``gui/picaflor_ui``. Everything else is in ``pyproject.toml``.

The interface reads its presets from ``gui/presets`` and the parts of its manual from ``gui/manual/parts.json``, which lie
outside the package folder. The build step below copies them into the built package (``picaflor_ui/_data``), where an
installed program looks for them; an editable install reads them where they are, and nothing is written into the source
tree.

The long description of the distribution (the page on PyPI) is ``README.md`` with the address of the logo made
absolute: the README gives it relative to the repository, which PyPI cannot follow.
"""
import glob
import os
import shutil

from setuptools import find_packages, setup
from setuptools.command.build_py import build_py

HERE = os.path.dirname(os.path.abspath(__file__))
#: (files, folder inside ``picaflor_ui/_data``)
UI_DATA = [(os.path.join("gui", "presets", "*.txt"), "presets"), (os.path.join("gui", "manual", "parts.json"), "")]


class build_py_with_ui_data(build_py):
    def run(self):
        super().run()
        if getattr(self, "editable_mode", False):
            return
        for pattern, sub in UI_DATA:
            files = sorted(glob.glob(os.path.join(HERE, pattern)))
            if not files:
                raise FileNotFoundError("the interface's data files are missing: " + pattern)
            dest = os.path.join(self.build_lib, "picaflor_ui", "_data", sub)
            os.makedirs(dest, exist_ok=True)
            for f in files:
                shutil.copy2(f, dest)


#: the README's logo, relative to the repository, and its address for a page outside the repository
LOGO = "docs/_static/logo/picaflor_logo_white_800.png"
LOGO_URL = "https://raw.githubusercontent.com/Oxford-eMat-Lab/picaflor/main/" + LOGO


def long_description():
    with open(os.path.join(HERE, "README.md"), encoding="utf-8") as f:
        text = f.read()
    if text.count('src="' + LOGO + '"') != 1:
        raise ValueError("README.md no longer has the one logo line that setup.py makes absolute: " + LOGO)
    return text.replace('src="' + LOGO + '"', 'src="' + LOGO_URL + '"')


setup(
    long_description=long_description(),
    long_description_content_type="text/markdown",
    packages=find_packages("src") + ["picaflor_ui"],
    package_dir={"": "src", "picaflor_ui": os.path.join("gui", "picaflor_ui")},
    cmdclass={"build_py": build_py_with_ui_data},
)

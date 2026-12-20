"""Build of the distribution ``picaflor``: three import packages from two folders.

``picaflor`` (the engine) and ``picaflor_s`` (the add-on) are the packages under ``src/``; ``picaflor_ui`` (the browser
interface, command ``picaflor-ui``) is the folder ``gui/picaflor_ui``. Everything else is in ``pyproject.toml``.

The interface reads its presets from ``gui/presets`` and the parts of its manual from ``gui/manual/parts.json``, which lie
outside the package folder. The build step below copies them into the built package (``picaflor_ui/_data``), where an
installed program looks for them; an editable install reads them where they are, and nothing is written into the source
tree.

The two built manuals (Gate G61) go the same way: ``python gui/tools/build_manual_bundle.py`` writes them to
``gui/manual/_bundle``, and the build step copies that folder into ``picaflor_ui/_data`` (``manual``, ``engine_docs``,
``manual_bundle.json``), so that an installed interface shows the manual at once and without a network. A build with no
bundle on disk (a clone of the repository: the built manuals are not committed) says so in one sentence and gives a
package without the manual. A bundle built for another version stops the build.

The long description of the distribution (the page on PyPI) is ``README.md`` with the address of the logo made
absolute: the README gives it relative to the repository, which PyPI cannot follow.
"""
import glob
import json
import os
import re
import shutil
import sys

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
        self.copy_manual_bundle(os.path.join(self.build_lib, "picaflor_ui", "_data"))

    def copy_manual_bundle(self, data):
        targets = {"manual": os.path.join(data, "manual"), "engine_docs": os.path.join(data, "engine_docs")}
        info_to = os.path.join(data, "manual_bundle.json")
        for old in list(targets.values()) + [info_to]:       # nothing of an earlier build stays
            if os.path.isdir(old):
                shutil.rmtree(old)
            elif os.path.isfile(old):
                os.remove(old)
        info = os.path.join(BUNDLE, "bundle.json")
        if not os.path.isfile(info):
            print("picaflor: built without the manual (no gui/manual/_bundle here; run "
                  "'python gui/tools/build_manual_bundle.py' first to have it in the package).", file=sys.stderr)
            return
        with open(info, encoding="utf-8") as fh:
            bundle_version = json.load(fh).get("version")
        if bundle_version != package_version():
            raise ValueError("gui/manual/_bundle holds the manual of picaflor %s, and this is picaflor %s: build the bundle "
                             "again (python gui/tools/build_manual_bundle.py)" % (bundle_version, package_version()))
        for name, dest in targets.items():
            src = os.path.join(BUNDLE, name)
            if not os.path.isfile(os.path.join(src, "index.html")):
                raise FileNotFoundError("gui/manual/_bundle/%s has no index.html: build the bundle again" % name)
            shutil.copytree(src, dest)
        shutil.copy2(info, info_to)


BUNDLE = os.path.join(HERE, "gui", "manual", "_bundle")


def package_version():
    with open(os.path.join(HERE, "pyproject.toml"), encoding="utf-8") as fh:
        return re.search(r'^version\s*=\s*"([^"]+)"', fh.read(), re.M).group(1)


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

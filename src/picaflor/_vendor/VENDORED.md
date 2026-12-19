# Vendored third-party code

## pyfive (pure-Python HDF5 reader)

- Source: https://github.com/NCAS-CMS/pyfive, commit dde9f4c58e6f028d1c2639eb6120f308fb8498fc (29 Sep 2026),
  cloned 5 Oct 2026. Licence: BSD-3-Clause (`pyfive/LICENSE.txt`).
- Why: reading Quokka3 `.h5` results where `h5py` is not installed (the Phase E workspace cannot install packages).
  `picaflor.quokka3` uses `h5py` when available (`pip install picaflor[quokka3]`) and otherwise falls back to this copy,
  which it puts on `sys.path` (pyfive imports itself by absolute name).
- Local patches (2):
  1. `pyfive/__init__.py`: the package-metadata version lookup no longer raises when pyfive is not pip-installed
     (`__version__ = "git-dde9f4c"`).
  2. `pyfive/h5d.py`: `import fsspec.utils` is optional (only used for remote byte-range reads).

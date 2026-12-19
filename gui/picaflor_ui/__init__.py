"""The picaflor interface: a local page in the browser for the picaflor solar cell simulator.

Part of the distribution ``picaflor`` (command ``picaflor-ui``); its version is the package's, ``picaflor.__version__``.
The version is read when it is asked for, so that importing this package alone does not load the engine (and NumPy)
before ``picaflor_ui.__main__`` has set the BLAS thread variables.
"""


def __getattr__(name):
    if name == "__version__":
        import picaflor
        return picaflor.__version__
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

"""V4 Lighting: one picture for the lights of a desk and room."""
import os

__version__ = "0.1.0"  # the one place: pyproject.toml, the window, the packages and the release take it from here

# The app's products are small: more threads only wait for each other. OpenBLAS reads this once, when NumPy loads, so it stands before everything.
for name in "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS":  # the second for the kind built with OpenMP, which Fedora has
    os.environ.setdefault(name, "1")

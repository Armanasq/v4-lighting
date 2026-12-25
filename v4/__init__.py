"""V4 Lighting: keyboard and mousepad lighting for the BlackWidow V4 and Goliathus Chroma."""
import os

# The app's products are small: more threads only wait for each other. OpenBLAS reads this once, when NumPy loads, so it stands before everything.
for name in "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS":  # the second for the kind built with OpenMP, which Fedora has
    os.environ.setdefault(name, "1")

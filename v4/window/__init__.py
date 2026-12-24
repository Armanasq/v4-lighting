"""The window, drawn with Qt Quick. It edits looks.json through core/store.py and never touches a device."""
import os

# The window's products are small: more threads only wait for each other. OpenBLAS reads this once, when NumPy loads.
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

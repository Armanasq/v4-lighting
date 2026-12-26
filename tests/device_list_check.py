#!/usr/bin/env python3
"""docs/DEVICES.md says what the product lists say today. packaging/device_list.py writes it."""
import subprocess
import sys
from pathlib import Path

sys.exit(subprocess.run([sys.executable, str(Path(__file__).resolve().parents[1] / "packaging/device_list.py"), "--check"]).returncode)

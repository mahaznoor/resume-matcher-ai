"""Rebuild the dataset and run pytest from the repository root."""
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
subprocess.run([sys.executable, str(root / "src/matcher/data_gen.py"), "--seed", "42"], cwd=root, check=True)
subprocess.run([sys.executable, "-m", "pytest", "-q"], cwd=root, check=True)

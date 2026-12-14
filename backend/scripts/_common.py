"""Shared helpers for the data scripts (run from the backend folder)."""
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))
DATA = BACKEND / "app" / "data"

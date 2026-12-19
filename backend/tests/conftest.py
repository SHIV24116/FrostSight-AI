"""Expose app.* as in the documented uvicorn --app-dir backend command."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

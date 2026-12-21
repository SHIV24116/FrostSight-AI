"""Expose app.* as in the documented uvicorn --app-dir backend command."""
import sys
import os
from pathlib import Path

# Keep tests offline even when the developer has a live backend/.env.
os.environ["FROSTSIGHT_S3_BUCKET"] = ""
os.environ["FROSTSIGHT_DYNAMODB_TABLE"] = ""

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

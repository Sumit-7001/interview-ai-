"""Expose the FastAPI entry point when Vercel builds from the Git repository root."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from backend.api.index import app

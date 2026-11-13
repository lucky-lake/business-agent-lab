"""Vercel entry point. Reuses the same Handler that `python3 server.py` runs locally."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from server import Handler  # noqa: E402


# Vercel's Python runtime looks for a class named `handler` defined in this file.
class handler(Handler):
    pass

"""PyInstaller entry point for the local registry server."""
import sys
from pathlib import Path

if not getattr(sys, "frozen", False):
    # Running from the checkout: make the project root importable. PyInstaller
    # resolves this import while analysing the script, and --paths below does
    # the same for the frozen application.
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.server import main

if __name__ == "__main__":
    main()

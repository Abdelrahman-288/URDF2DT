"""Repository entry point; run --help for the scripted workflow."""
import sys
from pathlib import Path

# The package lives in urdf2dt-core/ (phase 0 layout); make it importable from a checkout.
sys.path.insert(0, str(Path(__file__).resolve().parent / "urdf2dt-core"))

from urdf2dt.app import main

if __name__ == "__main__":
    raise SystemExit(main())

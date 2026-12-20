"""Start the local API and the web UI together (phase 5, step 4).

    python scripts/dev.py            API on 127.0.0.1:8765, UI on http://127.0.0.1:5173
    python scripts/dev.py --api-port 8800

Both run on this computer only. Ctrl C stops both. Needs the web packages (npm install in urdf2dt-web).
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "urdf2dt-web"


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the URDF2DT API and web UI for development")
    parser.add_argument("--api-port", type=int, default=8765)
    args = parser.parse_args()

    if not (WEB / "node_modules").is_dir():
        print("urdf2dt-web/node_modules is missing. Run: npm install   (inside urdf2dt-web)", file=sys.stderr)
        return 1
    npm = shutil.which("npm")
    if npm is None:
        print("npm was not found on PATH. Install Node.js 20 or later.", file=sys.stderr)
        return 1

    env = dict(os.environ, PYTHONPATH=os.pathsep.join([str(ROOT / "urdf2dt-core"), str(ROOT / "urdf2dt-api")]))
    api = subprocess.Popen([sys.executable, "-m", "urdf2dt_api", "--port", str(args.api_port)], cwd=ROOT, env=env)
    time.sleep(1.0)
    web = subprocess.Popen([npm, "run", "dev"], cwd=WEB, shell=os.name == "nt")
    print(f"API   http://127.0.0.1:{args.api_port}/docs")
    print("UI    http://127.0.0.1:5173")
    try:
        while True:
            if api.poll() is not None or web.poll() is not None:
                print("One of the two processes stopped; stopping the other.", file=sys.stderr)
                return 1
            time.sleep(0.5)
    except KeyboardInterrupt:
        return 0
    finally:
        for proc in (web, api):
            if proc.poll() is None:
                proc.terminate()


if __name__ == "__main__":
    raise SystemExit(main())

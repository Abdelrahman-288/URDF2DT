"""Start the local API: ``python -m urdf2dt_api [--port 8765]``. Listens on 127.0.0.1 only."""

from __future__ import annotations

import argparse

import uvicorn

from urdf2dt_api.app import create_app

HOST = "127.0.0.1"


def main() -> None:
    parser = argparse.ArgumentParser(description="URDF2DT local API")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    uvicorn.run(create_app(), host=HOST, port=args.port, log_level="info")


if __name__ == "__main__":
    main()

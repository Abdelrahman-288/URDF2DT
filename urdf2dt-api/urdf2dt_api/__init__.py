"""FastAPI service over the urdf2dt core (plan section 3). Bound to 127.0.0.1 by ``python -m urdf2dt_api``."""

from urdf2dt_api.app import create_app

__all__ = ["create_app"]

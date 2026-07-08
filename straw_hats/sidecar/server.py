"""Sidecar entry point — runs the harness API on localhost.

Bundled inside the desktop app as a sidecar process (PyInstaller-friendly:
``main()`` is a plain callable with no import-time side effects). The server
binds to loopback only — it is never a network-exposed daemon (§18).
"""
from __future__ import annotations

from fastapi import FastAPI

from straw_hats.config.settings import load_config
from straw_hats.core.logging import get_logger, setup_logging
from straw_hats.sidecar.app import create_app
from straw_hats.sidecar.service import HarnessService

log = get_logger("straw_hats.sidecar.server")

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8777


def build_app() -> FastAPI:
    """Create the app with a service built from the on-disk config."""
    settings = load_config()
    service = HarnessService.from_settings(settings)
    return create_app(service)


def main(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT) -> None:
    """Run the sidecar (loopback only). Console-script / PyInstaller entry."""
    import uvicorn

    setup_logging()
    log.info(f"Starting The Ship sidecar on http://{host}:{port}")
    uvicorn.run(build_app(), host=host, port=port, log_level="info")


if __name__ == "__main__":
    main()

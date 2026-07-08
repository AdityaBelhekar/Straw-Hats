"""The backend sidecar — a localhost API over the harness (SHIP_PRD_V2 §20).

The desktop UI (Parts 10+) talks to this process over localhost HTTP + a
WebSocket. It exposes model info, prompt classification, the Council pipeline
with live streamed progress, and council memory.
"""
from straw_hats.sidecar.app import create_app
from straw_hats.sidecar.service import HarnessService

__all__ = ["create_app", "HarnessService"]

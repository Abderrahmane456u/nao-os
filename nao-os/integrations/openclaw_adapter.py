"""
NAO-OS — openclaw_adapter.py
=============================
Stub adapter for OpenClaw orchestration platform.

TODO: Replace stub with real OpenClaw API calls once endpoint is configured.
Set OPENCLAW_API_URL in .env to activate.
"""

import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import config


def send_result(payload: dict, timestamp: str = None) -> bool:
    """
    Send execution result to OpenClaw orchestration.
    Returns True on success, False on failure.
    """
    if not config.ENABLE_OPENCLAW:
        print("  [OpenClaw] Skipped — no API URL configured.")
        return False

    try:
        import requests
    except ImportError:
        print("  [OpenClaw] ⚠️ requests not installed. Run: pip install requests")
        return False

    ts = timestamp or datetime.utcnow().isoformat()

    event = {
        "source":    "nao-os",
        "timestamp": ts,
        "decision":  payload.get("decision", ""),
        "confidence": payload.get("confidence", 0),
        "risk_level": payload.get("risk_level", ""),
        "flags":     payload.get("flags", []),
    }

    try:
        resp = requests.post(
            config.OPENCLAW_API_URL,
            json=event,
            headers={"Content-Type": "application/json"},
            timeout=10,
        )
        if resp.status_code in (200, 201, 202):
            print(f"  [OpenClaw] ✅ Result sent (status {resp.status_code})")
            return True
        else:
            print(f"  [OpenClaw] ❌ Failed: {resp.status_code} — {resp.text[:200]}")
            return False
    except Exception as e:
        print(f"  [OpenClaw] ⚠️ Error: {e}")
        return False

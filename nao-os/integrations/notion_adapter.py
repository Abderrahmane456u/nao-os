"""
NAO-OS — notion_adapter.py
===========================
Pushes decision records to a Notion database.

Setup:
  1. Create a Notion integration: https://www.notion.so/my-integrations
  2. Share your database with the integration
  3. Set NOTION_TOKEN and NOTION_DATABASE_ID in .env

Database columns expected:
  Title (title), Decision (rich_text), Confidence (number),
  Risk Level (select), Routing (select), Status (select), Timestamp (date)
"""

import sys
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent.parent))
import config

NOTION_API_BASE = "https://api.notion.com/v1"
NOTION_VERSION  = "2022-06-28"


def push_decision(payload: dict, timestamp: str = None) -> bool:
    """
    Push a decision payload to Notion as a database page.
    Returns True on success, False on failure.
    """
    if not config.ENABLE_NOTION:
        print("  [Notion] Skipped — no credentials configured.")
        return False

    try:
        import requests
    except ImportError:
        print("  [Notion] ⚠️ requests not installed. Run: pip install requests")
        return False

    ts = timestamp or datetime.utcnow().isoformat()
    headers = {
        "Authorization":  f"Bearer {config.NOTION_TOKEN}",
        "Notion-Version": NOTION_VERSION,
        "Content-Type":   "application/json",
    }

    decision_text = payload.get("decision", "")[:2000]
    confidence    = float(payload.get("confidence", 0))
    risk_level    = payload.get("risk_level", "UNKNOWN")[:100]
    routing       = payload.get("routing", "UNKNOWN")

    body = {
        "parent": {"database_id": config.NOTION_DATABASE_ID},
        "properties": {
            "Title": {
                "title": [{"text": {"content": decision_text[:200]}}]
            },
            "Decision": {
                "rich_text": [{"text": {"content": decision_text}}]
            },
            "Confidence": {
                "number": confidence
            },
            "Risk Level": {
                "select": {"name": risk_level}
            },
            "Routing": {
                "select": {"name": routing}
            },
            "Status": {
                "select": {"name": "Auto-logged"}
            },
            "Timestamp": {
                "date": {"start": ts}
            },
        },
    }

    resp = requests.post(f"{NOTION_API_BASE}/pages", json=body, headers=headers, timeout=10)
    if resp.status_code in (200, 201):
        print(f"  [Notion] ✅ Decision pushed (page id: {resp.json().get('id', '?')})")
        return True
    else:
        print(f"  [Notion] ❌ Failed: {resp.status_code} — {resp.text[:200]}")
        return False

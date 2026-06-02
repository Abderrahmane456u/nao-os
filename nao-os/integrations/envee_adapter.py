"""
NAO-OS — envee_adapter.py
===========================
Orchestrates connections from NAO-OS to Envee-Agents.
Classifies the decision and triggers the corresponding automation script.
"""

import sys
import json
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import config

def trigger_decision_action(payload: dict, input_text: str = "", timestamp: str = None) -> str:
    """
    Classify NAO-OS decision and post to Envee-Agents FastAPI server.
    """
    if not config.ENABLE_ENVEE:
        print("  [Envee-Adapter] Skipped — Envee integration disabled.")
        return ""

    try:
        import requests
    except ImportError:
        print("  [Envee-Adapter] ⚠️ requests not installed.")
        return ""

    decision_text = payload.get("decision", "").lower()
    combined_text = (decision_text + " " + input_text).lower()
    
    # Simple semantic router based on keywords
    action = None
    reason = ""

    # Check for Weekly Orchestration first
    if any(k in combined_text for k in ("weekly run", "weekly snapshot", "weekly pipeline", "weekly briefing")):
        action = "weekly"
        reason = "Detected request for the full weekly run sequence"
    # Check for Financial snaps/economcs
    elif any(k in combined_text for k in ("financial", "margin", "revenue", "cogs", "profitability", "burn rate", "economics")):
        action = "finance"
        reason = "Decision relates to unit economics, margins, or financial narratives"
    # Check for Script generation / Content marketing
    elif any(k in combined_text for k in ("script", "viral", "creative brief", "content brief", "heygen", "arcads", "ugc brief", "klaviyo")):
        action = "script"
        reason = "Decision involves marketing script generation, creator briefs, or copy writing"
    # Check for Logistics and shipping
    elif any(k in combined_text for k in ("logistics", "fulfillment", "shipping", "supplier", "dropshipping", "delivery")):
        action = "logistics"
        reason = "Decision involves supplier integrations, orders sync, or shipping caps"
    # Check for Growth snapshot / CEO briefing
    elif any(k in combined_text for k in ("growth", "growth advisor", "ceo brief")):
        action = "growth"
        reason = "Decision involves high-level growth advising or performance reporting"

    if not action:
        # Default fallback or skip
        print("  [Envee-Adapter] No matching automated agent found for this decision category.")
        return ""

    print(f"  [Envee-Adapter] 🎯 Router match: action [{action}]")
    print(f"  [Envee-Adapter] ℹ️ Reason: {reason}")

    url = f"{config.ENVEE_AGENTS_URL}/execute"
    post_payload = {
        "action": action,
        "data": {
            "decision": payload.get("decision", ""),
            "confidence": payload.get("confidence", 0.0),
            "risk_level": payload.get("risk_level", "LOW"),
            "timestamp": timestamp or datetime.utcnow().isoformat()
        }
    }

    try:
        resp = requests.post(
            url,
            json=post_payload,
            headers={"Content-Type": "application/json"},
            timeout=30  # Give it ample time to start processing
        )
        if resp.status_code == 200:
            res_data = resp.json()
            print(f"  [Envee-Adapter] ✅ Successfully triggered {action} agent! Result: {res_data.get('result', '')}")
            return f"{action} -> {res_data.get('result', '')}"
        else:
            print(f"  [Envee-Adapter] ❌ Failed to call Envee API: {resp.status_code} — {resp.text[:200]}")
            return ""
    except Exception as e:
        print(f"  [Envee-Adapter] ⚠️ Connection error: {e}. Is Envee-Agents server running?")
        return ""

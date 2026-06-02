"""
NAO-OS — execution_layer.py
============================
Executes actions based on the routing decision.
- AUTO     → logs + fires integrations
- REVIEW   → saves to pending queue + sends Telegram alert
- ESCALATE → halts + sends urgent alert
"""

import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import config
from core.decision_router import ROUTE_AUTO, ROUTE_REVIEW, ROUTE_ESCALATE


def execute(routing_result: dict, input_text: str = "") -> dict:
    """
    Execute the decision based on routing.

    Args:
        routing_result : dict from decision_router.route()
        input_text     : original user input (for logging)

    Returns:
        dict with: status, action_taken, timestamp, notes
    """
    route   = routing_result["route"]
    reason  = routing_result["reason"]
    payload = routing_result["payload"]
    ts      = datetime.utcnow().isoformat()

    print(f"\n  ⚡ Execution Layer — Route: [{route}]")

    if route == ROUTE_AUTO:
        return _execute_auto(payload, input_text, ts)
    elif route == ROUTE_REVIEW:
        return _execute_review(payload, input_text, ts, reason)
    elif route == ROUTE_ESCALATE:
        return _execute_escalate(payload, input_text, ts, reason)
    else:
        return _build_status("ERROR", f"Unknown route: {route}", ts)


# ── AUTO ──────────────────────────────────────────────────────────────────────
def _execute_auto(payload: dict, input_text: str, ts: str) -> dict:
    """Decision is executed automatically."""
    decision = payload.get("decision", "")
    print(f"  ✅ AUTO — Executing: {decision[:80]}")

    # Fire integrations asynchronously (best-effort)
    notes = []
    notes += _try_notion(payload, ts)
    notes += _try_openclaw(payload, ts)
    notes += _try_envee(payload, input_text, ts)

    return _build_status("EXECUTED", f"AUTO execution completed: {decision[:60]}", ts, notes)


# ── REVIEW ────────────────────────────────────────────────────────────────────
def _execute_review(payload: dict, input_text: str, ts: str, reason: str) -> dict:
    """Flag for human review — save to pending queue."""
    decision = payload.get("decision", "")
    print(f"  🔍 REVIEW — Flagged for human review: {decision[:80]}")

    # Save to pending queue
    pending_path = config.MEMORY_DIR / "pending_review.json"
    _append_to_json_list(pending_path, {
        "timestamp": ts,
        "input": input_text,
        "decision": payload,
        "reason": reason,
        "status": "PENDING",
    })

    notes = [f"Saved to pending_review.json — {reason}"]
    notes += _try_telegram(f"🔍 REVIEW REQUIRED\n\n{decision[:200]}\n\nReason: {reason}\nConfidence: {payload.get('confidence')}")
    notes += _try_notion(payload, ts)

    return _build_status("PENDING_REVIEW", f"Flagged for review: {reason}", ts, notes)


# ── ESCALATE ─────────────────────────────────────────────────────────────────
def _execute_escalate(payload: dict, input_text: str, ts: str, reason: str) -> dict:
    """Halt pipeline — send urgent alert."""
    decision = payload.get("decision", "")
    print(f"  🚨 ESCALATE — Pipeline halted: {reason}")

    # Log escalation
    escalation_path = config.MEMORY_DIR / "escalations.json"
    _append_to_json_list(escalation_path, {
        "timestamp": ts,
        "input": input_text,
        "decision": payload,
        "reason": reason,
    })

    notes = [f"Escalation logged — {reason}"]
    notes += _try_telegram(f"🚨 ESCALATION — URGENT ACTION REQUIRED\n\n{decision[:200]}\n\nReason: {reason}\nConfidence: {payload.get('confidence')}")

    return _build_status("ESCALATED", f"Pipeline halted — {reason}", ts, notes)


# ── Integration helpers (best-effort, non-blocking) ───────────────────────────
def _try_notion(payload: dict, ts: str) -> list:
    if not config.ENABLE_NOTION:
        return ["[Notion] SKIPPED — no credentials"]
    try:
        from integrations.notion_adapter import push_decision
        push_decision(payload, ts)
        return ["[Notion] ✅ Pushed"]
    except Exception as e:
        return [f"[Notion] ⚠️ Failed: {e}"]


def _try_telegram(message: str) -> list:
    if not config.ENABLE_TELEGRAM:
        return ["[Telegram] SKIPPED — no credentials"]
    try:
        from integrations.telegram_adapter import send_alert
        send_alert(message)
        return ["[Telegram] ✅ Alert sent"]
    except Exception as e:
        return [f"[Telegram] ⚠️ Failed: {e}"]


def _try_openclaw(payload: dict, ts: str) -> list:
    if not config.ENABLE_OPENCLAW:
        return ["[OpenClaw] SKIPPED — no credentials"]
    try:
        from integrations.openclaw_adapter import send_result
        send_result(payload, ts)
        return ["[OpenClaw] ✅ Sent"]
    except Exception as e:
        return [f"[OpenClaw] ⚠️ Failed: {e}"]


def _try_envee(payload: dict, input_text: str, ts: str) -> list:
    if not config.ENABLE_ENVEE:
        return ["[Envee-Agents] SKIPPED — not enabled"]
    try:
        from integrations.envee_adapter import trigger_decision_action
        result = trigger_decision_action(payload, input_text, ts)
        if result:
            return [f"[Envee-Agents] ✅ Action triggered: {result}"]
        return ["[Envee-Agents] ℹ️ No matching action triggered"]
    except Exception as e:
        return [f"[Envee-Agents] ⚠️ Failed: {e}"]



# ── Utilities ─────────────────────────────────────────────────────────────────
def _append_to_json_list(path: Path, entry: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = []
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            data = []
    data.append(entry)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def _build_status(status: str, action_taken: str, timestamp: str, notes: list = None) -> dict:
    return {
        "status":       status,
        "action_taken": action_taken,
        "timestamp":    timestamp,
        "notes":        notes or [],
    }

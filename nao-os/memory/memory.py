"""
NAO-OS — memory.py
==================
Handles all read/write operations to:
  - decision_log.csv
  - state_memory.json
"""

import csv
import json
from datetime import datetime
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent))
import config

LOG_COLS = [
    "timestamp", "input", "decision", "reasoning",
    "confidence", "risk_level", "routing",
    "execution_status", "human_override", "outcome",
]


def log_decision(
    input_text: str,
    decision_payload: dict,
    routing_result: dict,
    execution_result: dict,
    human_override: str = "NO",
    outcome: str = "",
):
    """Append one row to decision_log.csv."""
    config.MEMORY_DIR.mkdir(parents=True, exist_ok=True)
    file_exists = config.DECISION_LOG_PATH.exists()

    row = {
        "timestamp":        datetime.utcnow().isoformat(),
        "input":            input_text[:300],
        "decision":         decision_payload.get("decision", "")[:300],
        "reasoning":        decision_payload.get("reasoning", "")[:500],
        "confidence":       decision_payload.get("confidence", ""),
        "risk_level":       decision_payload.get("risk_level", ""),
        "routing":          routing_result.get("route", ""),
        "execution_status": execution_result.get("status", ""),
        "human_override":   human_override,
        "outcome":          outcome,
    }

    with open(config.DECISION_LOG_PATH, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=LOG_COLS)
        if not file_exists:
            writer.writeheader()
        writer.writerow(row)


def load_state() -> dict:
    """Load state_memory.json."""
    if config.STATE_MEMORY_PATH.exists():
        try:
            return json.loads(config.STATE_MEMORY_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return _default_state()


def save_state(state: dict):
    """Persist state_memory.json."""
    config.MEMORY_DIR.mkdir(parents=True, exist_ok=True)
    config.STATE_MEMORY_PATH.write_text(
        json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8"
    )


def update_state_after_run(routing: str, execution_status: str):
    """Update counters and last_run in state."""
    state = load_state()
    state["last_run"] = datetime.utcnow().isoformat()
    state["total_decisions"] = state.get("total_decisions", 0) + 1
    state["routing_counts"][routing] = state["routing_counts"].get(routing, 0) + 1
    save_state(state)


def _default_state() -> dict:
    return {
        "last_run": None,
        "total_decisions": 0,
        "routing_counts": {"AUTO": 0, "REVIEW": 0, "ESCALATE": 0},
        "pending_reviews": 0,
    }

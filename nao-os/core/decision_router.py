"""
NAO-OS — decision_router.py
============================
Rules engine: routes decisions to AUTO / REVIEW / ESCALATE
based on confidence score and risk level.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import config

# ── Route Labels ──────────────────────────────────────────────────────────────
ROUTE_AUTO     = "AUTO"
ROUTE_REVIEW   = "REVIEW"
ROUTE_ESCALATE = "ESCALATE"


def route(decision_payload: dict) -> dict:
    """
    Determine the routing for a decision.

    Args:
        decision_payload: dict returned by nao_clone.get_decision()
            Expected keys: decision, reasoning, confidence, risk_level, flags

    Returns:
        dict with:
            route       : "AUTO" | "REVIEW" | "ESCALATE"
            reason      : human-readable explanation
            payload     : original decision_payload (unchanged)
    """
    confidence  = float(decision_payload.get("confidence", 0.0))
    risk_level  = decision_payload.get("risk_level", "HIGH").upper()
    flags       = decision_payload.get("flags", [])

    # ── Hard overrides ────────────────────────────────────────────────────────
    # Empty input or stub with zero confidence → ESCALATE immediately
    if confidence == 0.0:
        return _build_result(ROUTE_ESCALATE, "Confidence is 0.0 — cannot proceed.", decision_payload)

    # Any HIGH risk → cap at REVIEW regardless of confidence
    if risk_level == "HIGH":
        return _build_result(
            ROUTE_REVIEW,
            f"Risk level is HIGH — human review mandatory (confidence={confidence:.2f}).",
            decision_payload,
        )

    # Explicit escalation flags detected
    escalation_keywords = {"LEGAL", "IRREVERSIBLE", "ESCALATE", "MISSING_DATA"}
    if any(kw in flag.upper() for flag in flags for kw in escalation_keywords):
        return _build_result(
            ROUTE_ESCALATE,
            f"Escalation flag detected in: {flags}",
            decision_payload,
        )

    # ── Standard threshold routing ────────────────────────────────────────────
    if confidence >= config.AUTO_THRESHOLD:
        return _build_result(
            ROUTE_AUTO,
            f"Confidence {confidence:.2f} ≥ {config.AUTO_THRESHOLD} threshold → AUTO execution.",
            decision_payload,
        )
    elif confidence >= config.REVIEW_THRESHOLD:
        return _build_result(
            ROUTE_REVIEW,
            f"Confidence {confidence:.2f} is between {config.REVIEW_THRESHOLD}–{config.AUTO_THRESHOLD} → REVIEW required.",
            decision_payload,
        )
    else:
        return _build_result(
            ROUTE_ESCALATE,
            f"Confidence {confidence:.2f} < {config.REVIEW_THRESHOLD} threshold → ESCALATE.",
            decision_payload,
        )


def _build_result(route_label: str, reason: str, payload: dict) -> dict:
    return {
        "route":   route_label,
        "reason":  reason,
        "payload": payload,
    }


# ── CLI Test ──────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import json

    samples = [
        {"decision": "Do X", "reasoning": "...", "confidence": 0.92, "risk_level": "LOW",    "flags": []},
        {"decision": "Do Y", "reasoning": "...", "confidence": 0.72, "risk_level": "MEDIUM",  "flags": []},
        {"decision": "Do Z", "reasoning": "...", "confidence": 0.45, "risk_level": "LOW",    "flags": []},
        {"decision": "Do W", "reasoning": "...", "confidence": 0.80, "risk_level": "HIGH",   "flags": []},
        {"decision": "Do V", "reasoning": "...", "confidence": 0.90, "risk_level": "LOW",    "flags": ["LEGAL_REVIEW_NEEDED"]},
    ]

    for s in samples:
        result = route(s)
        print(f"[{result['route']:10s}] conf={s['confidence']} risk={s['risk_level']} → {result['reason']}")

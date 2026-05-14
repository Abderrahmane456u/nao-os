"""
NAO-OS — quality_gate.py
=========================
Evaluation engine.
Reads decision_log.csv, computes accuracy/drift/error patterns,
writes to metrics.csv, and generates human-readable reports.
"""

import csv
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import config


# ── Column names (must match memory.py) ──────────────────────────────────────
LOG_COLS = [
    "timestamp", "input", "decision", "reasoning",
    "confidence", "risk_level", "routing",
    "execution_status", "human_override", "outcome",
]

METRICS_COLS = [
    "date", "total_decisions", "auto_count", "review_count",
    "escalate_count", "accuracy", "avg_confidence", "drift_score",
]


# ── Main Evaluation ───────────────────────────────────────────────────────────
def evaluate() -> dict:
    """
    Read decision log, compute all metrics, update metrics.csv.
    Returns the latest metrics dict.
    """
    rows = _read_log()
    if not rows:
        return {"error": "No decisions logged yet."}

    total         = len(rows)
    auto_count    = sum(1 for r in rows if r["routing"] == "AUTO")
    review_count  = sum(1 for r in rows if r["routing"] == "REVIEW")
    escalate_count = sum(1 for r in rows if r["routing"] == "ESCALATE")

    # Accuracy: decisions NOT overridden by human
    overrides     = sum(1 for r in rows if r["human_override"].strip().upper() == "YES")
    accuracy      = round((total - overrides) / total, 4) if total else 0.0

    # Average confidence
    confidences   = []
    for r in rows:
        try:
            confidences.append(float(r["confidence"]))
        except (ValueError, TypeError):
            pass
    avg_confidence = round(sum(confidences) / len(confidences), 4) if confidences else 0.0

    # Drift score: std deviation of confidence over last 10 decisions
    recent = confidences[-10:]
    drift_score = round(_std_dev(recent), 4) if len(recent) > 1 else 0.0

    metrics = {
        "date":            str(date.today()),
        "total_decisions": total,
        "auto_count":      auto_count,
        "review_count":    review_count,
        "escalate_count":  escalate_count,
        "accuracy":        accuracy,
        "avg_confidence":  avg_confidence,
        "drift_score":     drift_score,
    }

    _write_metrics(metrics)
    return metrics


def get_error_patterns() -> list:
    """Return the top recurring error patterns from overridden decisions."""
    rows = _read_log()
    overridden = [r for r in rows if r["human_override"].strip().upper() == "YES"]
    if not overridden:
        return []

    routing_errors = Counter(r["routing"] for r in overridden)
    risk_errors    = Counter(r["risk_level"] for r in overridden)

    return [
        {"type": "routing_distribution", "data": dict(routing_errors)},
        {"type": "risk_level_distribution", "data": dict(risk_errors)},
        {"type": "total_overrides", "count": len(overridden)},
    ]


def generate_report() -> str:
    """Print and return a human-readable quality report."""
    metrics  = evaluate()
    patterns = get_error_patterns()

    lines = [
        "",
        "═" * 60,
        "  NAO-OS QUALITY GATE REPORT",
        f"  Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}",
        "═" * 60,
    ]

    if "error" in metrics:
        lines.append(f"\n  ⚠️  {metrics['error']}\n")
    else:
        lines += [
            f"  Total Decisions   : {metrics['total_decisions']}",
            f"  AUTO              : {metrics['auto_count']}",
            f"  REVIEW            : {metrics['review_count']}",
            f"  ESCALATE          : {metrics['escalate_count']}",
            f"  Accuracy          : {metrics['accuracy'] * 100:.1f}%",
            f"  Avg Confidence    : {metrics['avg_confidence']:.3f}",
            f"  Drift Score       : {metrics['drift_score']:.4f}",
        ]

    if patterns:
        lines.append("\n  ERROR PATTERNS:")
        for p in patterns:
            if p["type"] == "total_overrides":
                lines.append(f"  • Human Overrides : {p['count']}")
            elif p["type"] == "routing_distribution":
                lines.append(f"  • Overrides by Routing: {p['data']}")
            elif p["type"] == "risk_level_distribution":
                lines.append(f"  • Overrides by Risk:    {p['data']}")

    lines.append("═" * 60 + "\n")
    report = "\n".join(lines)
    print(report)
    return report


# ── Utilities ─────────────────────────────────────────────────────────────────
def _read_log() -> list:
    if not config.DECISION_LOG_PATH.exists():
        return []
    with open(config.DECISION_LOG_PATH, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _write_metrics(metrics: dict):
    config.METRICS_PATH.parent.mkdir(parents=True, exist_ok=True)
    file_exists = config.METRICS_PATH.exists()
    with open(config.METRICS_PATH, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=METRICS_COLS)
        if not file_exists:
            writer.writeheader()
        writer.writerow({k: metrics.get(k, "") for k in METRICS_COLS})


def _std_dev(values: list) -> float:
    if len(values) < 2:
        return 0.0
    mean = sum(values) / len(values)
    variance = sum((x - mean) ** 2 for x in values) / len(values)
    return variance ** 0.5


# ── CLI ───────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    generate_report()

"""
NAO-OS -- quality_gate.py  (v3 -- Tiered Quality Gate)
=======================================================
Evaluation engine.
Reads decision_log.csv, computes accuracy/drift/error patterns,
writes to metrics.csv, and generates human-readable reports.

NEW: weekly_quality_gate() -- The Golden Rule
  Every Friday, auto-promotes or auto-demotes categories:
  accuracy >= 85%  -> MAINTAIN TIER-1 (full autonomy)
  accuracy <  80%  -> DEMOTE to TIER-2 (forced REVIEW)
"""

import csv
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import config


# -- Column names (must match memory.py) ---------------------------------------
LOG_COLS = [
    "timestamp", "input", "decision", "reasoning",
    "confidence", "risk_level", "routing",
    "execution_status", "human_override", "outcome",
]

METRICS_COLS = [
    "date", "total_decisions", "auto_count", "review_count",
    "escalate_count", "accuracy", "avg_confidence", "drift_score",
]

TIER_STATE_COLS = ["date", "category", "accuracy", "tier", "action", "decision_count"]


# ============================================================
# MAIN EVALUATION
# ============================================================

def evaluate() -> dict:
    """
    Read decision log, compute all metrics, update metrics.csv.
    Returns the latest metrics dict.
    """
    rows = _read_log()
    if not rows:
        return {"error": "No decisions logged yet."}

    total          = len(rows)
    auto_count     = sum(1 for r in rows if r["routing"] == "AUTO")
    review_count   = sum(1 for r in rows if r["routing"] == "REVIEW")
    escalate_count = sum(1 for r in rows if r["routing"] == "ESCALATE")

    # Accuracy: decisions NOT overridden by human
    overrides      = sum(1 for r in rows if r["human_override"].strip().upper() == "YES")
    accuracy       = round((total - overrides) / total, 4) if total else 0.0

    # Average confidence
    confidences = []
    for r in rows:
        try:
            confidences.append(float(r["confidence"]))
        except (ValueError, TypeError):
            pass
    avg_confidence = round(sum(confidences) / len(confidences), 4) if confidences else 0.0

    # Drift score: std deviation of confidence over last 10 decisions
    recent     = confidences[-10:]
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
        {"type": "routing_distribution",  "data": dict(routing_errors)},
        {"type": "risk_level_distribution","data": dict(risk_errors)},
        {"type": "total_overrides",        "count": len(overridden)},
    ]


def generate_report() -> str:
    """Print and return a human-readable quality report."""
    metrics  = evaluate()
    patterns = get_error_patterns()

    lines = [
        "",
        "=" * 60,
        "  NAO-OS QUALITY GATE REPORT",
        f"  Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}",
        "=" * 60,
    ]

    if "error" in metrics:
        lines.append(f"\n  WARNING  {metrics['error']}\n")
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
                lines.append(f"  * Human Overrides : {p['count']}")
            elif p["type"] == "routing_distribution":
                lines.append(f"  * Overrides by Routing: {p['data']}")
            elif p["type"] == "risk_level_distribution":
                lines.append(f"  * Overrides by Risk:    {p['data']}")

    lines.append("=" * 60 + "\n")
    report = "\n".join(lines)
    print(report)
    return report


# ============================================================
# WEEKLY QUALITY GATE -- The Golden Rule
# ============================================================

def get_category_accuracy() -> dict:
    """
    Compute per-routing-category accuracy from decision_log.csv.
    Returns: {category: {"accuracy": float, "count": int}}
    """
    rows = _read_log()
    if not rows:
        return {}
    buckets: dict = defaultdict(lambda: {"total": 0, "overrides": 0})
    for r in rows:
        cat = r.get("routing", "UNKNOWN").upper()
        buckets[cat]["total"] += 1
        if r.get("human_override", "NO").strip().upper() == "YES":
            buckets[cat]["overrides"] += 1
    result = {}
    for cat, data in buckets.items():
        total = data["total"]
        acc   = round((total - data["overrides"]) / total, 4) if total else 1.0
        result[cat] = {"accuracy": acc, "count": total}
    return result


def weekly_quality_gate(force: bool = False) -> dict:
    """
    The Golden Rule -- runs every Friday (or force=True).

    Per routing category:
      accuracy >= 85%  -> MAINTAIN TIER-1 (full autonomy maintained)
      accuracy <  80%  -> DEMOTE to TIER-2 (forced REVIEW until axioms updated)
      80% to 85%       -> WATCH (no change, monitor next week)

    Saves results to:
      memory/tier_state.json   -- current tier per category
      memory/tier_metrics.csv  -- historical record
    """
    today     = date.today()
    is_friday = today.weekday() == 4  # Monday=0 ... Friday=4

    if not force and not is_friday:
        return {
            "skipped": True,
            "reason": (
                f"Weekly gate runs on Fridays. "
                f"Today is {today.strftime('%A')} ({today}). "
                "Pass force=True to run now."
            ),
        }

    category_acc = get_category_accuracy()
    if not category_acc:
        return {"skipped": True, "reason": "No decisions logged yet."}

    results    = {}
    demotions  = []
    promotions = []
    tier_state = _load_tier_state()

    for category, data in category_acc.items():
        acc   = data["accuracy"]
        count = data["count"]

        if acc >= config.QG_TIER1_MIN_ACCURACY:
            action = "MAINTAIN_TIER1"
            tier   = "TIER-1"
            promotions.append(category)
        elif acc < config.QG_TIER2_DEMOTION_ACCURACY:
            action = "DEMOTE_TO_TIER2"
            tier   = "TIER-2"
            demotions.append(category)
        else:
            action = "WATCH"
            tier   = tier_state.get(category, {}).get("tier", "TIER-2")

        tier_state[category] = {
            "tier":           tier,
            "accuracy":       acc,
            "decision_count": count,
            "last_checked":   str(today),
            "action":         action,
        }
        results[category] = {
            "accuracy": f"{acc * 100:.1f}%",
            "tier":     tier,
            "action":   action,
            "count":    count,
        }

    _save_tier_state(tier_state)
    _append_tier_metrics(results, str(today))

    # Print report
    lines = ["", "=" * 62, "  NAO-OS WEEKLY QUALITY GATE", f"  Date  : {today}", "=" * 62]
    for cat, r in results.items():
        if "TIER-1" in r["tier"]:
            icon = "[GREEN]"
        elif "DEMOTE" in r["action"]:
            icon = "[RED]  "
        else:
            icon = "[WATCH]"
        lines.append(
            f"  {icon} {cat:12s}  acc={r['accuracy']:7s}  "
            f"{r['tier']:7s}  [{r['action']}]  n={r['count']}"
        )
    if demotions:
        lines.append(f"\n  DEMOTED to TIER-2  : {', '.join(demotions)}")
        lines.append("  -> Update brain/axioms.md for these categories before next Friday.")
    if promotions:
        lines.append(f"\n  TIER-1 maintained  : {', '.join(promotions)}")
    lines.append("=" * 62 + "\n")
    print("\n".join(lines))

    return {
        "date":       str(today),
        "categories": results,
        "demotions":  demotions,
        "promotions": promotions,
    }


def get_tier_state() -> dict:
    """Return current tier assignment for all categories."""
    return _load_tier_state()


# -- Utilities -----------------------------------------------------------------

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
    mean     = sum(values) / len(values)
    variance = sum((x - mean) ** 2 for x in values) / len(values)
    return variance ** 0.5


def _load_tier_state() -> dict:
    if not config.TIER_STATE_PATH.exists():
        return {}
    try:
        return json.loads(config.TIER_STATE_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_tier_state(state: dict):
    config.MEMORY_DIR.mkdir(parents=True, exist_ok=True)
    config.TIER_STATE_PATH.write_text(
        json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8"
    )


def _append_tier_metrics(results: dict, date_str: str):
    path = config.MEMORY_DIR / "tier_metrics.csv"
    file_exists = path.exists()
    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=TIER_STATE_COLS)
        if not file_exists:
            writer.writeheader()
        for cat, r in results.items():
            writer.writerow({
                "date":           date_str,
                "category":       cat,
                "accuracy":       r["accuracy"],
                "tier":           r["tier"],
                "action":         r["action"],
                "decision_count": r["count"],
            })


# -- CLI -----------------------------------------------------------------------
if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="NAO-OS Quality Gate")
    parser.add_argument("--weekly", action="store_true", help="Run weekly quality gate (force today)")
    parser.add_argument("--tiers",  action="store_true", help="Show current tier state")
    args = parser.parse_args()

    if args.weekly:
        weekly_quality_gate(force=True)
    elif args.tiers:
        state = get_tier_state()
        if not state:
            print("  No tier state yet. Run: python quality/quality_gate.py --weekly")
        else:
            print("\n  Current Tier State:")
            for cat, info in state.items():
                acc_val = float(info["accuracy"]) * 100
                print(f"    {cat:12s} -> {info['tier']:7s}  acc={acc_val:.1f}%  [{info['action']}]")
    else:
        generate_report()

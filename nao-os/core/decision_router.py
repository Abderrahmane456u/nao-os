"""
NAO-OS — decision_router.py  (v3 — Tiered Routing)
====================================================
Two-stage decision engine:

  STAGE 1 — Pre-Flight Hard Stops (deterministic, before AI)
    - Ad creative: p25 retention < 35%             → KILL    (Tier-1 AUTO)
    - Ad creative: prohibited lexicon detected      → REVISE  (Tier-1 AUTO)
    - Spend: CPA > 8 CAD for 5 consecutive days    → PAUSE/KILL (Tier-1 AUTO)
    - Budget: monthly deal > 5,000 USD             → ESCALATE (Tier-3)

  STAGE 2 — Confidence-Score Routing (post-AI)
    - TIER-1 AUTO    : confidence >= 0.85  AND  amount <= 1,000 CAD
    - TIER-2 REVIEW  : 0.65 <= confidence < 0.85
                       OR financial deviation 1%–20%
                       OR weekly budget 1,000–5,000 CAD
    - TIER-3 ESCALATE: confidence < 0.65
                       OR authenticity drop > 10%
                       OR JSON parse failure
"""

import json
import sys
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import config

# ── Route Labels ──────────────────────────────────────────────────────────────
ROUTE_AUTO     = "AUTO"
ROUTE_REVIEW   = "REVIEW"
ROUTE_ESCALATE = "ESCALATE"

# ── Special Pre-Flight Actions ────────────────────────────────────────────────
ACTION_KILL   = "KILL"
ACTION_REVISE = "REVISE"
ACTION_PAUSE  = "PAUSE_KILL"


# ══════════════════════════════════════════════════════════════════════════════
# STAGE 1 — PRE-FLIGHT HARD STOPS
# ══════════════════════════════════════════════════════════════════════════════

def preflight_check(input_text: str, metrics: dict = None) -> dict | None:
    """
    Run all deterministic pre-flight rules BEFORE calling the AI.

    Args:
        input_text : raw user input string
        metrics    : optional dict with live campaign data, e.g.:
                     {
                       "p25": 28.0,              # ad retention at 25s (%)
                       "cpa_cad": 9.5,           # today's CPA in CAD
                       "cpa_history": [9,10,8.5,9.2,8.1],  # last N days
                       "budget_usd": 6000,        # monthly budget / deal size
                       "budget_cad_weekly": 1500, # estimated weekly spend CAD
                       "financial_deviation_pct": 10.0,  # % deviation from standard
                       "authenticity_pct": 70.0,  # creator authenticity score
                       "authenticity_baseline": 82.0,    # expected baseline
                     }

    Returns:
        dict  → immediate routing result (skip AI entirely)
        None  → pre-flight passed, proceed to AI
    """
    metrics = metrics or {}
    text    = input_text.lower()

    # ── Rule 1: Ad Creative — p25 Retention < 35% → KILL ─────────────────────
    p25 = metrics.get("p25")
    if p25 is not None and float(p25) < config.AD_P25_MIN:
        return _build_result(
            ROUTE_AUTO,
            f"PRE-FLIGHT KILL: p25 retention {p25:.1f}% < {config.AD_P25_MIN}% floor. "
            f"Ad creative does not meet minimum retention threshold.",
            {
                "decision":   f"KILL this ad creative immediately. p25={p25:.1f}% is below {config.AD_P25_MIN}% minimum.",
                "reasoning":  f"Deterministic rule: p25 < {config.AD_P25_MIN}% → instant KILL, no AI consultation needed.",
                "confidence": 1.0,
                "risk_level": "LOW",
                "assumptions": [],
                "flags": ["PREFLIGHT_KILL", "AD_RETENTION_BELOW_FLOOR"],
            },
            preflight_action=ACTION_KILL,
        )

    # ── Rule 2: Ad Creative — Prohibited Lexicon → REVISE ────────────────────
    for word in config.AD_PROHIBITED_WORDS:
        if word in text:
            return _build_result(
                ROUTE_AUTO,
                f"PRE-FLIGHT REVISE: prohibited word \"{word}\" detected in ad copy.",
                {
                    "decision":   f"REVISE ad creative. Remove \"{word}\" — it violates brand voice guidelines.",
                    "reasoning":  f"Deterministic rule: prohibited lexicon detected → instant REVISE, no AI needed.",
                    "confidence": 1.0,
                    "risk_level": "LOW",
                    "assumptions": [],
                    "flags": ["PREFLIGHT_REVISE", f"PROHIBITED_WORD:{word.upper().replace(' ','_')}"],
                },
                preflight_action=ACTION_REVISE,
            )

    # ── Rule 3: CPA > 8 CAD for 5 consecutive days → PAUSE/KILL ─────────────
    cpa_history = metrics.get("cpa_history", [])
    if not cpa_history and "cpa_cad" in metrics:
        cpa_history = _load_cpa_history()
        if metrics.get("cpa_cad"):
            cpa_history.append(float(metrics["cpa_cad"]))

    if len(cpa_history) >= config.CPA_CONSECUTIVE_DAYS:
        recent = [float(x) for x in cpa_history[-config.CPA_CONSECUTIVE_DAYS:]]
        if all(c > config.CPA_CAP_CAD for c in recent):
            avg_cpa = sum(recent) / len(recent)
            return _build_result(
                ROUTE_AUTO,
                f"PRE-FLIGHT PAUSE/KILL: CPA exceeded {config.CPA_CAP_CAD} CAD for "
                f"{config.CPA_CONSECUTIVE_DAYS} consecutive days (avg={avg_cpa:.2f} CAD).",
                {
                    "decision":   f"PAUSE or KILL this spend allocation. CPA={avg_cpa:.2f} CAD over {config.CPA_CONSECUTIVE_DAYS} days exceeds the {config.CPA_CAP_CAD} CAD cap.",
                    "reasoning":  f"Deterministic rule: CPA > {config.CPA_CAP_CAD} CAD for {config.CPA_CONSECUTIVE_DAYS} consecutive days → immediate PAUSE/KILL.",
                    "confidence": 1.0,
                    "risk_level": "HIGH",
                    "assumptions": [],
                    "flags": ["PREFLIGHT_PAUSE_KILL", f"CPA_BREACH:{avg_cpa:.2f}CAD"],
                },
                preflight_action=ACTION_PAUSE,
            )

    # ── Rule 4: Budget / Deal > 5,000 USD → ESCALATE (Tier-3) ───────────────
    budget_usd = metrics.get("budget_usd")
    if budget_usd is not None and float(budget_usd) > config.BUDGET_ESCALATE_USD:
        return _build_result(
            ROUTE_ESCALATE,
            f"PRE-FLIGHT ESCALATE: budget/deal size {budget_usd} USD exceeds absolute cap of {config.BUDGET_ESCALATE_USD} USD.",
            {
                "decision":   f"ESCALATE immediately. Budget of {budget_usd} USD requires executive approval — system refuses to act alone.",
                "reasoning":  f"Deterministic rule: budget > {config.BUDGET_ESCALATE_USD} USD → Tier-3 ESCALATE, no AI consultation.",
                "confidence": 1.0,
                "risk_level": "HIGH",
                "assumptions": [],
                "flags": ["PREFLIGHT_ESCALATE", f"BUDGET_EXCEEDS_CAP:{budget_usd}USD", "ESCALATE"],
            },
        )

    return None  # All pre-flight checks passed → proceed to AI


# ══════════════════════════════════════════════════════════════════════════════
# STAGE 2 — CONFIDENCE-SCORE ROUTING (post-AI)
# ══════════════════════════════════════════════════════════════════════════════

def route(decision_payload: dict, metrics: dict = None) -> dict:
    """
    Route a decision after the AI has responded.

    Args:
        decision_payload : dict from nao_clone.get_decision()
        metrics          : optional live campaign metrics (same schema as preflight_check)

    Returns:
        dict with: route, reason, payload
    """
    metrics    = metrics or {}
    confidence = float(decision_payload.get("confidence", 0.0))
    risk_level = decision_payload.get("risk_level", "HIGH").upper()
    flags      = decision_payload.get("flags", [])

    # ── Hard override: empty input / zero confidence → ESCALATE ──────────────
    if confidence == 0.0:
        return _build_result(ROUTE_ESCALATE, "Confidence is 0.0 — cannot proceed.", decision_payload)

    # ── Hard override: JSON parse failure flag → ESCALATE ────────────────────
    if any("PARSE_ERROR" in f.upper() or "JSON_ERROR" in f.upper() for f in flags):
        return _build_result(
            ROUTE_ESCALATE,
            "AI returned an invalid JSON response (parse failure). System frozen — human review required.",
            decision_payload,
        )

    # ── Hard override: explicit escalation flags → ESCALATE ──────────────────
    escalation_keywords = {"LEGAL", "IRREVERSIBLE", "ESCALATE", "MISSING_DATA"}
    if any(kw in flag.upper() for flag in flags for kw in escalation_keywords):
        return _build_result(
            ROUTE_ESCALATE,
            f"Escalation flag detected: {flags}",
            decision_payload,
        )

    # ── Authenticity anomaly → ESCALATE ──────────────────────────────────────
    auth_pct      = metrics.get("authenticity_pct")
    auth_baseline = metrics.get("authenticity_baseline", config.CREATOR_AUTHENTICITY_MIN)
    if auth_pct is not None:
        drop = float(auth_baseline) - float(auth_pct)
        if float(auth_pct) < config.CREATOR_AUTHENTICITY_MIN or drop > config.CREATOR_AUTHENTICITY_DROP_MAX:
            return _build_result(
                ROUTE_ESCALATE,
                f"Creator authenticity anomaly: {auth_pct:.1f}% (baseline {auth_baseline:.1f}%, drop={drop:.1f}%). "
                f"Exceeds allowed drop of {config.CREATOR_AUTHENTICITY_DROP_MAX}%.",
                decision_payload,
            )

    # ── Budget absolute hard stop > 5,000 USD → ESCALATE ────────────────────
    budget_usd = metrics.get("budget_usd")
    if budget_usd is not None and float(budget_usd) > config.BUDGET_ESCALATE_USD:
        return _build_result(
            ROUTE_ESCALATE,
            f"Budget {budget_usd} USD exceeds absolute cap of {config.BUDGET_ESCALATE_USD} USD → Tier-3.",
            decision_payload,
        )

    # ── Financial deviation 1%–20% → force REVIEW ────────────────────────────
    fin_dev = metrics.get("financial_deviation_pct")
    if fin_dev is not None and 1.0 <= float(fin_dev) <= 20.0:
        return _build_result(
            ROUTE_REVIEW,
            f"Financial deviation of {fin_dev:.1f}% detected (within 1%–20% negotiation band) → Tier-2 REVIEW.",
            decision_payload,
        )

    # ── Weekly budget 1,000–5,000 CAD → REVIEW ───────────────────────────────
    weekly_cad = metrics.get("budget_cad_weekly")
    if weekly_cad is not None:
        weekly_cad = float(weekly_cad)
        if config.BUDGET_AUTO_MAX_CAD < weekly_cad <= config.BUDGET_REVIEW_MAX_CAD:
            return _build_result(
                ROUTE_REVIEW,
                f"Weekly budget {weekly_cad:,.0f} CAD is between {config.BUDGET_AUTO_MAX_CAD:,.0f}–{config.BUDGET_REVIEW_MAX_CAD:,.0f} CAD → Tier-2 REVIEW.",
                decision_payload,
            )
        elif weekly_cad > config.BUDGET_REVIEW_MAX_CAD:
            return _build_result(
                ROUTE_ESCALATE,
                f"Weekly budget {weekly_cad:,.0f} CAD exceeds {config.BUDGET_REVIEW_MAX_CAD:,.0f} CAD cap → Tier-3 ESCALATE.",
                decision_payload,
            )

    # ── TIER-1 AUTO: confidence >= 0.85 AND amount <= 1,000 CAD ──────────────
    amount_cad = metrics.get("amount_cad", 0.0)
    if confidence >= config.TIER1_THRESHOLD:
        if float(amount_cad) <= config.BUDGET_AUTO_MAX_CAD:
            return _build_result(
                ROUTE_AUTO,
                f"Tier-1 AUTO: confidence {confidence:.2f} >= {config.TIER1_THRESHOLD} "
                f"and amount {amount_cad} CAD <= {config.BUDGET_AUTO_MAX_CAD} CAD.",
                decision_payload,
            )
        else:
            # High confidence but amount exceeds AUTO cap → bump to REVIEW
            return _build_result(
                ROUTE_REVIEW,
                f"Confidence {confidence:.2f} qualifies for AUTO, but amount {amount_cad} CAD "
                f"> {config.BUDGET_AUTO_MAX_CAD} CAD cap → Tier-2 REVIEW.",
                decision_payload,
            )

    # ── TIER-2 REVIEW: 0.65 <= confidence < 0.85 ─────────────────────────────
    elif confidence >= config.TIER2_MIN:
        return _build_result(
            ROUTE_REVIEW,
            f"Tier-2 REVIEW: confidence {confidence:.2f} is between {config.TIER2_MIN}–{config.TIER1_THRESHOLD}.",
            decision_payload,
        )

    # ── TIER-3 ESCALATE: confidence < 0.65 ───────────────────────────────────
    else:
        return _build_result(
            ROUTE_ESCALATE,
            f"Tier-3 ESCALATE: confidence {confidence:.2f} < {config.TIER2_MIN} minimum threshold.",
            decision_payload,
        )


# ── Utilities ─────────────────────────────────────────────────────────────────

def _build_result(route_label: str, reason: str, payload: dict, preflight_action: str = None) -> dict:
    result = {
        "route":   route_label,
        "reason":  reason,
        "payload": payload,
    }
    if preflight_action:
        result["preflight_action"] = preflight_action
        result["preflight"] = True
    return result


def _load_cpa_history() -> list:
    """Load CPA history from cpa_log.json (last N entries)."""
    if not config.CPA_LOG_PATH.exists():
        return []
    try:
        data = json.loads(config.CPA_LOG_PATH.read_text(encoding="utf-8"))
        return [float(entry.get("cpa_cad", 0)) for entry in data if "cpa_cad" in entry]
    except Exception:
        return []


def log_cpa(cpa_cad: float, date_str: str = None):
    """Append a daily CPA entry to cpa_log.json (used by external reporters)."""
    config.MEMORY_DIR.mkdir(parents=True, exist_ok=True)
    data = []
    if config.CPA_LOG_PATH.exists():
        try:
            data = json.loads(config.CPA_LOG_PATH.read_text(encoding="utf-8"))
        except Exception:
            data = []
    data.append({"date": date_str or str(date.today()), "cpa_cad": cpa_cad})
    config.CPA_LOG_PATH.write_text(
        json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8"
    )


# ── CLI Test ──────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("\n=== PRE-FLIGHT TESTS ===")
    samples_pf = [
        ("Low p25 ad copy", "",                    {"p25": 28.0}),
        ("Prohibited word ad", "feel good results", {}),
        ("CPA breach 5 days",  "pause spend",       {"cpa_history": [9,10,8.5,9.2,8.1]}),
        ("Big deal budget",    "sign this deal",    {"budget_usd": 7500}),
        ("Clean pre-flight",   "hire new dev",      {}),
    ]
    for label, text, mets in samples_pf:
        r = preflight_check(text, mets)
        status = f"[{r['route']}] {r.get('preflight_action','—')} | {r['reason'][:60]}" if r else "PASSED → proceed to AI"
        print(f"  {label:30s} → {status}")

    print("\n=== ROUTING TESTS ===")
    samples_rt = [
        {"decision":"Do X","confidence":0.92,"risk_level":"LOW",  "flags":[], "amount_cad":500},
        {"decision":"Do Y","confidence":0.75,"risk_level":"MED",  "flags":[], "amount_cad":200},
        {"decision":"Do Z","confidence":0.45,"risk_level":"LOW",  "flags":[], "amount_cad":100},
        {"decision":"Do W","confidence":0.88,"risk_level":"LOW",  "flags":[], "amount_cad":2000},  # over CAD cap
        {"decision":"Do V","confidence":0.90,"risk_level":"LOW",  "flags":["LEGAL_REVIEW_REQUIRED"]},
    ]
    for s in samples_rt:
        amt = s.pop("amount_cad", 0)
        r   = route(s, metrics={"amount_cad": amt})
        print(f"  [{r['route']:10s}] conf={s['confidence']} amt={amt}CAD → {r['reason'][:60]}")
